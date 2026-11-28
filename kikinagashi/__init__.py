"""聞き流し (kikinagashi): turn Anki vocab cards into a hands-free listening playlist."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"
EXPORTS_DIR = ROOT / "exports"
SETTINGS_PATH = ROOT / "settings.json"
