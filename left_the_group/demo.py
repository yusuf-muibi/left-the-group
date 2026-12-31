"""Invented chats, so anyone can try the page without a Telegram account."""

import asyncio
from collections.abc import AsyncIterator
from datetime import date, timedelta

from .gateway import Keys
from .models import Chat, Problem

# title, kind, members, days since the last message, unread
CHATS = """
Crypto Pump Signals VIP|channel|48210|0|1932
Forex Kings Academy|group|9120|1|804
Bet9ja Sure Odds Daily|channel|73400|0|2210
Airdrop Hunters 🚀|group|15020|0|990
Double Your USDT in 24hrs|channel|3120|12|61
𝐁𝐈𝐓𝐂𝐎𝐈𝐍 Millionaires Club|group|22018|3|540
CryptoVip_Room|group|1804|210|12
NFT Presale Alerts|channel|9004|402|330
Quick Loan No Collateral|channel|2811|9|44
Binary Options Mentor|channel|6402|88|120
Earn Daily From Home|group|11870|0|1450
Casino Bonus Codes|channel|30120|2|77
Trading Room 24/7|group|5400|1|3021
Cheap Data & Airtime|group|1980|30|18
Investment Club Lagos|group|870|45|9
Hookup Zone 18+|group|40200|0|812
Jackpot Predictions|channel|18090|5|95
USDT Buyers and Sellers|group|2600|0|640
Python Developers Nigeria|group|18400|0|212
Data Science Study Group|group|3120|1|48
Masters Scholarships 2027|channel|64010|0|19
CSC 401 Classmates|group|148|2|6
Machine Learning Papers|channel|22400|1|31
IELTS Speaking Partners|group|5120|4|15
Family 💚|group|14|0|3
Final Year Project Thesis Help|group|930|70|0
Library of Free Textbooks|channel|41020|6|22
Women in Engineering Network|group|760|3|8
Data Mining Reading Club|group|210|19|2
NYSC Batch B Updates|channel|55200|140|410
Forex Trading Course for Students|group|7702|2|390
Learn Crypto the Right Way|channel|12033|33|102
Weekend Football Boys|group|23|1|40
Estate Residents Block C|group|96|0|71
Old Office Gist|group|31|620|0
Movies HD 2024|channel|88120|510|1204
New Movies Daily|channel|51200|1|870
Nollywood Movies Zone|channel|40310|0|655
Movies and Series Plug|group|9120|2|340
Korean Movies Hub|channel|27400|3|198
Memes Without Borders|channel|120400|0|3307
Buy & Sell Yaba|group|14300|0|2045
Tunde & Amaka Wedding|group|180|730|0
Phone Deals UK Used|channel|9320|15|260
Chop Life Abuja|group|2210|240|55
Gospel Songs Download|channel|33040|8|61
Street Photography Walks|group|640|5|4
Remote Jobs Daily|channel|91200|0|530
"""


def demo_chats() -> list[Chat]:
    today = date.today()
    chats = []
    for i, line in enumerate(CHATS.strip().splitlines(), 1):
        title, kind, members, days, unread = line.split("|")
        public = "".join(c for c in title if c.isascii() and c.isalnum()).lower()
        chats.append(Chat(
            id=-i, title=title, kind=kind, members=int(members), unread=int(unread),
            last_active=(today - timedelta(days=int(days))).isoformat(),
            # Telegram names cannot start with _, so these links lead to nobody
            username=f"_{public}"[:32] if kind == "channel" else "",
            managed=title in ("CSC 401 Classmates", "Street Photography Walks"),
            scam=title.startswith("Double Your"),
        ))
    return chats


class DemoTelegram:
    """Behaves like Telegram. The code is 12345 and the password is demo."""

    def __init__(self, delay: float = 1) -> None:
        self._delay = delay  # tests use 0
        self._in, self._chats = False, demo_chats()

    async def open(self, keys: Keys | None) -> None:
        pass

    async def close(self) -> None:
        pass

    async def signed_in(self) -> bool:
        return self._in

    async def send_code(self, phone: str) -> str:
        await asyncio.sleep(0.4 * self._delay)
        return "This is a demo, so no code was sent. Type 12345."

    async def enter_code(self, code: str) -> bool:
        if code != "12345":
            raise Problem("That is not the code. In this demo it is 12345.", "code")
        return False

    async def enter_password(self, password: str) -> None:
        if password != "demo":
            raise Problem("That is not the password. In this demo it is demo.", "password")
        self._in = True

    async def my_name(self) -> str:
        return "Demo"

    async def chats(self) -> AsyncIterator[Chat]:
        for chat in list(self._chats):
            await asyncio.sleep(0.02 * self._delay)
            yield chat

    async def leave(self, chat_id: int) -> None:
        await asyncio.sleep(0.2 * self._delay)
        self._chats = [c for c in self._chats if c.id != chat_id]

    async def sign_out(self) -> None:
        self._in, self._chats = False, demo_chats()
