import pytest

from left_the_group.models import Chat
from left_the_group.rules import LEAVE, STAY, UNSURE, default_words, split_words, suggest


def decide(title, **more):
    return suggest(Chat(id=1, title=title, **more), default_words())[0]


@pytest.mark.parametrize("title, expected", [
    ("Crypto Pump Signals", LEAVE),
    ("CryptoVip_Room", LEAVE),
    ("𝐁𝐈𝐓𝐂𝐎𝐈𝐍 Club", LEAVE),
    ("Hookup Zone 18+", LEAVE),
    ("Python Developers", STAY),
    ("Masters Scholarships 2027", STAY),
    ("Data Mining Reading", STAY),        # "mining" alone is spam, the phrase is not
    ("Mining rigs for sale", LEAVE),
    ("Forex Trading Course", UNSURE),     # a word from each side
    ("Family crypto chat", STAY),         # "always" wins
    ("Alphabet soup", UNSURE),            # "bet" inside a word does not count
    ("Weekend football", UNSURE),
])
def test_names(title, expected):
    assert decide(title) == expected


def test_facts_beat_words():
    assert decide("Crypto signals", managed=True) == STAY
    assert decide("Crypto signals", paid=True) == STAY
    assert decide("Python course", scam=True) == LEAVE
    assert decide("Room", username="ForexKings") == LEAVE


def test_split_words():
    assert split_words("Bet, forex*\n bet ,, *") == ["bet", "forex*"]
