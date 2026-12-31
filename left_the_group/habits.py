"""Learn from the person's own choices.

This is counting, not guessing. If every chat with "movies" that someone has
sorted went the same way, offer to do the same with the ones still waiting.
It only ever offers. Nothing moves until the person agrees.
"""

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .models import Chat
from .rules import LEAVE, STAY, clean

ENOUGH = 3  # chats sorted the same way before a word counts as a habit
MOST = 3  # offers shown at once

# Words that say nothing about a chat
COMMON = frozenset({
    "all", "and", "are", "best", "channel", "channels", "chat", "chats", "club", "community",
    "for", "from", "get", "group", "groups", "how", "new", "not", "official", "online", "our",
    "real", "room", "team", "the", "top", "what", "who", "with", "world", "you", "your",
})


@dataclass(frozen=True)
class Habit:
    word: str
    decision: str
    seen: int  # how many the person already sorted this way
    ids: tuple[int, ...]  # chats still waiting that have the word


def words_in(title: str) -> set[str]:
    found = re.findall(r"[^\W\d_]{3,}", clean(title))
    return {w for w in found if w not in COMMON}


def habits(chats: Iterable[Chat], chosen: Mapping[int, str],
           waiting: set[int]) -> list[Habit]:
    """`chosen` is what the person decided, `waiting` the chats nobody has decided on."""
    votes: dict[str, dict[str, int]] = defaultdict(lambda: {LEAVE: 0, STAY: 0})
    open_ids: dict[str, list[int]] = defaultdict(list)

    for chat in chats:
        decision = chosen.get(chat.id)
        for word in words_in(chat.title):
            if decision in (LEAVE, STAY):
                votes[word][decision] += 1
            elif chat.id in waiting:
                open_ids[word].append(chat.id)

    found = []
    for word, ids in open_ids.items():
        leave, stay = votes[word][LEAVE], votes[word][STAY]
        if leave and stay:
            continue  # the person treats this word both ways
        if leave + stay >= ENOUGH:
            found.append(Habit(word, LEAVE if leave else STAY, leave + stay, tuple(sorted(ids))))
    found.sort(key=lambda h: (-len(h.ids), -h.seen, h.word))

    # One offer per set of chats, so "movies" and "movie" do not both ask about the same one
    offers: list[Habit] = []
    covered: set[int] = set()
    for habit in found:
        if not covered.issuperset(habit.ids):
            offers.append(habit)
            covered.update(habit.ids)
    return offers[:MOST]
