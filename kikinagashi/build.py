"""Plan the audio for a list of cards and render it into one MP3 (+ .txt, .srt, .json)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import wave
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import CACHE_DIR, EXPORTS_DIR
from .cards import Card
from .tts import rate_str, synthesize_all

SAMPLE_RATE = 24000  # edge-tts native rate, mono 16-bit
BYTES_PER_SEC = SAMPLE_RATE * 2

Progress = Callable[[str, int, int], None]


# ---------- planning (pure, no audio) ----------

@dataclass
class Say:
    text: str
    voice: str


@dataclass
class Pause:
    seconds: float


@dataclass
class CardPlan:
    card: Card
    segments: list = field(default_factory=list)


def part_text(card: Card, part_id: str, settings: dict) -> str:
    word = card.reading if settings.get("word_from_kana") and card.reading else card.word
    return {
        "word": word,
        "closing": word,
        "reading": card.reading,
        "meaning": card.meaning_spoken,
        "sentence": card.sentence,
    }.get(part_id, "")


def _add_pause(segs: list, seconds: float) -> None:
    if seconds <= 0:
        return
    if segs and isinstance(segs[-1], Pause):
        segs[-1].seconds += seconds
    else:
        segs.append(Pause(seconds))


def plan_card(card: Card, settings: dict) -> list:
    segs: list = []
    for part in settings["parts"]:
        if not part["enabled"]:
            continue
        text = part_text(card, part["id"], settings).strip()
        if not text:
            continue  # empty field: skip this part for this card
        for r in range(part["repeats"]):
            if r:
                _add_pause(segs, part["pause_between"])
            segs.append(Say(text, part["voice"]))
        _add_pause(segs, part["pause_after"])
    # trailing pauses inside the card are replaced by the card gap
    while segs and isinstance(segs[-1], Pause):
        segs.pop()
    if segs:
        segs.append(Pause(settings["card_gap"]))
    return segs


def plan_playlist(cards: list[Card], settings: dict) -> list[CardPlan]:
    plans = []
    for _ in range(settings["playlist_repeats"]):
        for c in cards:
            segs = plan_card(c, settings)
            if segs:
                plans.append(CardPlan(c, segs))
    return plans


# ---------- naming ----------

_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def show_name(decks: list[str], cards: list[Card] | None = None) -> str:
    names = decks or sorted({c.deck for c in (cards or []) if c.deck})
    shows = set()
    for d in names:
        parts = [p.strip() for p in d.split("::") if p.strip()]
        if parts:
            shows.add(parts[1] if len(parts) > 1 else parts[0])
    name = shows.pop() if len(shows) == 1 else ("mixed" if shows else "playlist")
    return _BAD.sub("_", name).strip(" .") or "playlist"


def output_stem(decks: list[str], cards: list[Card], out_dir: Path, now: datetime | None = None) -> Path:
    stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H%M")
    base = out_dir / f"{show_name(decks, cards)}_{stamp}"
    stem, n = base, 2
    while stem.with_suffix(".mp3").exists():
        stem = Path(f"{base}-{n}")
        n += 1
    return stem


# ---------- audio ----------

def ffmpeg_path() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as e:
        raise RuntimeError("ffmpeg not found. Install it (winget install ffmpeg) or pip install imageio-ffmpeg.") from e


def _run(args: list[str]) -> None:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    p = subprocess.run(args, capture_output=True, text=True, creationflags=flags)
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {p.stderr.strip()[-500:]}")


def mp3_to_pcm(mp3: Path, ffmpeg: str) -> bytes:
    """Decode a cached clip to raw 24 kHz mono s16 PCM (cached as .wav next to it)."""
    wav = mp3.with_suffix(".wav")
    if not wav.exists():
        tmp = wav.with_suffix(".tmp.wav")
        _run([ffmpeg, "-y", "-loglevel", "error", "-i", str(mp3), "-map_metadata", "-1",
              "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(tmp)])
        tmp.replace(wav)
    with wave.open(str(wav), "rb") as w:
        return w.readframes(w.getnframes())


def fmt_srt(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_playlist(
    cards: list[Card],
    settings: dict,
    decks: list[str] | None = None,
    out_dir: Path = EXPORTS_DIR,
    cache_dir: Path = CACHE_DIR,
    progress: Progress | None = None,
) -> dict:
    """Render the playlist. Returns a manifest dict (also written as .json)."""
    progress = progress or (lambda *a: None)
    plans = plan_playlist(cards, settings)
    if not plans:
        raise ValueError("No cards with usable text were found for these settings.")
    rate = rate_str(settings["speed"])
    ffmpeg = ffmpeg_path()

    says = [(s.text, s.voice, rate) for p in plans for s in p.segments if isinstance(s, Say)]
    clips = synthesize_all(says, lambda d, t: progress("Making voices", d, t), cache_dir=cache_dir)

    out_dir.mkdir(parents=True, exist_ok=True)
    stem = output_stem(decks or [], cards, out_dir)
    mp3_out = stem.with_suffix(".mp3")

    timeline = []
    pcm_cache: dict = {}
    t = 0.0
    with tempfile.TemporaryDirectory() as td:
        tmp_wav = Path(td) / "playlist.wav"
        with wave.open(str(tmp_wav), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(SAMPLE_RATE)
            for i, plan in enumerate(plans):
                progress("Joining audio", i, len(plans))
                start, end = t, t
                for seg in plan.segments:
                    if isinstance(seg, Pause):
                        n = int(seg.seconds * SAMPLE_RATE)
                        out.writeframes(b"\x00\x00" * n)
                        t += n / SAMPLE_RATE
                    else:
                        key = (seg.text, seg.voice, rate)
                        if key not in pcm_cache:
                            pcm_cache[key] = mp3_to_pcm(clips[key], ffmpeg)
                        data = pcm_cache[key]
                        out.writeframes(data)
                        t += len(data) / BYTES_PER_SEC
                        end = t
                timeline.append({"start": round(start, 3), "end": round(end, 3), **plan.card.to_dict()})
        progress("Encoding MP3", 0, 1)
        _run([ffmpeg, "-y", "-loglevel", "error", "-i", str(tmp_wav), "-c:a", "libmp3lame", "-b:a", "64k",
              "-metadata", f"title={stem.name}", "-metadata", "artist=聞き流し", str(mp3_out)])
    progress("Encoding MP3", 1, 1)

    _write_txt(stem.with_suffix(".txt"), cards)
    _write_srt(stem.with_suffix(".srt"), timeline)
    manifest = {
        "name": stem.name,
        "mp3": mp3_out.name,
        "duration": round(t, 3),
        "created": datetime.now().isoformat(timespec="seconds"),
        "decks": decks or [],
        "cards": [c.to_dict() for c in cards],
        "timeline": timeline,
    }
    stem.with_suffix(".json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return manifest


def _write_txt(path: Path, cards: list[Card]) -> None:
    lines = []
    for i, c in enumerate(cards, 1):
        head = f"{i}. {c.word}" + (f"（{c.reading}）" if c.reading and c.reading != c.word else "")
        lines.append(head)
        if c.meaning:
            lines.append(f"   {c.meaning}")
        if c.sentence:
            lines.append(f"   {c.sentence}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def _write_srt(path: Path, timeline: list[dict]) -> None:
    blocks = []
    for i, e in enumerate(timeline, 1):
        head = e["word"] + (f"（{e['reading']}）" if e["reading"] and e["reading"] != e["word"] else "")
        text = "\n".join(x for x in (head, e["meaning"], e["sentence"]) if x)
        blocks.append(f"{i}\n{fmt_srt(e['start'])} --> {fmt_srt(e['end'])}\n{text}\n")
    path.write_text("\n".join(blocks), encoding="utf-8")
