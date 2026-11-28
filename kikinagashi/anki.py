"""Minimal read-only AnkiConnect client."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

DEFAULT_URL = "http://127.0.0.1:8765"


class AnkiError(RuntimeError):
    pass


class AnkiClient:
    def __init__(self, url: str = DEFAULT_URL, timeout: float = 30):
        self.url = url
        self.timeout = timeout

    def invoke(self, action: str, **params):
        body = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
        req = urllib.request.Request(self.url, body, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            raise AnkiError(
                "Could not reach Anki. Make sure Anki is open and the AnkiConnect add-on is installed."
            ) from e
        if data.get("error"):
            raise AnkiError(f"AnkiConnect error on {action}: {data['error']}")
        return data.get("result")

    def deck_names(self) -> list[str]:
        return sorted(self.invoke("deckNames"))

    def find_cards(self, query: str) -> list[int]:
        return self.invoke("findCards", query=query)

    def cards_info(self, card_ids: list[int]) -> list[dict]:
        out: list[dict] = []
        for i in range(0, len(card_ids), 500):
            out.extend(self.invoke("cardsInfo", cards=card_ids[i : i + 500]))
        return out


def _quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def build_query(decks: list[str], filter_mode: str = "all", days: int = 7) -> str:
    """Anki search string. `deck:"X"` already includes subdecks."""
    if decks:
        parts = [f"deck:{_quote(d)}" for d in decks]
        q = "(" + " OR ".join(parts) + ")"
    else:
        q = "deck:*"
    if filter_mode == "recent":
        q += f" added:{max(1, int(days))}"
    elif filter_mode == "due":
        q += " is:due"
    return q
