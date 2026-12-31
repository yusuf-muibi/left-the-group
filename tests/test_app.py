import asyncio
import csv
import io

import pytest

from left_the_group.demo import DemoTelegram
from left_the_group.models import AlreadyOut, Problem, Wait
from left_the_group.server import build
from left_the_group.service import Service
from left_the_group.store import Store

KEYS = {"api_id": "1234567", "api_hash": "0123456789abcdef" * 2}


class Page:
    """Talks to the server the way the real page does."""

    def __init__(self, client, service):
        self.client, self.service = client, service
        self.origin = f"http://127.0.0.1:{client.port}"

    async def post(self, path, data=None, **headers):
        r = await self.client.post(path, json=data or {}, headers={"Origin": self.origin} | headers)
        return r.status, await r.json()

    async def chats(self):
        return {c["title"]: c for c in (await (await self.client.get("/api/chats")).json())["chats"]}

    async def until(self, stage):
        for _ in range(300):
            if self.service.stage == stage:
                return
            await asyncio.sleep(0.02)
        raise AssertionError(f"still {self.service.stage}")

    async def sign_in(self):
        await self.post("/api/connect", {"phone": "+234 803 000 0000", **KEYS})
        await self.post("/api/code", {"code": "12345"})
        await self.post("/api/password", {"password": "demo"})
        await self.until("review")


@pytest.fixture
async def page(aiohttp_client, tmp_path):
    service = Service(Store(tmp_path), DemoTelegram(delay=0), pause=(0, 0))
    return Page(await aiohttp_client(build(service)), service)


async def leaving(page):
    return [c["id"] for c in (await page.chats()).values() if c["decision"] == "leave"]


async def test_other_websites_are_refused(page):
    assert (await page.post("/api/sign-out", Origin="http://evil.example"))[0] == 403
    assert (await page.client.post("/api/sign-out", json={})).status == 403
    assert (await page.client.get("/api/chats", headers={"Host": "evil.example"})).status == 403
    r = await page.client.post("/api/sign-out", data="{}", headers={"Origin": page.origin})
    assert r.status == 403


async def test_page_is_served_with_a_strict_policy(page):
    r = await page.client.get("/")
    assert r.status == 200 and "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert (await page.client.get("/static/style.css")).status == 200
    assert (await page.client.get("/static/../store.py")).status == 404


@pytest.mark.parametrize("change, field", [
    ({"phone": "0803 000 0000"}, "phone"), ({"api_id": "abc"}, "api_id"),
    ({"api_hash": "short"}, "api_hash"),
])
async def test_bad_details_name_the_field(page, change, field):
    status, data = await page.post("/api/connect", {"phone": "+2348030000000", **KEYS, **change})
    assert status == 400 and data["field"] == field
    assert page.service.store.keys() is None


async def test_sign_in_step_by_step(page):
    _, state = await page.post("/api/connect", {"phone": "+2348030000000", **KEYS})
    assert state["stage"] == "code"
    status, data = await page.post("/api/code", {"code": "999"})
    assert status == 400 and data["field"] == "code"
    assert (await page.post("/api/code", {"code": "1 2345"}))[1]["stage"] == "password"
    assert (await page.post("/api/password", {"password": "no"}))[0] == 400
    assert (await page.post("/api/password", {"password": "demo"}))[1]["stage"] == "reading"
    await page.until("review")
    assert (await page.post("/api/connect", {"phone": "+2348030000000"}))[0] == 400


async def test_decisions_survive_a_restart(page):
    await page.sign_in()
    chat = (await page.chats())["Weekend Football Boys"]
    assert chat["decision"] == "unsure"
    await page.post("/api/decide", {"ids": [chat["id"]], "decision": "leave"})
    again = Service(page.service.store, DemoTelegram(delay=0))
    assert again.store.decisions() == {int(chat["id"]): "leave"}


async def test_chats_you_run_can_never_be_left(page):
    await page.sign_in()
    mine = (await page.chats())["CSC 401 Classmates"]
    assert mine["locked"] and mine["decision"] == "stay"
    assert (await page.post("/api/decide", {"ids": [mine["id"]], "decision": "leave"}))[0] == 400
    assert (await page.post("/api/leave", {"ids": [mine["id"]], "typed": "LEAVE"}))[0] == 400
    # Even with an old saved decision
    page.service.decided[int(mine["id"])] = "leave"
    assert (await page.chats())["CSC 401 Classmates"]["decision"] == "stay"


