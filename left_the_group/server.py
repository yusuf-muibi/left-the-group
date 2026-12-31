"""A small web server that only this computer can reach."""

import json
from pathlib import Path

from aiohttp import web

from .api import Api
from .service import Service
from .store import to_csv

WEB = Path(__file__).parent / "web"

HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; "
                               "font-src 'self'; img-src 'self'; connect-src 'self'; "
                               "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
}


def refused(request: web.Request) -> str:
    """Why this request may not go on, or nothing. A page elsewhere must not use this server."""
    if request.host.rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
        return "Open this page at localhost."
    if request.method == "POST" and (
        request.headers.get("Origin") != f"http://{request.host}"
        or request.content_type != "application/json"
    ):
        return "This request did not come from the page."
    return ""


@web.middleware
async def guard(request, handler):
    try:
        why = refused(request)
        response = web.json_response({"error": why}, status=403) if why else await handler(request)
    except web.HTTPException as err:
        err.headers.update(HEADERS)
        raise
    response.headers.update(HEADERS)
    return response


def build(service: Service) -> web.Application:
    app = web.Application(middlewares=[guard], client_max_size=2 * 1024 * 1024)
    api = Api(service)

    async def index(_):
        return web.FileResponse(WEB / "index.html")

    async def read(request):
        status, reply = await api.handle("GET", request.match_info["name"])
        return web.json_response(reply, status=status)

    async def write(request):
        try:
            data = await request.json()
        except (json.JSONDecodeError, UnicodeDecodeError):
            data = None
        status, reply = await api.handle("POST", request.match_info["name"], data)
        return web.json_response(reply, status=status)

    async def export(_):
        return web.Response(body=to_csv(service.rows()).encode(), content_type="text/csv",
                            headers={"Content-Disposition":
                                     'attachment; filename="telegram-chats.csv"'})

    app.add_routes([
        web.get("/", index),
        web.get("/api/chats.csv", export),
        web.get("/api/{name}", read),
        web.post("/api/{name}", write),
        web.static("/static", WEB),
    ])

    async def started(_):
        service.start()

    async def stopped(_):
        await service.shutdown()

    app.on_startup.append(started)
    app.on_cleanup.append(stopped)
    return app
