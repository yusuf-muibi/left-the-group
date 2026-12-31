"""Files kept on this computer. They live outside the code, so Git never sees them."""

import csv
import io
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import Chat
from .rules import DECISIONS, default_words, split_words


def default_folder() -> Path:
    return Path(os.environ.get("LEFT_THE_GROUP_HOME") or Path.home() / ".left-the-group")


def private(path: Path) -> None:
    """Only this user may read it. (On Windows the home folder already does this.)"""
    if path.exists():
        os.chmod(path, 0o700 if path.is_dir() else 0o600)


def safe_cell(text: Any) -> str:
    """One line, and never run by a spreadsheet as a formula."""
    text = " ".join(str(text or "").split())
    return "'" + text if text[:1] in tuple("=+-@") else text


class Store:
    def __init__(self, folder: Path | str | None = None) -> None:
        self.folder = Path(folder or default_folder())
        self.folder.mkdir(parents=True, exist_ok=True)
        private(self.folder)
        self.session = self.folder / "telegram"  # Telethon adds .session

    def _read(self, name: str, fallback: Any) -> Any:
        try:
            return json.loads((self.folder / name).read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return fallback

    def _write(self, name: str, value: Any) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)  # it may have been erased
        private(self.folder)
        path = self.folder / name
        part = path.with_suffix(".part")
        part.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
        private(part)
        part.replace(path)

    # Telegram API key
    def keys(self) -> tuple[int, str] | None:
        saved = self._read("telegram_api.json", None)
        if isinstance(saved, dict) and saved.get("api_id") and saved.get("api_hash"):
            return int(saved["api_id"]), str(saved["api_hash"])
        return None

    def save_keys(self, api_id: int, api_hash: str) -> None:
        self._write("telegram_api.json", {"api_id": api_id, "api_hash": api_hash})
        private(Path(f"{self.session}.session"))

    def forget(self, everything: bool = False) -> None:
        """Delete the login. With `everything`, also the history, the words and the folder."""
        names = ["telegram_api.json", "telegram.session", "telegram.session-journal",
                 "decisions.json"]
        if everything:
            names += ["left.jsonl", "words.json"]
        for name in names:
            (self.folder / name).unlink(missing_ok=True)
        if everything and not any(self.folder.iterdir()):
            self.folder.rmdir()

    def has_traces(self) -> bool:
        return any((self.folder / n).exists() for n in ("left.jsonl", "words.json"))

    # Words
    def words(self) -> dict[str, list[str]]:
        saved, words = self._read("words.json", {}), default_words()
        for kind in words:
            if isinstance(saved, dict) and isinstance(saved.get(kind), list):
                words[kind] = split_words(saved[kind])
        return words

    def save_words(self, words: dict[str, list[str]]) -> None:
        self._write("words.json", words)

    # What the person decided, by chat id
    def decisions(self) -> dict[int, str]:
        saved = self._read("decisions.json", {})
        return {int(k): v for k, v in saved.items() if v in DECISIONS}

    def save_decisions(self, decisions: dict[int, str]) -> None:
        self._write("decisions.json", {str(k): v for k, v in decisions.items()})

    # What was left
    def history(self) -> list[dict[str, str]]:
        try:
            lines = (self.folder / "left.jsonl").read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []
        found = []
        for line in lines:
            try:
                found.append(json.loads(line))
            except ValueError:
                continue  # a line cut short when the computer stopped
        return found

    def add_history(self, chat: Chat) -> None:
        """Add one line. Rewriting the whole file for every chat gets slow at hundreds."""
        entry = {"title": chat.title, "kind": chat.kind, "link": chat.link,
                 "left": datetime.now().strftime("%Y-%m-%d %H:%M")}
        path = self.folder / "left.jsonl"
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        private(path)


def to_csv(rows: list[dict[str, Any]]) -> str:
    out = io.StringIO()
    fields = ["decision", "reason", "title", "kind", "members", "last_active", "link"]
    writer = csv.DictWriter(out, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows({k: safe_cell(v) for k, v in row.items()} for row in rows)
    return "\ufeff" + out.getvalue()
