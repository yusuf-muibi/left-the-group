"""What the page can ask for, and the checks before anything is left."""

import asyncio
import logging
import random
import re

from .models import AlreadyOut, Problem, Wait
from .rules import DECISIONS, LEAVE, STAY, split_words, suggest

log = logging.getLogger("left_the_group")

LONGEST_WAIT = 30 * 60  # stop and tell the person instead of waiting longer than this


def spoken(seconds):
    if seconds < 90:
        return f"{seconds} seconds"
    minutes = -(-seconds // 60)
    return f"{minutes} minutes" if minutes < 90 else f"{-(-minutes // 60)} hours"


class Service:
    def __init__(self, store, telegram, pause=(3, 6), demo=False):
        self.store, self.telegram, self.pause, self.demo = store, telegram, pause, demo
        self.stage = "phone"  # phone, code, password, reading, review, leaving, done
        self.hint = self.name = self.error = ""
        self.found = 0
        self.chats = {}
        self.decided = {}
        self.run = None  # progress of the current or last leaving run
        self._task = None
        self._stop = asyncio.Event()
        self._login = asyncio.Lock()

    # ---- starting and stopping
    async def start(self):
        """Pick up a saved login, if there is one."""
        keys = self.store.keys()
        if not keys:
            return
        try:
            await self.telegram.open(keys)
            if await self.telegram.signed_in():
                await self._enter()
        except (Problem, Wait) as err:
            self.error = getattr(err, "message", "") or "Telegram asked us to wait. Try later."

    async def shutdown(self):
        await self._cancel()
        await self.telegram.close()

    async def _cancel(self):
        if self._task and not self._task.done():
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        self._task = None

    def _busy(self):
        return bool(self._task and not self._task.done())

    def _need(self, *stages):
        if self.stage not in stages:
            raise Problem("The page is out of date. Refresh it.")

    # ---- signing in
    async def connect(self, phone, api_id="", api_hash=""):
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

    async def code(self, code):
        async with self._login:
            self._need("code")
            code = re.sub(r"\D", "", str(code or ""))
            if not code:
                raise Problem("Type the code Telegram sent you.", "code")
            if await self.telegram.enter_code(code):
                await self._enter()
            else:
                self.stage = "password"

    async def password(self, password):
        async with self._login:
            self._need("password")
            if not password:
                raise Problem("Type your Telegram password.", "password")
            await self.telegram.enter_password(str(password))
            await self._enter()

    async def back(self):
        self._need("code", "password")
        self.stage = "phone"

    async def _enter(self):
        self.name = await self.telegram.my_name()
        self.decided = self.store.decisions()
        self._begin_reading()

    # ---- reading the list
    async def read_again(self):
        self._need("review", "done")
        self._begin_reading()

    def _begin_reading(self):
        self.stage, self.found, self.error = "reading", 0, ""
        self._task = asyncio.create_task(self._read())

    async def _read(self):
        chats = {}
        try:
            async for chat in self.telegram.chats():
                chats[chat.id] = chat
                self.found = len(chats)
            self.chats = chats
        except Wait as err:
            self.error = f"Telegram asked for a break of {spoken(err.seconds)}. Read the list again after that."
        except Exception:
            log.exception("Reading the chats failed")
            self.error = "The list did not finish loading. Check your internet and read it again."
        self.stage = "review"

    # ---- deciding
    def rows(self):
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

    def _known(self, ids):
        if not isinstance(ids, list) or not ids:
            raise Problem("Choose at least one chat.")
        try:
            ids = list(dict.fromkeys(int(i) for i in ids))
        except (TypeError, ValueError) as err:
            raise Problem("The page is out of date. Refresh it.") from err
        if any(i not in self.chats for i in ids):
            raise Problem("The page is out of date. Refresh it.")
        return ids

    def decide(self, ids, decision):
        self._need("review")
        if decision not in DECISIONS:
            raise Problem("Choose leave, unsure or stay.")
        ids = self._known(ids)
        if decision != STAY and any(self.chats[i].managed for i in ids):
            raise Problem("You run one of these, so it stays.")
        self.decided.update(dict.fromkeys(ids, decision))
        self.store.save_decisions(self.decided)

    def set_words(self, words):
        self._need("phone", "code", "password", "review", "done")
        if not isinstance(words, dict):
            raise Problem("The words did not arrive. Try again.")
        self.store.save_words({k: split_words(words.get(k)) for k in ("always", "keep", "spam")})

    # ---- leaving
    def leave(self, ids, typed):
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
        self.run = {"total": len(chats), "left": [], "failed": [], "note": "", "stopped": False,
                    "queue": [{"id": str(c.id), "title": c.title} for c in chats]}
        self._stop.clear()
        self.stage = "leaving"
        self._task = asyncio.create_task(self._leave(chats))

    def stop(self):
        self._stop.set()

    async def _rest(self, seconds):
        """Sleep, but wake at once when the person presses stop."""
        try:
            await asyncio.wait_for(self._stop.wait(), seconds)
        except TimeoutError:
            pass

    async def _leave(self, chats):
        run = self.run
        try:
            for i, chat in enumerate(chats):
                if i:
                    await self._rest(random.uniform(*self.pause))  # keeps Telegram happy
                if self._stop.is_set() or not await self._leave_one(chat):
                    break
        except Exception:
            log.exception("Leaving stopped")
            run["note"] = "Something went wrong, so it stopped. Read the list again to carry on."
        run["stopped"] = len(run["left"]) + len(run["failed"]) < run["total"]
        self.stage = "done"

    async def _leave_one(self, chat):
        """Return False when the whole run should end."""
        run = self.run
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
            self.chats.pop(chat.id, None)
            if self.decided.pop(chat.id, None):
                self.store.save_decisions(self.decided)
            return True
        run["failed"].append({"id": str(chat.id), "title": chat.title,
                              "why": "Telegram kept asking us to wait"})
        return True

    # ---- the end
    async def sign_out(self):
        if self.stage == "leaving":
            raise Problem("Stop leaving first.")
        await self._cancel()
        await self.telegram.sign_out()
        self.store.forget_login()
        self.chats, self.decided, self.run = {}, {}, None
        self.stage, self.name, self.error = "phone", "", ""

    def state(self):
        return {"stage": self.stage, "hint": self.hint, "name": self.name, "error": self.error,
                "found": self.found, "demo": self.demo, "run": self.run,
                "has_keys": self.demo or bool(self.store.keys()),
                "pause": sum(self.pause) / 2}
