"""What the page can ask for, and the checks before anything is left."""

import asyncio
import contextlib
import logging
import random
import re
from typing import Any

from .gateway import Gateway
from .habits import habits
from .models import AlreadyOut, Chat, Problem, Wait
from .rules import DECISIONS, LEAVE, STAY, UNSURE, split_words, suggest
from .store import Store

log = logging.getLogger("left_the_group")

LONGEST_WAIT = 30 * 60  # stop and tell the person instead of waiting longer than this


def spoken(seconds: int) -> str:
    if seconds < 90:
        return f"{seconds} seconds"
    minutes = -(-seconds // 60)
    return f"{minutes} minutes" if minutes < 90 else f"{-(-minutes // 60)} hours"


class Service:
    def __init__(self, store: Store, telegram: Gateway, pause: tuple[float, float] = (3, 6),
                 demo: bool = False) -> None:
        self.store, self.telegram, self.pause, self.demo = store, telegram, pause, demo
        # starting, phone, code, password, reading, review, leaving, checking, done
        self.stage = "phone"
        self.hint = self.name = self.error = ""
        self.found = 0
        self.chats: dict[int, Chat] = {}
        self.decided: dict[int, str] = {}
        self.run: dict[str, Any] | None = None  # the current or last leaving run
        self._task: asyncio.Task[None] | None = None
        self._stop = asyncio.Event()
        self._login = asyncio.Lock()

    # ---- starting and stopping
    def start(self) -> None:
        """Pick up a saved login, if there is one, without holding up the page."""
        if self.store.keys():
            self.stage = "starting"
            self._task = asyncio.create_task(self._resume())

    async def _resume(self) -> None:
        try:
            await self.telegram.open(self.store.keys())
            if await self.telegram.signed_in():
                await self._enter()
                return
        except Wait as err:
            self.error = f"Telegram asked for a break of {spoken(err.seconds)}. Try after that."
        except Problem as err:
            self.error = err.message
        except Exception:
            log.exception("Could not pick up the saved login")
            self.error = "Could not reach Telegram. Check your internet and try again."
        self.stage = "phone"

    async def start_demo(self) -> None:
        """The demo needs no number, so it never asks for one."""
        self._need("phone")
        if not self.demo:
            raise Problem("This is the real app. Connect your Telegram instead.")
        await self.telegram.enter_password("demo")
        await self._enter()

    async def shutdown(self) -> None:
        await self._cancel()
        await self.telegram.close()

    async def _cancel(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        self._task = None

    def _busy(self) -> bool:
        return bool(self._task and not self._task.done())

    def _need(self, *stages: str) -> None:
        if self.stage not in stages:
            raise Problem("The page is out of date. Refresh it.")

    # ---- signing in
    async def connect(self, phone: Any, api_id: Any = "", api_hash: Any = "") -> None:
        async with self._login:
            self._need("phone", "code", "password")
            phone = re.sub(r"[\s()\-.]", "", str(phone or ""))
            if phone.startswith("00"):
                phone = "+" + phone[2:]
            if not re.fullmatch(r"\+\d{7,15}", phone):
                raise Problem("Start with + and your country code, for example +234 803 000 0000.",
                              "phone")
            api_id, api_hash = str(api_id or "").strip(), str(api_hash or "").strip()
            keys = self.store.keys()
            if api_id or api_hash or not (keys or self.demo):
                if not re.fullmatch(r"\d{1,10}", api_id):
                    raise Problem("The api_id is a number, for example 1234567.", "api_id")
                if not re.fullmatch(r"[0-9a-fA-F]{32}", api_hash):
                    raise Problem("The api_hash has 32 letters and numbers. Copy all of it.",
                                  "api_hash")
                keys = int(api_id), api_hash
            self.error = ""
            await self.telegram.open(keys)
            self.hint = await self.telegram.send_code(phone)
            if keys and not self.demo:
                self.store.save_keys(*keys)
            self.stage = "code"

    async def code(self, code: Any) -> None:
        async with self._login:
            self._need("code")
            code = re.sub(r"\D", "", str(code or ""))
            if not code:
                raise Problem("Type the code Telegram sent you.", "code")
            if await self.telegram.enter_code(code):
                await self._enter()
            else:
                self.stage = "password"

    async def password(self, password: Any) -> None:
        async with self._login:
            self._need("password")
            if not password:
                raise Problem("Type your Telegram password.", "password")
            await self.telegram.enter_password(str(password))
            await self._enter()

    def back(self) -> None:
        self._need("code", "password")
        self.stage = "phone"

    async def _enter(self) -> None:
        self.name = await self.telegram.my_name()
        self.decided = self.store.decisions()
        self._begin_reading()

    # ---- reading the list
    def read_again(self) -> None:
        self._need("review", "done")
        self._begin_reading()

    def _begin_reading(self) -> None:
        self.stage, self.found, self.error = "reading", 0, ""
        self._task = asyncio.create_task(self._read())

    async def _read(self) -> None:
        try:
            self.chats = await self._fetch()
        except Wait as err:
            self.error = (f"Telegram asked for a break of {spoken(err.seconds)}. "
                          "Read the list again after that.")
        except Exception:
            log.exception("Reading the chats failed")
            self.error = "The list did not finish loading. Check your internet and read it again."
        self.stage = "review"

    async def _fetch(self) -> dict[int, Chat]:
        chats: dict[int, Chat] = {}
        async for chat in self.telegram.chats():
            chats[chat.id] = chat
            self.found = len(chats)
        return chats

    # ---- deciding
    def offers(self) -> list[dict[str, Any]]:
        """Chats that look like ones the person already sorted by hand."""
        waiting = {int(r["id"]) for r in self.rows() if r["decision"] == UNSURE}
        chosen = {i: d for i, d in self.decided.items() if d != UNSURE}
        waiting -= {i for i, d in self.decided.items() if d == UNSURE}  # parked on purpose
        return [{"word": h.word, "decision": h.decision, "seen": h.seen,
                 "ids": [str(i) for i in h.ids]}
                for h in habits(self.chats.values(), chosen, waiting)]

    def rows(self) -> list[dict[str, Any]]:
        words = self.store.words()
        rows = []
        for chat in self.chats.values():
            decision, reason = suggest(chat, words)
            mine = self.decided.get(chat.id)
            if mine and not chat.managed:
                if mine != decision:
                    reason = "You chose this"
                decision = mine
            rows.append({
                "id": str(chat.id), "title": chat.title, "kind": chat.kind, "link": chat.link,
                "members": chat.members, "unread": chat.unread, "last_active": chat.last_active,
                "locked": chat.managed, "decision": decision, "reason": reason,
            })
        return sorted(rows, key=lambda r: r["title"].casefold())

    def _known(self, ids: Any) -> list[int]:
        if not isinstance(ids, list) or not ids:
            raise Problem("Choose at least one chat.")
        try:
            ids = list(dict.fromkeys(int(i) for i in ids))
        except (TypeError, ValueError) as err:
            raise Problem("The page is out of date. Refresh it.") from err
        if any(i not in self.chats for i in ids):
            raise Problem("The page is out of date. Refresh it.")
        return ids

    def decide(self, ids: Any, decision: Any) -> None:
        self._need("review")
        if decision not in DECISIONS:
            raise Problem("Choose leave, unsure or stay.")
        ids = self._known(ids)
        if decision != STAY and any(self.chats[i].managed for i in ids):
            raise Problem("You run one of these, so it stays.")
        self.decided.update(dict.fromkeys(ids, decision))
        self.store.save_decisions(self.decided)

    def set_words(self, words: Any) -> None:
        self._need("phone", "code", "password", "review", "done")
        if not isinstance(words, dict):
            raise Problem("The words did not arrive. Try again.")
        self.store.save_words({k: split_words(words.get(k)) for k in ("always", "keep", "spam")})

    # ---- leaving
    def leave(self, ids: Any, typed: Any) -> None:
        self._need("review")
        if self._busy():
            raise Problem("Still busy with the last request.")
        if typed != "LEAVE":
            raise Problem("Type LEAVE in capital letters.", "typed")
        ids = self._known(ids)
        # The list the person confirmed must be exactly the list we hold.
        if {str(i) for i in ids} != {r["id"] for r in self.rows() if r["decision"] == LEAVE}:
            raise Problem("The list changed since you opened this. Close it and look again.")
        chats = [self.chats[i] for i in ids]
        if any(c.managed for c in chats):
            raise Problem("You run one of these, so it stays.")
        self.run = {"total": len(chats), "left": [], "failed": [], "back": [], "note": "",
                    "stopped": False, "checked": False, "remaining": 0, "unread": 0,
                    "queue": [{"id": str(c.id), "title": c.title} for c in chats]}
        self._stop.clear()
        self.stage = "leaving"
        self._task = asyncio.create_task(self._leave(chats, self.run))

    def stop(self) -> None:
        self._stop.set()

    async def _rest(self, seconds: float) -> None:
        """Sleep, but wake at once when the person presses stop."""
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(self._stop.wait(), seconds)

    async def _leave(self, chats: list[Chat], run: dict[str, Any]) -> None:
        try:
            for i, chat in enumerate(chats):
                if i:
                    await self._rest(random.uniform(*self.pause))  # keeps Telegram happy
                if self._stop.is_set() or not await self._leave_one(chat, run):
                    break
        except Exception:
            log.exception("Leaving stopped")
            run["note"] = "Something went wrong, so it stopped. Read the list again to carry on."
        run["stopped"] = len(run["left"]) + len(run["failed"]) < run["total"]
        if run["left"]:
            await self._check(run)
        self.stage = "done"

    async def _check(self, run: dict[str, Any]) -> None:
        """Ask Telegram for the list again, so "done" is a fact and not a hope."""
        self.stage = "checking"
        try:
            now = await self._fetch()
        except Exception as err:
            if not isinstance(err, Wait):
                log.exception("Checking failed")
            return  # the page says it could not check
        self.chats = now
        run["back"] = [c for c in run["left"] if int(c["id"]) in now]
        run["left"] = [c for c in run["left"] if int(c["id"]) not in now]
        run["checked"], run["remaining"] = True, len(now)

    async def _leave_one(self, chat: Chat, run: dict[str, Any]) -> bool:
        """Return False when the whole run should end."""
        for _ in range(3):
            try:
                await self.telegram.leave(chat.id)
                self.store.add_history(chat)
            except AlreadyOut:
                pass
            except Wait as err:
                if err.seconds > LONGEST_WAIT:
                    run["note"] = (f"Telegram wants a break of {spoken(err.seconds)}. "
                                   "Come back after that to leave the rest.")
                    return False
                run["note"] = f"Telegram asked for a break of {spoken(err.seconds)}. Waiting."
                await self._rest(err.seconds + 5)
                run["note"] = ""
                if self._stop.is_set():
                    return False
                continue
            except Problem as err:
                run["failed"].append({"id": str(chat.id), "title": chat.title, "why": err.message})
                return True
            run["left"].append({"id": str(chat.id), "title": chat.title, "link": chat.link})
            run["unread"] += chat.unread
            self.chats.pop(chat.id, None)
            if self.decided.pop(chat.id, None):
                self.store.save_decisions(self.decided)
            return True
        run["failed"].append({"id": str(chat.id), "title": chat.title,
                              "why": "Telegram kept asking us to wait"})
        return True

    # ---- the end
    async def sign_out(self, erase: bool = False) -> None:
        if self.stage in ("leaving", "checking"):
            raise Problem("Stop leaving first.")
        await self._cancel()
        await self.telegram.sign_out()
        self.store.forget(everything=erase)
        self.chats, self.decided, self.run = {}, {}, None
        self.stage, self.name, self.error, self.hint, self.found = "phone", "", "", "", 0

    def state(self) -> dict[str, Any]:
        return {"stage": self.stage, "hint": self.hint, "name": self.name, "error": self.error,
                "found": self.found, "demo": self.demo, "run": self.run,
                "has_keys": bool(self.store.keys()),
                "traces": self.store.has_traces(),
                "pause": sum(self.pause) / 2}
