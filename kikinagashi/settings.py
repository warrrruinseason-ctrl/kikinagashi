"""Default settings and settings.json load/save."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from . import SETTINGS_PATH

NANAMI = "ja-JP-NanamiNeural"
ARIA = "en-US-AriaNeural"

PART_IDS = ("word", "reading", "meaning", "sentence", "closing")

DEFAULTS: dict = {
    # card selection
    "decks": [],
    "filter": "all",  # all | recent | due
    "days": 7,
    "max_cards": 30,
    "order": "newest",  # newest | shuffle
    # audio
    "speed": 0,  # percent, -20..+10
    "card_gap": 2.5,  # seconds of silence between cards
    "playlist_repeats": 1,  # how many times the whole list repeats inside the MP3
    "word_from_kana": False,  # read the word/closing word from the kana reading
    "loop": True,  # browser player loop toggle
    # parts, played in this order for each card
    "parts": [
        {"id": "word", "label": "Word", "enabled": True, "repeats": 2, "voice": NANAMI,
         "pause_between": 1.5, "pause_after": 0.0},
        {"id": "reading", "label": "Reading (kana)", "enabled": False, "repeats": 1, "voice": NANAMI,
         "pause_between": 1.0, "pause_after": 0.5},
        {"id": "meaning", "label": "English meaning", "enabled": True, "repeats": 1, "voice": ARIA,
         "pause_between": 1.0, "pause_after": 1.0},
        {"id": "sentence", "label": "Sentence", "enabled": True, "repeats": 1, "voice": NANAMI,
         "pause_between": 1.5, "pause_after": 1.5},
        {"id": "closing", "label": "Closing word", "enabled": True, "repeats": 1, "voice": NANAMI,
         "pause_between": 1.0, "pause_after": 0.0},
    ],
}


def _clamp(v, lo, hi, default):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


def normalize(data: dict | None) -> dict:
    """Merge user data onto the defaults and clamp values to sane ranges."""
    s = copy.deepcopy(DEFAULTS)
    data = data or {}
    for k in DEFAULTS:
        if k != "parts" and k in data:
            s[k] = data[k]
    user_parts = {p.get("id"): p for p in data.get("parts", []) if isinstance(p, dict)}
    for part in s["parts"]:
        part.update({k: v for k, v in user_parts.get(part["id"], {}).items() if k in part and k != "id"})
        part["enabled"] = bool(part["enabled"])
        part["repeats"] = int(_clamp(part["repeats"], 1, 10, 1))
        part["pause_between"] = _clamp(part["pause_between"], 0, 10, 1.0)
        part["pause_after"] = _clamp(part["pause_after"], 0, 10, 0.0)
        if not isinstance(part["voice"], str) or not part["voice"]:
            part["voice"] = NANAMI
    s["decks"] = [d for d in s["decks"] if isinstance(d, str)]
    s["filter"] = s["filter"] if s["filter"] in ("all", "recent", "due") else "all"
    s["order"] = s["order"] if s["order"] in ("newest", "shuffle") else "newest"
    s["days"] = int(_clamp(s["days"], 1, 3650, 7))
    s["max_cards"] = int(_clamp(s["max_cards"], 1, 1000, 30))
    s["speed"] = int(_clamp(s["speed"], -20, 10, 0))
    s["card_gap"] = _clamp(s["card_gap"], 0, 15, 2.5)
    s["playlist_repeats"] = int(_clamp(s["playlist_repeats"], 1, 20, 1))
    s["word_from_kana"] = bool(s["word_from_kana"])
    s["loop"] = bool(s["loop"])
    return s


def load(path: Path = SETTINGS_PATH) -> dict:
    try:
        return normalize(json.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return normalize({})


def save(data: dict, path: Path = SETTINGS_PATH) -> dict:
    s = normalize(data)
    Path(path).write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    return s
