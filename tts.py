"""Tạo file phát âm (giọng Mỹ, neural) cho từ và câu "Đọc thử" của bản web.

Dùng Microsoft Edge TTS (pip install edge-tts, cần mạng). File lưu ở audio/<giọng>/<slug>.mp3,
chỉ tạo file còn thiếu nên chạy lại rất nhanh. build.py web chép audio/ vào docs/audio/.
"""
from __future__ import annotations

import asyncio
import re
from pathlib import Path

AUDIO = Path(__file__).resolve().parent / "audio"
VOICES = {  # tên ngắn → giọng en-US
    "ava": "en-US-AvaNeural",
    "jenny": "en-US-JennyNeural",
    "andrew": "en-US-AndrewNeural",
    "ana": "en-US-AnaNeural",
}
VOICE_LABELS = {"ava": "Ava", "jenny": "Jenny", "andrew": "Andrew", "ana": "Ana (bé)"}
DEFAULT_VOICE = "ava"
RATE = "-10%"  # chậm hơn một chút cho trẻ nghe rõ
# Bản demo: chỉ phát âm các bài này (None = mọi bài)
LESSONS: range | None = range(27, 33)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def spoken(text: str) -> str:
    """Bỏ ký hiệu đánh dấu [..] {..} của dữ liệu, giữ chữ để đọc."""
    return re.sub(r"[\[\]{}]", "", text).strip()


def items(lessons) -> dict[str, str]:
    """slug → câu chữ cần đọc, cho các bài trong phạm vi LESSONS."""
    out: dict[str, str] = {}
    for l in lessons:
        if LESSONS is not None and l.num not in LESSONS:
            continue
        for w in l.words:
            t = spoken(w.word)
            out[slug(t)] = t
        if l.sentence:
            t = spoken(l.sentence)
            out[slug(t)] = t
    return out


def has_audio(text: str) -> bool:
    return (AUDIO / DEFAULT_VOICE / f"{slug(spoken(text))}.mp3").exists()


async def _generate(todo: list[tuple[str, str, Path]]) -> None:
    import edge_tts  # pip install edge-tts

    sem = asyncio.Semaphore(6)

    async def one(text: str, voice: str, path: Path) -> None:
        async with sem:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            await edge_tts.Communicate(text, voice, rate=RATE).save(str(tmp))
            tmp.rename(path)

    await asyncio.gather(*(one(*t) for t in todo))


def generate(lessons) -> int:
    """Tạo các file còn thiếu; trả về số file mới."""
    todo = [(text, voice, AUDIO / short / f"{s}.mp3")
            for s, text in items(lessons).items()
            for short, voice in VOICES.items()
            if not (AUDIO / short / f"{s}.mp3").exists()]
    if todo:
        asyncio.run(_generate(todo))
    return len(todo)
