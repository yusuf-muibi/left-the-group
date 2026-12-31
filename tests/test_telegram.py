"""The adapter, against a stand-in for Telethon's client. Nothing here goes online."""

from datetime import UTC, datetime
from types import SimpleNamespace as Thing

import pytest
from telethon import errors
from telethon.tl.types import auth

from left_the_group.models import AlreadyOut, Problem, Wait
from left_the_group.store import Store
from left_the_group.telegram import Telegram, to_chat


def dialog(id=-1, name="Room", group=True, channel=False, unread=0, **entity):
    return Thing(id=id, name=name, is_group=group, is_channel=channel, unread_count=unread,
                 date=datetime(2026, 5, 4, tzinfo=UTC), entity=Thing(**entity))


class Client:
    def __init__(self, dialogs=(), **raises):
        self.dialogs, self.raises, self.left = dialogs, raises, []

    def _maybe(self, name):
        if name in self.raises:
            raise self.raises[name]

    async def send_code_request(self, phone):
        self._maybe("send")
        return Thing(phone_code_hash="hash", type=auth.SentCodeTypeApp(length=5))

    async def sign_in(self, *args, **kwargs):
        self._maybe("sign_in")

    async def iter_dialogs(self, ignore_migrated):
        for d in self.dialogs:
            yield d
        self._maybe("dialogs")

    async def delete_dialog(self, entity):
        self._maybe("delete")
        self.left.append(entity)


@pytest.fixture
def telegram(tmp_path):
    def make(*args, **kwargs):
        t = Telegram(Store(tmp_path))
        t.client = Client(*args, **kwargs)
        return t
    return make


async def read(t):
    return [c async for c in t.chats()]


def test_what_a_chat_becomes():
    chat = to_chat(dialog(name="", unread=4, participants_count=None, creator=False,
                          admin_rights=object(), username=None, fake=True,
                          usernames=[Thing(active=False, username="old"),
                                     Thing(active=True, username="new")]))
    assert chat.title and chat.managed and chat.scam and chat.unread == 4
    assert (chat.link, chat.last_active, chat.members) == ("https://t.me/new", "2026-05-04", 0)


async def test_private_chats_and_bots_are_never_listed(telegram):
    t = telegram([dialog(id=1, group=False), dialog(id=2), dialog(id=3, group=False, channel=True),
                  dialog(id=4, group=False, channel=True, monoforum=True)])
    assert [c.id for c in await read(t)] == [2, 3]


@pytest.mark.parametrize("error, field", [
    (errors.ApiIdInvalidError(None), "api_id"),
    (errors.PhoneNumberInvalidError(None), "phone"),
    (errors.PhoneNumberBannedError(None), "phone"),
])
async def test_sending_a_code_explains_what_is_wrong(telegram, error, field):
    with pytest.raises(Problem) as caught:
        await telegram(send=error).send_code("+2348030000000")
    assert caught.value.field == field


async def test_signing_in(telegram):
    assert "Telegram app" in await telegram().send_code("+2348030000000")
    assert await telegram().enter_code("1") is True
    assert await telegram(sign_in=errors.SessionPasswordNeededError(None)).enter_code("1") is False
    for error in (errors.PhoneCodeInvalidError(None), errors.PhoneCodeExpiredError(None)):
        with pytest.raises(Problem):
            await telegram(sign_in=error).enter_code("1")
    with pytest.raises(Problem):
        await telegram(sign_in=errors.PasswordHashInvalidError(None)).enter_password("x")


async def test_leaving(telegram):
    t = telegram([dialog(id=2), dialog(id=5, creator=True)])
    await read(t)
    await t.leave(2)
    assert len(t.client.left) == 1
    with pytest.raises(Problem):
        await t.leave(5)  # refused here too, whatever the rest of the app says
    assert len(t.client.left) == 1


@pytest.mark.parametrize("error, becomes", [
    (errors.FloodWaitError(None, capture=30), Wait),
    (errors.UserNotParticipantError(None), AlreadyOut),
    (errors.ChannelPrivateError(None), Problem),
    (ValueError("no such chat"), Problem),
])
async def test_trouble_while_leaving(telegram, error, becomes):
    t = telegram([dialog(id=2)], delete=error)
    await read(t)
    with pytest.raises(becomes):
        await t.leave(2)


async def test_a_list_cut_short_keeps_the_last_good_one(telegram):
    t = telegram([dialog(id=2)])
    await read(t)
    t.client = Client()
    t.client.raises = {"dialogs": errors.FloodWaitError(None, capture=9)}
    with pytest.raises(Wait):
        await read(t)
    await t.leave(2)
