import argparse
import io
import logging
import socket
import sys
import tempfile
import threading
import webbrowser

from aiohttp import web

from . import __version__
from .server import build
from .service import Service
from .store import Store


def main():
    parser = argparse.ArgumentParser(prog="left-the-group", description=__doc__)
    parser.add_argument("--demo", action="store_true", help="use invented chats, not Telegram")
    parser.add_argument("--port", type=int, default=8420)
    parser.add_argument("--no-browser", action="store_true", help="do not open the page")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args()

    # Some Windows terminals cannot print emoji; show ? instead of crashing.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="replace")
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", args.port)) == 0:
            sys.exit(f"Port {args.port} is in use. Maybe the app is already open at "
                     f"http://localhost:{args.port}. If not, add --port 8421.")

    if args.demo:
        from .demo import DemoTelegram

        store = Store(tempfile.mkdtemp(prefix="left-the-group-demo-"))
        service = Service(store, DemoTelegram(), pause=(0.5, 0.9), demo=True)
    else:
        from .telegram import Telegram

        store = Store()
        service = Service(store, Telegram(store))

    url = f"http://localhost:{args.port}"
    print(f"Left the group is running at {url}\nYour login is kept in {store.folder}\n"
          "Press Ctrl+C here to close it.")
    if not args.no_browser:
        threading.Timer(1, webbrowser.open, [url]).start()
    web.run_app(build(service), host="127.0.0.1", port=args.port, print=None, access_log=None)


if __name__ == "__main__":
    main()
