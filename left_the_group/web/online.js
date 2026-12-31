// The online demo. It runs this project's own Python, the same files the real app
// uses, inside the visitor's browser. The chats are invented and nothing is sent anywhere.
import { loadPyodide } from "./pyodide/pyodide.mjs";

// Fetch the big files first, so the page can say how far along it is, then hand those same
// copies to loadPyodide when it asks. Nobody on slow data should download them twice.
const kept = new Map(), online = self.fetch.bind(self);
self.fetch = (what, options) => {
  const url = String(what.url || what), reply = kept.get(url);
  kept.delete(url);
  return reply ? Promise.resolve(reply) : online(what, options);
};

async function download() {
  const sizes = await fetch("pyodide/sizes.json").then((r) => r.json());
  const total = Object.values(sizes).reduce((a, b) => a + b);
  let got = 0;
  await Promise.all(Object.keys(sizes).map(async (name) => {
    const reply = await fetch(`pyodide/${name}`);
    if (!reply.ok) throw new Error(`${name}: ${reply.status}`);
    const parts = [], reader = reply.body.getReader();
    for (let part = await reader.read(); !part.done; part = await reader.read()) {
      parts.push(part.value);
      got += part.value.length;
      postMessage({ progress: Math.min(99, Math.floor((got / total) * 100)) });
    }
    kept.set(reply.url, new Response(new Blob(parts), { headers: { "Content-Type": reply.headers.get("Content-Type") } }));
  }));
}

const ready = (async () => {
  await download();
  const [python, code] = await Promise.all([loadPyodide({ indexURL: new URL("pyodide/", location.href).href }), fetch(`app.zip${location.search}`).then((r) => r.arrayBuffer())]);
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

ready.catch(() => {}); // reported to whoever asks below

onmessage = async ({ data: { id, method, name, data } }) => {
  try {
    const handle = await ready;
    postMessage({ id, ...JSON.parse(await handle(method, name, JSON.stringify(data ?? null))) });
  } catch (err) {
    console.error(err);
    postMessage({ id, status: 500, body: { error: "The demo could not load. Check your internet and refresh the page." } });
  }
};
