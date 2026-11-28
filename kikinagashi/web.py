"""Small local web page (Flask) on top of the core modules."""

from __future__ import annotations

import json
import threading
import traceback
import webbrowser
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory

from . import EXPORTS_DIR
from . import settings as settings_mod
from .anki import AnkiClient, AnkiError
from .build import build_playlist
from .cards import load_cards
from .tts import VOICES

STATIC = Path(__file__).resolve().parent / "static"
app = Flask(__name__, static_folder=None)

_job_lock = threading.Lock()
_job: dict = {"state": "idle"}


def _set_job(**kw):
    with _job_lock:
        _job.update(kw)


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.get("/api/decks")
def decks():
    try:
        return jsonify(decks=AnkiClient(timeout=5).deck_names())
    except AnkiError as e:
        return jsonify(error=str(e)), 503


@app.get("/api/settings")
def get_settings():
    return jsonify(settings=settings_mod.load(), voices=VOICES)


@app.post("/api/settings")
def post_settings():
    return jsonify(settings=settings_mod.save(request.get_json(force=True) or {}))


@app.post("/api/preview")
def preview():
    s = settings_mod.normalize(request.get_json(force=True) or {})
    try:
        cards = load_cards(AnkiClient(), s["decks"], s["filter"], s["days"], s["max_cards"], s["order"])
    except AnkiError as e:
        return jsonify(error=str(e)), 503
    return jsonify(cards=[c.to_dict() for c in cards])


def _worker(s: dict):
    try:
        _set_job(state="running", stage="Reading Anki", done=0, total=1, error=None, result=None)
        cards = load_cards(AnkiClient(), s["decks"], s["filter"], s["days"], s["max_cards"], s["order"])
        if not cards:
            raise ValueError("No matching cards. Try another deck or filter.")
        _set_job(stage=f"Found {len(cards)} cards")
        manifest = build_playlist(
            cards, s, decks=s["decks"],
            progress=lambda stage, d, t: _set_job(stage=stage, done=d, total=t),
        )
        _set_job(state="done", result=manifest)
    except Exception as e:  # report any failure to the page
        traceback.print_exc()
        _set_job(state="error", error=str(e))


@app.post("/api/build")
def build():
    s = settings_mod.save(request.get_json(force=True) or {})
    with _job_lock:
        if _job.get("state") == "running":
            return jsonify(error="A playlist is already being built."), 409
        _job.clear()
        _job.update(state="running", stage="Starting", done=0, total=1)
    threading.Thread(target=_worker, args=(s,), daemon=True).start()
    return jsonify(ok=True)


@app.get("/api/status")
def status():
    with _job_lock:
        return jsonify(dict(_job))


@app.get("/api/playlists")
def playlists():
    items = []
    for j in sorted(EXPORTS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            m = json.loads(j.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (EXPORTS_DIR / m.get("mp3", "")).exists():
            items.append({"name": m["name"], "duration": m.get("duration"), "cards": len(m.get("cards", []))})
    return jsonify(playlists=items)


@app.get("/api/playlists/<name>")
def playlist(name):
    p = EXPORTS_DIR / f"{name}.json"
    if p.parent != EXPORTS_DIR or not p.exists():
        abort(404)
    return jsonify(json.loads(p.read_text(encoding="utf-8")))


@app.get("/exports/<path:filename>")
def exports(filename):
    return send_from_directory(EXPORTS_DIR, filename, conditional=True)


def run(host: str = "127.0.0.1", port: int = 8790, open_browser: bool = True):
    EXPORTS_DIR.mkdir(exist_ok=True)
    url = f"http://{host}:{port}/"
    print(f"聞き流し is running at {url}  (close this window to stop)")
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    app.run(host=host, port=port, debug=False, threaded=True)
