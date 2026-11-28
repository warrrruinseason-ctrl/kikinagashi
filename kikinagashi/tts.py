"""edge-tts wrapper with an on-disk cache (cache/<hash>.mp3)."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from typing import Callable, Iterable

import edge_tts

from . import CACHE_DIR

VOICES = {
    "ja-JP-NanamiNeural": "Japanese - Nanami (female)",
    "ja-JP-KeitaNeural": "Japanese - Keita (male)",
    "en-US-AriaNeural": "English - Aria (female)",
}


def rate_str(rate: int | str) -> str:
    if isinstance(rate, str):
        return rate
    return f"{int(rate):+d}%"


def clip_key(text: str, voice: str, rate: int | str) -> str:
    return hashlib.sha256(f"{voice}|{rate_str(rate)}|{text}".encode("utf-8")).hexdigest()[:24]


def clip_path(text: str, voice: str, rate: int | str, cache_dir: Path = CACHE_DIR) -> Path:
    return cache_dir / f"{clip_key(text, voice, rate)}.mp3"


async def _synth(text: str, voice: str, rate: str, path: Path, attempts: int = 3) -> None:
    tmp = path.with_suffix(".part")
    for i in range(attempts):
        try:
            await edge_tts.Communicate(text, voice, rate=rate).save(str(tmp))
            if tmp.exists() and tmp.stat().st_size > 0:
                tmp.replace(path)
                return
        except Exception:
            if i == attempts - 1:
                raise
        await asyncio.sleep(1.5 * (i + 1))
    raise RuntimeError(f"edge-tts returned no audio for {text!r} ({voice})")


def synthesize_all(
    items: Iterable[tuple[str, str, int | str]],
    progress: Callable[[int, int], None] | None = None,
    cache_dir: Path = CACHE_DIR,
    concurrency: int = 4,
) -> dict[tuple[str, str, str], Path]:
    """Make sure every (text, voice, rate) has a cached mp3. Returns key -> path."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    unique = {(t, v, rate_str(r)) for t, v, r in items if t}
    result = {k: clip_path(*k, cache_dir=cache_dir) for k in unique}
    todo = [k for k, p in result.items() if not p.exists()]
    total = len(unique)
    done = total - len(todo)
    if progress:
        progress(done, total)

    async def run():
        nonlocal done
        sem = asyncio.Semaphore(concurrency)

        async def one(k):
            nonlocal done
            async with sem:
                await _synth(k[0], k[1], k[2], result[k])
            done += 1
            if progress:
                progress(done, total)

        await asyncio.gather(*(one(k) for k in todo))

    if todo:
        asyncio.run(run())
    return result
