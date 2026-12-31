"""Suggest what to do with a chat, from its name alone.

A suggestion is never an action. The person decides, and the server only leaves
chats the person has put in "leave".
"""

import re
import unicodedata
from collections.abc import Iterable

from .models import Chat

LEAVE, UNSURE, STAY = "leave", "unsure", "stay"
DECISIONS = (LEAVE, UNSURE, STAY)

Match = tuple[int, int, str]  # start, end, word

# Case does not matter and whole words are matched. A * at the end matches
# anything that starts that way, so scholar* also finds "scholarship".
DEFAULT_WORDS: dict[str, str | list[str]] = {
    # Always stays, even when the name also has a spam word.
    "always": ["family"],
    "keep": """
        school*, scholar*, universit*, polytechnic*, college*, student*, educat*, academ*,
        course*, class, classes, classmate*, classroom*, lecture*, tutor*, learn, learning,
        learners, study, studies, exam, exams, examination*, thesis, masters, msc, phd, bsc,
        hnd, degree, research*, bootcamp*, training, trainings, certificat*, jamb, waec, neco,
        utme, ielts, toefl, gre, gmat, nysc, alx, data science, data analy*, data engineer*,
        data mining, machine learning, python, programming, developer*, coding, engineering,
        library, hackathon*, fellowship*
    """,
    "spam": """
        crypto*, bitcoin*, btc, usdt, eth, forex*, fx, signals, pump, pumps, airdrop*, giveaway*,
        invest, investment*, investor*, profit*, earn, earning*, bet, bets, betting, bet9ja,
        sportybet, 1xbet, odds, casino*, jackpot*, gambl*, trading, trader*, binary option*,
        double your, loan, loans, carding, cashout, xxx, 18+, dating, hookup*, nft*, presale*,
        mining, ponzi, mlm, cheap data
    """,
}


def split_words(text: str | Iterable[str] | None) -> list[str]:
    """Accept a list, or text separated by commas or new lines."""
    parts = re.split(r"[,\n]", text or "") if isinstance(text, str | None) else text
    words = (" ".join(str(p).split()).lower() for p in parts)
    return list(dict.fromkeys(w for w in words if w.strip("* ")))


def default_words() -> dict[str, list[str]]:
    return {kind: split_words(words) for kind, words in DEFAULT_WORDS.items()}


def clean(text: str) -> str:
    """Turn fancy lettering into plain text and split joined words."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(
        c for c in text if not unicodedata.combining(c) and unicodedata.category(c) != "Cf"
    ).replace("_", " ")
    apart = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)  # CryptoVip becomes Crypto Vip
    return re.sub(r"[^\S\n]+", " ", f"{text}\n{apart}").lower()


def find_words(words: Iterable[str], text: str) -> list[Match]:
    """Every match as (start, end, word)."""
    found = []
    for word in words:
        end = "" if word.endswith("*") else r"(?!\w)"
        plain = word.rstrip("*")
        for m in re.finditer(r"(?<!\w)" + re.escape(plain) + end, text):
            found.append((m.start(), m.end(), plain))
    return found


def _outside(matches: list[Match], others: list[Match]) -> list[Match]:
    """Drop a match that is only part of a longer phrase: "mining" in "data mining"."""
    return [
        m for m in matches
        if not any(o[0] <= m[0] and m[1] <= o[1] and o[1] - o[0] > m[1] - m[0] for o in others)
    ]


def suggest(chat: Chat, words: dict[str, list[str]]) -> tuple[str, str]:
    """Return (decision, reason) for a chat."""
    if chat.managed:
        return STAY, "You run this one"
    if chat.paid:
        return STAY, "You pay for this one"
    text = clean(chat.title) + "\n" + clean(chat.username)
    always = find_words(words["always"], text)
    if always:
        return STAY, f"You always keep “{always[0][2]}”"
    if chat.scam:
        return LEAVE, "Telegram marked it as a scam"
    keep, spam = find_words(words["keep"], text), find_words(words["spam"], text)
    keep, spam = _outside(keep, spam), _outside(spam, keep)
    if keep and spam:
        return UNSURE, f"Has “{keep[0][2]}” but also “{spam[0][2]}”"
    if keep:
        return STAY, f"Has “{keep[0][2]}”"
    if spam:
        return LEAVE, f"Has “{spam[0][2]}”"
    return UNSURE, "Nothing in the name to go on"
