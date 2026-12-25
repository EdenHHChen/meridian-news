from __future__ import annotations

import asyncio
import logging
import re

import httpx

logger = logging.getLogger(__name__)

_TRANSLATE_SEMAPHORE = asyncio.Semaphore(3)
_URL_RE = re.compile(r"https?://\S+", re.I)
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_KANA_RE = re.compile(r"[\u3040-\u30ff]")
_LETTER_RE = re.compile(r"[A-Za-z\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]")


def needs_translation(text: str) -> bool:
    """Return True if text should be translated to Traditional Chinese.

    Japanese text (containing kanji + kana) MUST return True even though kanji
    overlaps with CJK ranges (e.g., NPB Japanese baseball feeds).
    """
    cleaned = _URL_RE.sub("", text or "").strip()
    if len(cleaned) < 4:
        return False
    letters = _LETTER_RE.findall(cleaned)
    if not letters:
        return False
    total = len(letters)
    kana_ratio = len(_KANA_RE.findall(cleaned)) / total
    if kana_ratio > 0.05:
        return True
    cjk_ratio = len(_CJK_RE.findall(cleaned)) / total
    if cjk_ratio >= 0.25:
        return False
    return True


def _split_chunks(text: str, max_len: int = 3500) -> list[str]:
    if len(text) <= max_len:
        return [text]
    chunks: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= max_len:
            chunks.append(remaining)
            break
        split_at = remaining.rfind("\n", 0, max_len)
        if split_at < max_len // 2:
            split_at = remaining.rfind(" ", 0, max_len)
        if split_at < max_len // 2:
            split_at = max_len
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    return [c for c in chunks if c]


async def translate_to_zh_tw(text: str, timeout: float = 12.0) -> str | None:
    """Translate text to Traditional Chinese using Google Translate's free public endpoint."""
    src = (text or "").strip()
    if not src:
        return ""
    if not needs_translation(src):
        return src

    chunks = _split_chunks(src, max_len=3500)
    translated_parts: list[str] = []

    async with _TRANSLATE_SEMAPHORE:
        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                for chunk in chunks:
                    resp = await client.get(
                        "https://translate.googleapis.com/translate_a/single",
                        params={
                            "client": "gtx",
                            "sl": "auto",
                            "tl": "zh-TW",
                            "dt": "t",
                            "q": chunk,
                        },
                        headers={"User-Agent": "Mozilla/5.0"},
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    if not isinstance(data, list) or not data or not isinstance(data[0], list):
                        return None
                    piece = "".join(str(seg[0]) for seg in data[0] if isinstance(seg, list) and seg and seg[0])
                    translated_parts.append(piece.strip())
            result = "\n".join(p for p in translated_parts if p).strip()
            return result or None
        except Exception as exc:
            logger.warning("Free zh-TW translation failed: %s", exc)
            return None
