"""Turn Anki "Japanese Mining" (Yomitan) notes into plain Card objects."""

from __future__ import annotations

import html
import random
import re
from dataclasses import asdict, dataclass
from html.parser import HTMLParser

REQUIRED_FIELDS = ("Front", "Reading", "Glossary", "Sentence")
MAX_MEANINGS = 3


@dataclass
class Card:
    note_id: int
    deck: str
    word: str  # 勤勉, 捕る
    reading: str  # きんべん
    meaning: str  # "diligent, hard-working, industrious" (shown)
    meaning_spoken: str  # same without (parenthetical notes) - read aloud
    sentence: str  # plain sentence
    target: str  # the bolded part of the sentence, if any

    def to_dict(self) -> dict:
        return asdict(self)


_TAG = re.compile(r"<[^>]+>")
_RT = re.compile(r"<(rt|rp)\b[^>]*>.*?</\1\s*>", re.S | re.I)
_BOLD = re.compile(r"<b\b[^>]*>(.*?)</b\s*>", re.S | re.I)
_PAREN = re.compile(r"\s*[(（][^()（）]*[)）]")
_SPACE = re.compile(r"\s+")


def clean_text(fragment: str) -> str:
    """Strip ruby readings and tags, unescape entities, tidy whitespace."""
    if not fragment:
        return ""
    s = _RT.sub("", fragment)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = _TAG.sub("", s)
    s = html.unescape(s).replace("\xa0", " ")
    return _SPACE.sub(" ", s).strip()


def strip_parentheticals(text: str) -> str:
    prev = None
    while prev != text:  # handles nested parentheses
        prev, text = text, _PAREN.sub("", text)
    return _SPACE.sub(" ", text).strip(" ,")


class _GlossaryParser(HTMLParser):
    """Collects the <li> items of the first ul[data-sc-content="glossary"]."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items: list[str] = []
        self._ul_depth = 0  # depth of <ul> nesting inside the glossary list
        self._li_depth = 0
        self._buf: list[str] = []
        self._done = False

    def handle_starttag(self, tag, attrs):
        if self._done:
            return
        if tag == "ul":
            if self._ul_depth == 0:
                if dict(attrs).get("data-sc-content") == "glossary":
                    self._ul_depth = 1
            else:
                self._ul_depth += 1
        elif tag == "li" and self._ul_depth == 1:
            self._li_depth += 1
            if self._li_depth == 1:
                self._buf = []
        elif tag == "li" and self._ul_depth > 1:
            self._li_depth += 1

    def handle_endtag(self, tag):
        if self._done or self._ul_depth == 0:
            return
        if tag == "li":
            if self._li_depth == 1 and self._ul_depth == 1:
                text = _SPACE.sub(" ", "".join(self._buf)).strip()
                if text:
                    self.items.append(text)
            self._li_depth = max(0, self._li_depth - 1)
        elif tag == "ul":
            self._ul_depth -= 1
            if self._ul_depth == 0:
                self._done = True

    def handle_data(self, data):
        if self._ul_depth >= 1 and self._li_depth >= 1 and not self._done:
            self._buf.append(data)


def parse_meanings(glossary_html: str, limit: int = MAX_MEANINGS) -> list[str]:
    if not glossary_html:
        return []
    p = _GlossaryParser()
    p.feed(glossary_html)
    p.close()
    if p.items:
        return p.items[:limit]
    # Not Yomitan structured content: fall back to the plain text if it's short.
    plain = clean_text(glossary_html)
    return [plain] if plain and len(plain) <= 200 else []


def parse_note(fields: dict, note_id: int = 0, deck: str = "") -> Card | None:
    """`fields` is AnkiConnect's {"Front": {"value": ...}, ...} or a plain {name: html} dict."""
    values = {k: (v.get("value", "") if isinstance(v, dict) else (v or "")) for k, v in fields.items()}
    if any(f not in values for f in REQUIRED_FIELDS):
        return None
    word = clean_text(values["Front"])
    reading = clean_text(values["Reading"])
    meanings = parse_meanings(values["Glossary"])
    meaning = ", ".join(meanings)
    spoken = ", ".join(m for m in (strip_parentheticals(x) for x in meanings) if m)
    sentence_html = values["Sentence"]
    sentence = clean_text(sentence_html)
    bold = _BOLD.search(sentence_html or "")
    target = clean_text(bold.group(1)) if bold else ""
    if not word and not reading:
        return None
    return Card(note_id, deck, word or reading, reading, meaning, spoken or meaning, sentence, target)


def load_cards(client, decks: list[str], filter_mode="all", days=7, max_cards=30, order="newest") -> list[Card]:
    from .anki import build_query

    ids = client.find_cards(build_query(decks, filter_mode, days))
    infos = client.cards_info(ids) if ids else []
    by_note: dict[int, Card] = {}
    for info in infos:
        nid = info.get("note")
        if nid in by_note:
            continue
        card = parse_note(info.get("fields", {}), nid, info.get("deckName", ""))
        if card:
            by_note[nid] = card
    cards = list(by_note.values())
    if order == "shuffle":
        random.shuffle(cards)
    else:  # note ids are creation timestamps in ms
        cards.sort(key=lambda c: c.note_id, reverse=True)
    if max_cards and max_cards > 0:
        cards = cards[: int(max_cards)]
    return cards
