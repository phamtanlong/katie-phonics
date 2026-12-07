"""Tạo file phát âm (giọng Mỹ Jenny, neural) cho từ và câu "Đọc thử" của bản web.

Dùng Microsoft Edge TTS (pip install edge-tts, cần mạng). File lưu ở audio/<slug>.mp3,
chỉ tạo file còn thiếu nên chạy lại rất nhanh. build.py web chép audio/ vào docs/audio/.
"""
from __future__ import annotations

import asyncio
import re
from pathlib import Path

AUDIO = Path(__file__).resolve().parent / "audio"
VOICE = "en-US-JennyNeural"
RATE = "-10%"  # chậm hơn một chút cho trẻ nghe rõ


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def spoken(text: str) -> str:
    """Bỏ ký hiệu đánh dấu [..] {..} của dữ liệu, giữ chữ để đọc."""
    return re.sub(r"[\[\]{}]", "", text).strip()


def items(lessons) -> dict[str, str]:
    """slug → câu chữ cần đọc (mọi từ và câu đọc thử)."""
    out: dict[str, str] = {}
    for l in lessons:
        for t in [*(spoken(w.word) for w in l.words + l.more), *([spoken(l.sentence)] if l.sentence else [])]:
            out[slug(t)] = t
    return out


def has_audio(text: str) -> bool:
    return (AUDIO / f"{slug(spoken(text))}.mp3").exists()


async def _generate(todo: list[tuple[str, Path]]) -> None:
    import edge_tts  # pip install edge-tts

    sem = asyncio.Semaphore(6)

    async def one(text: str, path: Path) -> None:
        async with sem:
            tmp = path.with_suffix(".part")
            await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(tmp))
            tmp.rename(path)

    await asyncio.gather(*(one(*t) for t in todo))


def generate(lessons) -> int:
    """Tạo các file còn thiếu; trả về số file mới."""
    AUDIO.mkdir(exist_ok=True)
    todo = [(text, AUDIO / f"{s}.mp3") for s, text in items(lessons).items()
            if not (AUDIO / f"{s}.mp3").exists()]
    if todo:
        asyncio.run(_generate(todo))
    return len(todo)
