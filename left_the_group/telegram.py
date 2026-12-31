"""The only file that talks to Telegram."""

from collections.abc import AsyncIterator
from typing import Any

from telethon import TelegramClient, errors
from telethon.tl.types import auth

from .gateway import Keys
from .models import AlreadyOut, Chat, Problem, Wait
from .store import Store

DEVICE = {"device_model": "Left the group", "app_version": "1.0"}


def username_of(entity: Any) -> str:
    if getattr(entity, "username", None):
        return entity.username
    for u in getattr(entity, "usernames", None) or []:
        if getattr(u, "active", False):
            return u.username
    return ""


def is_managed(entity: Any) -> bool:
    return bool(getattr(entity, "creator", False) or getattr(entity, "admin_rights", None))


def to_chat(dialog: Any) -> Chat:
    e = dialog.entity
    return Chat(
        id=dialog.id,
        title=dialog.name or "Chat with no name",
        kind="group" if dialog.is_group else "channel",
        username=username_of(e),
        members=getattr(e, "participants_count", None) or 0,
        unread=dialog.unread_count or 0,
        last_active=dialog.date.strftime("%Y-%m-%d") if dialog.date else "",
        managed=is_managed(e),
        paid=bool(getattr(e, "subscription_until_date", None)),
        scam=bool(getattr(e, "scam", False) or getattr(e, "fake", False)),
    )


class Telegram:
    def __init__(self, store: Store) -> None:
        self.store = store
        self.client: Any = None  # Telethon ships no types
        self.keys: Keys | None = None
        self.phone = self.code_hash = ""
        self.dialogs: dict[int, Any] = {}

    async def open(self, keys: Keys | None) -> None:
        if self.client and self.keys == keys and self.client.is_connected():
            return
        await self.close()
        if keys is None:
            raise Problem("Telegram needs an api_id and api_hash first.", "api_id")
        self.keys = keys
        # Long waits come back to us as FloodWaitError so the page can show them.
        self.client = TelegramClient(str(self.store.session), *keys,
                                     flood_sleep_threshold=5, **DEVICE)
        try:
            await self.client.connect()
        except (OSError, errors.RPCError) as err:
            await self.close()
            raise Problem("Could not reach Telegram. Check your internet and try again.") from err

    async def close(self) -> None:
        if self.client:
            await self.client.disconnect()
            self.client = None

    async def signed_in(self) -> bool:
        return bool(self.client) and await self.client.is_user_authorized()

    async def send_code(self, phone: str) -> str:
        try:
            sent = await self.client.send_code_request(phone)
        except errors.ApiIdInvalidError as err:
            raise Problem("Telegram does not know this api_id and api_hash. "
                          "Copy both again.", "api_id") from err
        except errors.PhoneNumberInvalidError as err:
            raise Problem("Telegram does not know this number. Start with your country code, "
                          "for example +234.", "phone") from err
        except errors.PhoneNumberBannedError as err:
            raise Problem("Telegram has blocked this number.", "phone") from err
        except errors.FloodWaitError as err:
            raise Wait(err.seconds) from err
        except errors.RPCError as err:
            raise Problem(f"Telegram refused: {err}", "phone") from err
        self.phone, self.code_hash = phone, sent.phone_code_hash
        if isinstance(sent.type, auth.SentCodeTypeApp):
            return "Telegram sent a code to the Telegram app on your other devices."
        if isinstance(sent.type, auth.SentCodeTypeEmailCode):
            return "Telegram sent a code to your email."
        return "Telegram sent a code to your phone."

    async def enter_code(self, code: str) -> bool:
        """Return True when signed in, False when Telegram also wants the password."""
        try:
            await self.client.sign_in(self.phone, code, phone_code_hash=self.code_hash)
            return True
        except errors.SessionPasswordNeededError:
            return False
        except errors.PhoneCodeExpiredError as err:
            raise Problem("That code has expired. Ask for a new one.", "code") from err
        except (errors.PhoneCodeInvalidError, errors.PhoneCodeEmptyError) as err:
            raise Problem("That is not the code. Check it and try again.", "code") from err
        except errors.PhoneNumberUnoccupiedError as err:
            raise Problem("There is no Telegram account with this number.", "code") from err
        except errors.FloodWaitError as err:
            raise Wait(err.seconds) from err
        except errors.RPCError as err:
            raise Problem(f"Telegram refused: {err}", "code") from err

    async def enter_password(self, password: str) -> None:
        try:
            await self.client.sign_in(password=password)
        except errors.PasswordHashInvalidError as err:
            raise Problem("That is not the password.", "password") from err
        except errors.FloodWaitError as err:
            raise Wait(err.seconds) from err
        except errors.RPCError as err:
            raise Problem(f"Telegram refused: {err}", "password") from err

    async def my_name(self) -> str:
        me = await self.client.get_me()
        return (me.first_name if me else "") or "you"

    async def chats(self) -> AsyncIterator[Chat]:
        """Every group and channel, archived ones included. Never private chats or bots."""
        found = {}
        try:
            async for d in self.client.iter_dialogs(ignore_migrated=True):
                if (d.is_group or d.is_channel) and not getattr(d.entity, "monoforum", False):
                    found[d.id] = d
                    yield to_chat(d)
        except errors.FloodWaitError as err:
            raise Wait(err.seconds) from err
        self.dialogs = found  # only once the whole list has arrived

    async def leave(self, chat_id: int) -> None:
        dialog = self.dialogs[chat_id]
        if is_managed(dialog.entity):
            raise Problem("You run this one, so it stays.")
        try:
            await self.client.delete_dialog(dialog.entity)
        except errors.FloodWaitError as err:
            raise Wait(err.seconds) from err
        except errors.UserNotParticipantError as err:
            raise AlreadyOut from err
        except (errors.RPCError, ValueError, TypeError) as err:
            raise Problem(str(err)) from err

    async def sign_out(self) -> None:
        if self.client:
            if await self.client.is_user_authorized() and not await self.client.log_out():
                raise Problem("Telegram did not end the login. In Telegram, open Settings, then "
                              "Devices, and end “Left the group” there.")
            await self.close()
        self.keys, self.phone, self.code_hash, self.dialogs = None, "", "", {}
