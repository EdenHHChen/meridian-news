from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.adapters.base import NormalizedPost

LOW_SIGNAL_PHRASES: set[str] = {
    "!",
    "?",
    "!!",
    "??",
    "!?",
    "true",
    "yes",
    "no",
    "yeah",
    "yep",
    "nope",
    "wow",
    "cool",
    "nice",
    "interesting",
    "exactly",
    "lmao",
    "lmfao",
    "lol",
    "haha",
    "indeed",
    "100%",
    "this",
    "facts",
    "same",
    "agreed",
    "correct",
    "right",
    "great",
    "good",
    "based",
    "totally",
    "definitely",
    "absolutely",
    "sad",
    "crazy",
    "wild",
    "big",
    "huge",
    "soon",
}

_URL_RE = re.compile(r"https?://\S+", re.I)
_MENTION_RE = re.compile(r"@[A-Za-z0-9_]+")
_HASHTAG_RE = re.compile(r"#[A-Za-z0-9_\u4e00-\u9fff]+")
_ALNUM_CJK_RE = re.compile(r"[A-Za-z0-9\u4e00-\u9fff\u3040-\u30ff]")
_ASCII_TOKEN_RE = re.compile(r"^[A-Za-z0-9]+$")


@dataclass
class FilterDecision:
    noise_flag: str = "none"  # none | muted | reply | repost | ultra_short
    noise_reason: str = ""
    matched_highlights: list[str] = field(default_factory=list)


def _keyword_matches(keyword: str, haystack: str) -> bool:
    kw = (keyword or "").strip()
    if not kw or not haystack:
        return False
    # For pure ASCII tokens (e.g., "AI", "F1", "Fed", "NFL"), use word boundaries
    # so "AI" does not match "Taiwan" or "again".
    if _ASCII_TOKEN_RE.match(kw):
        pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(kw)}(?![A-Za-z0-9])", re.I)
        return bool(pattern.search(haystack))
    return kw.lower() in haystack.lower()


def _extract_core_text(text: str) -> str:
    cleaned = _URL_RE.sub("", text or "")
    cleaned = _MENTION_RE.sub("", cleaned)
    cleaned = _HASHTAG_RE.sub("", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _has_external_url(text: str, post_url: str) -> bool:
    for m in _URL_RE.finditer(text or ""):
        u = m.group(0).rstrip(").,;!?")
        if u and u != (post_url or "").strip():
            return True
    return False


def evaluate_post(
    post: NormalizedPost,
    channel: dict[str, Any],
    highlight_keywords: list[str] | None = None,
    mute_keywords: list[str] | None = None,
) -> FilterDecision:
    highlight_keywords = highlight_keywords or []
    mute_keywords = mute_keywords or []

    haystack = f"{post.title or ''}\n{post.content_text or ''}".strip()
    matched_highlights: list[str] = []
    seen_kw: set[str] = set()
    for kw in highlight_keywords:
        clean_kw = str(kw or "").strip()
        if not clean_kw or clean_kw.lower() in seen_kw:
            continue
        if _keyword_matches(clean_kw, haystack):
            matched_highlights.append(clean_kw)
            seen_kw.add(clean_kw.lower())

    # 1. Mute keywords always win
    for kw in mute_keywords:
        clean_kw = str(kw or "").strip()
        if clean_kw and _keyword_matches(clean_kw, haystack):
            return FilterDecision(
                noise_flag="muted",
                noise_reason=f"命中靜音關鍵字：{clean_kw}",
                matched_highlights=matched_highlights,
            )

    include_replies = bool(channel.get("include_replies", False))
    include_reposts = bool(channel.get("include_reposts", False))
    include_short = bool(channel.get("include_short_posts", False))

    raw_text = (post.content_text or "").strip()
    is_reply = bool(post.is_reply) or (
        raw_text.startswith("@") and not bool(post.is_repost) and not raw_text.upper().startswith("RT @")
    )
    is_repost = bool(post.is_repost) or bool(
        re.match(r"^(RT\s+@|ReTruth(?:ed)?\b|\[ReTruth\]|Retweeted\b)", raw_text, re.I)
    )

    # 2. Pure replies
    if is_reply and not include_replies:
        return FilterDecision(
            noise_flag="reply",
            noise_reason="純 @回覆貼文（可在頻道設定開啟顯示）",
            matched_highlights=matched_highlights,
        )

    # 3. Pure reposts
    if is_repost and not include_reposts:
        return FilterDecision(
            noise_flag="repost",
            noise_reason="純轉推／轉發貼文（可在頻道設定開啟顯示）",
            matched_highlights=matched_highlights,
        )

    # 4. Ultra-short low-signal posts (skip for fallback news coverage with titles)
    if not include_short and not post.is_fallback_coverage and not post.title.strip():
        has_media = bool(post.media_urls)
        has_ext_link = _has_external_url(raw_text, post.url)
        if not has_media and not has_ext_link:
            core = _extract_core_text(raw_text)
            lowered = core.lower().rstrip(".!?。！？")
            has_alnum_cjk = bool(_ALNUM_CJK_RE.search(core))
            if not core or not has_alnum_cjk:
                return FilterDecision(
                    noise_flag="ultra_short",
                    noise_reason="純符號／表情貼文（無實質文字）",
                    matched_highlights=matched_highlights,
                )
            if lowered in LOW_SIGNAL_PHRASES:
                return FilterDecision(
                    noise_flag="ultra_short",
                    noise_reason=f"低訊號短回覆：「{core[:20]}」",
                    matched_highlights=matched_highlights,
                )
            if len(core) < 15:
                return FilterDecision(
                    noise_flag="ultra_short",
                    noise_reason=f"超短貼文（{len(core)} 字元，無附圖或連結）",
                    matched_highlights=matched_highlights,
                )

    return FilterDecision(
        noise_flag="none",
        noise_reason="",
        matched_highlights=matched_highlights,
    )
