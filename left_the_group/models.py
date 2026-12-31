from dataclasses import dataclass


@dataclass
class Chat:
    id: int
    title: str
    kind: str = "group"  # or "channel"
    username: str = ""
    members: int = 0
    unread: int = 0
    last_active: str = ""  # YYYY-MM-DD
    managed: bool = False  # the person owns it or is an admin
    paid: bool = False
    scam: bool = False

    @property
    def link(self):
        return f"https://t.me/{self.username}" if self.username else ""


class Problem(Exception):
    """Something the person can read and act on."""

    def __init__(self, message, field=""):
        super().__init__(message)
        self.message, self.field = message, field


class Wait(Exception):
    """Telegram asked us to slow down."""

    def __init__(self, seconds):
        super().__init__(f"wait {seconds}s")
        self.seconds = seconds


class AlreadyOut(Exception):
    """The person is no longer in the chat."""
