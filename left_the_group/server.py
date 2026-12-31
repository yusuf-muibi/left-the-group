"""A small web server that only this computer can reach."""

import json
import logging
from pathlib import Path

from aiohttp import web

from .models import Problem, Wait
from .service import spoken
from .store import to_csv

WEB = Path(__file__).parent / "web"
SERVICE = web.AppKey("service", object)
log = logging.getLogger("left_the_group")

HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; "
                               "font-src 'self'; img-src 'self'; connect-src 'self'; "
                               "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
}


@web.middleware
async def guard(request, handler):
    """Refuse other websites. A page elsewhere must not be able to use this server."""
    host = request.host.rsplit(":", 1)[0]
    if host not in ("127.0.0.1", "localhost"):
        return web.json_response({"error": "Open this page at localhost."}, status=403)
    if request.method == "POST":
        origin = request.headers.get("Origin")
        if origin != f"http://{request.host}" or request.content_type != "application/json":
            return web.json_response({"error": "This request did not come from the page."},
                                     status=403)
    try:
        response = await handler(request)
    except Problem as err:
        response = web.json_response({"error": err.message, "field": err.field}, status=400)
    except Wait as err:
        response = web.json_response(
            {"error": f"Telegram asked for a break of {spoken(err.seconds)}. Try again after that."},
            status=429)
    except web.HTTPException as err:
        response = err
    except Exception:
        log.exception("Request failed: %s", request.path)
        response = web.json_response(
            {"error": "Something went wrong. The window running the app shows the details."},
            status=500)
    response.headers.update(HEADERS)
    if isinstance(response, web.HTTPException):
        raise response
    return response


async def body(request):
    try:
        data = await request.json()
    except json.JSONDecodeError as err:
        raise Problem("The request was not readable.") from err
    if not isinstance(data, dict):
        raise Problem("The request was not readable.")
    return data


def build(service):
    app = web.Application(middlewares=[guard], client_max_size=2 * 1024 * 1024)
    app[SERVICE] = service

    def state():
        return web.json_response(service.state())

    async def index(_):
        return web.FileResponse(WEB / "index.html")

    async def get_state(_):
        return state()

    async def connect(request):
        d = await body(request)
        await service.connect(d.get("phone"), d.get("api_id"), d.get("api_hash"))
        return state()

    async def code(request):
        await service.code((await body(request)).get("code"))
        return state()

    async def password(request):
        await service.password((await body(request)).get("password"))
        return state()

    async def back(_):
        await service.back()
        return state()

    async def chats(_):
        return web.json_response({"chats": service.rows()})

    async def read(_):
        await service.read_again()
        return state()

    async def decide(request):
        d = await body(request)
        service.decide(d.get("ids"), d.get("decision"))
        return web.json_response({"chats": service.rows()})

    async def leave(request):
        d = await body(request)
        service.leave(d.get("ids"), d.get("typed"))
        return state()

    async def stop(_):
        service.stop()
        return state()

    async def get_words(_):
        return web.json_response(service.store.words())

    async def set_words(request):
        service.set_words(await body(request))
        return web.json_response({"chats": service.rows()})

    async def history(_):
        return web.json_response({"left": service.store.history()[::-1]})

    async def export(_):
        return web.Response(body=to_csv(service.rows()).encode(), content_type="text/csv",
                            headers={"Content-Disposition":
                                     'attachment; filename="telegram-chats.csv"'})

    async def sign_out(_):
        await service.sign_out()
        return state()

    app.add_routes([
        web.get("/", index), web.get("/api/state", get_state), web.get("/api/chats", chats),
        web.get("/api/words", get_words), web.get("/api/history", history),
        web.get("/api/chats.csv", export),
        web.post("/api/connect", connect), web.post("/api/code", code),
        web.post("/api/password", password), web.post("/api/back", back),
        web.post("/api/read", read), web.post("/api/decide", decide),
        web.post("/api/leave", leave), web.post("/api/stop", stop),
        web.post("/api/words", set_words), web.post("/api/sign-out", sign_out),
        web.static("/static", WEB),
    ])

    async def started(_):
        await service.start()

    async def stopped(_):
        await service.shutdown()

    app.on_startup.append(started)
    app.on_cleanup.append(stopped)
    return app
