"""What the app needs from Telegram, and nothing more.

`telegram.Telegram` does it for real and `demo.DemoTelegram` pretends to, so the
rest of the app never knows which one it has.
"""

from collections.abc import AsyncIterator
from typing import Protocol

from .models import Chat

Keys = tuple[int, str]


class Gateway(Protocol):
    async def open(self, keys: Keys | None) -> None: ...

    async def close(self) -> None: ...

    async def signed_in(self) -> bool: ...

    async def send_code(self, phone: str) -> str:
        """Ask Telegram to send a login code. Return where it went, in words."""
        ...

    async def enter_code(self, code: str) -> bool:
        """Return True when signed in, False when Telegram also wants the password."""
        ...

    async def enter_password(self, password: str) -> None: ...

    async def my_name(self) -> str: ...

    def chats(self) -> AsyncIterator[Chat]: ...

    async def leave(self, chat_id: int) -> None: ...

    async def sign_out(self) -> None: ...