async def test_leaving_needs_the_word_and_the_same_list(page):
    await page.sign_in()
    ids = await leaving(page)
    assert (await page.post("/api/leave", {"ids": ids, "typed": "leave"}))[0] == 400
    assert (await page.post("/api/leave", {"ids": ids[1:], "typed": "LEAVE"}))[0] == 400
    assert (await page.post("/api/leave", {"ids": [], "typed": "LEAVE"}))[0] == 400
    assert page.service.stage == "review" and not page.service.store.history()


async def test_leaving_leaves_only_the_list(page):
    await page.sign_in()
    before, ids = await page.chats(), await leaving(page)
    page.service.telegram.leave = quick(page.service.telegram)
    await page.post("/api/leave", {"ids": ids, "typed": "LEAVE"})
    await page.until("done")
    after = await page.chats()
    assert {c["id"] for c in before.values()} - {c["id"] for c in after.values()} == set(ids)
    assert len(page.service.store.history()) == len(ids)
    assert not page.service.run["stopped"]


def quick(telegram, **surprises):
    """Leave at once. A title in `surprises` raises those errors first."""
    async def leave(chat_id):
        chat = next(c for c in telegram._chats if c.id == chat_id)
        if surprises.get(chat.title):
            raise surprises[chat.title].pop(0)
        telegram._chats.remove(chat)
    return leave


async def test_trouble_while_leaving(page):
    await page.sign_in()
    page.service._rest = lambda _: asyncio.sleep(0)
    page.service.telegram.leave = quick(page.service.telegram, **{
        "Forex Kings Academy": [Wait(3)], "Casino Bonus Codes": [Problem("No.")],
        "Crypto Pump Signals VIP": [AlreadyOut()],
    })
    ids = await leaving(page) + [(await page.chats())["Forex Kings Academy"]["id"]]
    await page.post("/api/decide", {"ids": [ids[-1]], "decision": "leave"})
    await page.post("/api/leave", {"ids": ids, "typed": "LEAVE"})
    await page.until("done")
    run = page.service.run
    assert [f["title"] for f in run["failed"]] == ["Casino Bonus Codes"]
    assert "Forex Kings Academy" in [c["title"] for c in run["left"]]
    assert "Casino Bonus Codes" in await page.chats()


async def test_a_long_break_ends_the_run(page):
    await page.sign_in()
    ids = await leaving(page)

    async def refuse(_):
        raise Wait(7200)
    page.service.telegram.leave = refuse
    await page.post("/api/leave", {"ids": ids, "typed": "LEAVE"})
    await page.until("done")
    assert page.service.run["stopped"] and "2 hours" in page.service.run["note"]
    assert len(await leaving(page)) == len(ids)


async def test_stop(page):
    await page.sign_in()
    page.service.pause = (30, 30)
    await page.post("/api/leave", {"ids": await leaving(page), "typed": "LEAVE"})
    await asyncio.sleep(0.1)
    await page.post("/api/stop")
    await page.until("done")
    assert page.service.run["stopped"] and len(page.service.run["left"]) == 1


async def test_words_change_the_suggestions(page):
    await page.sign_in()
    words = await (await page.client.get("/api/words")).json()
    words["always"].append("football*")
    _, data = await page.post("/api/words", words)
    assert next(c for c in data["chats"] if "Football" in c["title"])["decision"] == "stay"


async def test_csv_cannot_run_formulas(page):
    await page.sign_in()
    next(iter(page.service.chats.values())).title = "=HYPERLINK(1)"
    text = (await (await page.client.get("/api/chats.csv")).read()).decode("utf-8-sig")
    assert "'=HYPERLINK(1)" in [r["title"] for r in csv.DictReader(io.StringIO(text))]


async def test_sign_out_forgets_the_login(page):
    await page.sign_in()
    assert page.service.store.keys()
    assert (await page.post("/api/sign-out"))[1]["stage"] == "phone"
    assert page.service.store.keys() is None and not await page.chats()
