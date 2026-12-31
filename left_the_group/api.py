"""Every request the page can make, without a web server.

`server.py` puts this behind a local web server. The online demo runs the same
code inside the visitor's browser. One set of rules, two ways in.
"""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from .models import Problem, Wait
from .service import Service, spoken

log = logging.getLogger("left_the_group")

Json = dict[str, Any]
Reply = tuple[int, Json]


class Api:
    def __init__(self, service: Service) -> None:
        self.service = service
        self.reads: dict[str, Callable[[], Json]] = {
            "state": service.state,
            "chats": self.chats,
            "words": service.store.words,
            "history": lambda: {"left": service.store.history()[::-1]},
        }
        self.writes: dict[str, Callable[[Json], Awaitable[Json]]] = {
            "connect": self.connect, "code": self.code, "password": self.password,
            "back": self.back, "demo": self.demo, "read": self.read, "decide": self.decide,
            "leave": self.leave, "stop": self.stop, "words": self.words,
            "sign-out": self.sign_out,
        }

    async def handle(self, method: str, name: str, data: Any = None) -> Reply:
        """Return a status and a body. Never raises."""
        try:
            if method == "GET" and name in self.reads:
                return 200, self.reads[name]()
            if method == "POST" and name in self.writes:
                if not isinstance(data, dict):
                    raise Problem("The request was not readable.")
                return 200, await self.writes[name](data)
            return 404, {"error": "There is nothing at this address."}
        except Problem as err:
            return 400, {"error": err.message, "field": err.field}
        except Wait as err:
            return 429, {"error": f"Telegram asked for a break of {spoken(err.seconds)}. "
                                  "Try again after that."}
        except Exception:
            log.exception("Request failed: %s %s", method, name)
            return 500, {"error": "Something went wrong. The window running the app shows "
                                  "the details."}

    def chats(self) -> Json:
        return {"chats": self.service.rows(), "habits": self.service.offers()}

    async def connect(self, data: Json) -> Json:
        await self.service.connect(data.get("phone"), data.get("api_id"), data.get("api_hash"))
        return self.service.state()

    async def code(self, data: Json) -> Json:
        await self.service.code(data.get("code"))
        return self.service.state()

    async def password(self, data: Json) -> Json:
        await self.service.password(data.get("password"))
        return self.service.state()

    async def back(self, _: Json) -> Json:
        self.service.back()
        return self.service.state()

    async def demo(self, _: Json) -> Json:
        await self.service.start_demo()
        return self.service.state()

    async def read(self, _: Json) -> Json:
        self.service.read_again()
        return self.service.state()

    async def decide(self, data: Json) -> Json:
        self.service.decide(data.get("ids"), data.get("decision"))
        return self.chats()

    async def leave(self, data: Json) -> Json:
        self.service.leave(data.get("ids"), data.get("typed"))
        return self.service.state()

    async def stop(self, _: Json) -> Json:
        self.service.stop()
        return self.service.state()

    async def words(self, data: Json) -> Json:
        self.service.set_words(data)
        return self.chats()

    async def sign_out(self, data: Json) -> Json:
        await self.service.sign_out(erase=data.get("erase") is True)
        return self.service.state()
