// The online demo. It runs this project's own Python, the same files the real app
// uses, inside the visitor's browser. The chats are invented and nothing is sent anywhere.
import { loadPyodide } from "./pyodide/pyodide.mjs";

const ready = (async () => {
  const [python, code] = await Promise.all([loadPyodide({ indexURL: new URL("pyodide/", location.href).href }), fetch("app.zip").then((r) => r.arrayBuffer())]);
  python.unpackArchive(code, "zip");
  return python.runPythonAsync(`
import json
from left_the_group.api import Api
from left_the_group.demo import DemoTelegram
from left_the_group.service import Service
from left_the_group.store import Store

api = Api(Service(Store("/home/pyodide/demo"), DemoTelegram(), pause=(0.5, 0.9), demo=True))

async def handle(method, name, data):
    status, body = await api.handle(method, name, json.loads(data))
    return json.dumps({"status": status, "body": body})

handle
`);
})();

onmessage = async ({ data: { id, method, name, data } }) => {
  try {
    const handle = await ready;
    postMessage({ id, ...JSON.parse(await handle(method, name, JSON.stringify(data ?? null))) });
  } catch (err) {
    console.error(err);
    postMessage({ id, status: 500, body: { error: "The demo could not load. Check your internet and refresh the page." } });
  }
};
