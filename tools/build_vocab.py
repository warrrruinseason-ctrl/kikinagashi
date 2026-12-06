"""Build the phone app's built-in word pack from tools/vocab.tsv.

Writes mobile/vocab/words.json (the word list) and mobile/vocab/pack-<hash>.bin (all the voice clips,
one after another). The phone joins clips and silence into one MP3, so every clip must be made of
MP3 frames that stand alone: same format, fixed frame size, no bit reservoir, no tags.

Run:  python tools/build_vocab.py      (needs edge-tts, ffmpeg and internet)
"""

from __future__ import annotations

import array
import base64
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from kikinagashi import tts  # noqa: E402
from kikinagashi.build import SAMPLE_RATE, ffmpeg_path  # noqa: E402
from kikinagashi.settings import ARIA, NANAMI  # noqa: E402

SRC = Path(__file__).with_name("vocab.tsv")
OUT = ROOT / "mobile" / "vocab"
CACHE = ROOT / "cache" / "vocab"
BITRATE = 48000
FRAME_BYTES = 72 * BITRATE // SAMPLE_RATE  # MPEG-2 Layer III: 576 samples a frame
QUIET = 250  # samples below this count as silence when trimming
KEEP = int(0.04 * SAMPLE_RATE)  # silence left at each end of a clip


def read_words() -> list[dict]:
    words, seen = [], set()
    for n, line in enumerate(SRC.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cols = [c.strip() for c in line.split("\t")]
        if len(cols) not in (4, 5) or cols[0] not in ("1", "2", "3") or not all(cols[:4]):
            raise SystemExit(f"vocab.tsv line {n}: expected level, word, reading, meaning")
        level, word, reading, meaning = cols[:4]
        if word in seen:
            raise SystemExit(f"vocab.tsv line {n}: {word} is listed twice")
        seen.add(word)
        words.append({
            "id": hashlib.sha1(f"{word}|{reading}".encode("utf-8")).hexdigest()[:10],
            "lv": int(level), "w": word, "r": reading, "m": meaning,
            "say": cols[4] if len(cols) == 5 and cols[4] else word,
            "say_en": meaning.replace("(", "").replace(")", ""),
        })
    return words


def _ffmpeg(args: list[str], data: bytes | None = None) -> bytes:
    p = subprocess.run([ffmpeg_path(), "-loglevel", "error", *args], input=data, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode("utf-8", "replace")[-500:])
    return p.stdout


def encode(pcm: bytes) -> bytes:
    """Raw 24 kHz mono PCM -> bare MP3 frames."""
    mp3 = _ffmpeg(["-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-i", "-",
                   "-c:a", "libmp3lame", "-b:a", "48k", "-reservoir", "0", "-write_xing", "0",
                   "-id3v2_version", "0", "-write_id3v1", "0", "-f", "mp3", "-"], pcm)
    check_frames(mp3)
    return mp3


def check_frames(mp3: bytes) -> None:
    if not mp3 or len(mp3) % FRAME_BYTES:
        raise RuntimeError(f"clip is {len(mp3)} bytes, not whole {FRAME_BYTES}-byte frames")
    head = mp3[:2]
    for i in range(0, len(mp3), FRAME_BYTES):
        f = mp3[i:i + FRAME_BYTES]
        if f[:2] != head or f[0] != 0xFF or f[2] & 0x02:  # same format, no padding bit
            raise RuntimeError(f"unexpected MP3 frame at byte {i}")
        if f[4]:  # main_data_begin (8 bits in MPEG-2) must be 0: the frame uses no earlier data
            raise RuntimeError(f"frame at byte {i} uses the bit reservoir")


def trimmed_clip(src: Path) -> bytes:
    """Decode a voice clip, cut the silence off both ends and encode it again."""
    pcm = array.array("h")
    pcm.frombytes(_ffmpeg(["-i", str(src), "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "-"]))
    loud = [i for i, v in enumerate(pcm) if abs(v) > QUIET]
    if not loud:
        raise RuntimeError(f"{src.name} is silent")
    return encode(pcm[max(0, loud[0] - KEEP):loud[-1] + KEEP].tobytes())


def main() -> None:
    words = read_words()
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if proxy:  # edge-tts only uses a proxy it is handed
        real = tts.edge_tts.Communicate
        tts.edge_tts.Communicate = lambda *a, **k: real(*a, proxy=proxy, **k)

    says = [(w["say"], NANAMI, 0) for w in words] + [(w["say_en"], ARIA, 0) for w in words]
    clips = tts.synthesize_all(
        says, lambda d, t: print(f"\rvoices {d}/{t}", end="", flush=True), cache_dir=CACHE, concurrency=6)
    print()

    pack = bytearray()
    entries = []
    for w in words:
        spans = []
        for text, voice in ((w["say"], NANAMI), (w["say_en"], ARIA)):
            mp3 = trimmed_clip(clips[(text, voice, "+0%")])
            spans += [len(pack), len(mp3)]
            pack += mp3
        entries.append({"id": w["id"], "lv": w["lv"], "w": w["w"], "r": w["r"], "m": w["m"], "a": spans})

    silence = encode(bytes(SAMPLE_RATE * 2))  # one second of silence
    frame = silence[FRAME_BYTES * 5:FRAME_BYTES * 6]

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("pack-*.bin"):
        old.unlink()
    name = f"pack-{hashlib.sha1(pack).hexdigest()[:10]}.bin"
    (OUT / name).write_bytes(pack)
    index = {"pack": name, "bytes_per_sec": BITRATE // 8, "silence": base64.b64encode(frame).decode("ascii"),
             "levels": {"1": "Easy", "2": "Medium", "3": "Hard"}, "words": entries}
    lines = ",\n".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in entries)
    head = json.dumps({k: v for k, v in index.items() if k != "words"}, ensure_ascii=False)
    (OUT / "words.json").write_text(f'{head[:-1]}, "words": [\n{lines}\n]}}\n', encoding="utf-8")
    print(f"{len(entries)} words, {len(pack) / 1e6:.1f} MB -> {OUT / name}")


if __name__ == "__main__":
    main()
