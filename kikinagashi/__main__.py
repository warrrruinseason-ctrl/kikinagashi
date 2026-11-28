"""Command line: build a playlist without the web page.

    python -m kikinagashi --deck "CrunchyRolls::Yomi no Sagai" --max 5
    python -m kikinagashi --web      (start the web page, same as run.bat)
"""

import argparse
import sys

from . import settings as settings_mod
from .anki import AnkiClient, AnkiError
from .build import build_playlist
from .cards import load_cards


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="kikinagashi")
    ap.add_argument("--web", action="store_true", help="start the web page")
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--deck", action="append", help="deck name (repeatable); default: saved settings")
    ap.add_argument("--max", type=int, help="max cards")
    ap.add_argument("--filter", choices=["all", "recent", "due"])
    args = ap.parse_args(argv)

    if args.web:
        from .web import run

        run(port=args.port)
        return 0

    s = settings_mod.load()
    if args.deck:
        s["decks"] = args.deck
    if args.max:
        s["max_cards"] = args.max
    if args.filter:
        s["filter"] = args.filter
    s = settings_mod.normalize(s)
    try:
        cards = load_cards(AnkiClient(), s["decks"], s["filter"], s["days"], s["max_cards"], s["order"])
    except AnkiError as e:
        print(e, file=sys.stderr)
        return 1
    print(f"{len(cards)} cards")
    last = {}

    def progress(stage, done, total):
        if last.get(stage) != done:
            last[stage] = done
            print(f"  {stage}: {done}/{total}", flush=True)

    m = build_playlist(cards, s, decks=s["decks"], progress=progress)
    print(f"Wrote exports/{m['mp3']} ({m['duration']:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
