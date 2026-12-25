from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

from dateutil import parser as date_parser

from app.adapters.rss_adapter import build_google_news_rss_url, fetch_rss_url
from app.db import get_all_settings, get_db, utc_now_iso
from app.services.ai_service import _best_display_label, _extract_topic_tokens
from app.services.filter_engine import evaluate_post
from app.services.translator import needs_translation, translate_to_zh_tw

logger = logging.getLogger(__name__)

HALF_LIFE_DAYS = 7.0
AUTO_TRACK_THRESHOLD = 1.8  # ~2 clicks on related stories triggers auto follow-up fetching
MIN_VISIBLE_WEIGHT = 0.4
FOLLOWUP_CHANNEL_NAME = "MERIDIAN 延伸追蹤"

_EXTRA_SKIP_TOKENS = {
    "reuters", "cnbc", "fox", "bbc", "cnn", "wsj", "espn", "nfl", "nba",
    "cpbl", "npb", "variety", "ign", "guardian", "aljazeera", "marketwatch",
    "techcrunch", "verge", "semianalysis", "information", "yahoo", "deadline",
    "breaking", "christmas", "eve", "holiday", "video", "watch", "live",
    "says", "report", "news", "world", "global", "market", "markets", "stock",
    "stocks", "china", "trump", "musk", "biden",
}


def decay_weight(weight: float, last_clicked_iso: str, now_utc: datetime | None = None) -> float:
    if weight <= 0:
        return 0.0
    now = now_utc or datetime.now(timezone.utc)
    try:
        dt = date_parser.parse(last_clicked_iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        elapsed_days = max(0.0, (now - dt.astimezone(timezone.utc)).total_seconds() / 86400.0)
        return float(weight) * (0.5 ** (elapsed_days / HALF_LIFE_DAYS))
    except Exception:
        return float(weight)


def extract_interest_topics(post: dict[str, Any], max_topics: int = 5) -> list[tuple[str, str]]:
    """Return list of (normalized_key, display_name) topics from a post."""
    tokens = _extract_topic_tokens(post)
    filtered = [t for t in tokens if t not in _EXTRA_SKIP_TOKENS and len(t) >= 3]
    # Prefer informative proper nouns / acronyms / longer words
    filtered.sort(key=lambda t: (any("\u4e00" <= c <= "\u9fff" for c in t), len(t)), reverse=True)
    results: list[tuple[str, str]] = []
    for tok in filtered[:max_topics]:
        display = _best_display_label(tok, [post])
        results.append((tok, display))
    return results


async def _ensure_followup_channel(conn: Any) -> int:
    cur = await conn.execute("SELECT id FROM channels WHERE name = ?", (FOLLOWUP_CHANNEL_NAME,))
    row = await cur.fetchone()
    if row:
        return int(row["id"])
    now = utc_now_iso()
    cur = await conn.execute(
        """
        INSERT INTO channels (
            name, platform, handle_or_url, is_vip, enabled, notify_on_new,
            include_replies, include_reposts, include_short_posts,
            fallback_google_news, created_at
        ) VALUES (?, 'rss', 'auto:interests', 0, 0, 0, 0, 0, 0, 0, ?)
        """,
        (FOLLOWUP_CHANNEL_NAME, now),
    )
    return int(cur.lastrowid)


async def record_post_click(post_id: int) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    now_iso = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    newly_tracked: list[str] = []

    conn = await get_db()
    try:
        cur = await conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
        row = await cur.fetchone()
        if not row:
            return {"recorded": False, "newly_tracked": [], "topics": []}
        post = dict(row)

        ccur = await conn.execute(
            "SELECT category_slug FROM post_categories WHERE post_id = ?",
            (post_id,),
        )
        cats = [str(r["category_slug"]) for r in await ccur.fetchall()]
        primary_cat = cats[0] if cats else "politics"

        topics = extract_interest_topics(post, max_topics=5)
        for tok, display in topics:
            await conn.execute(
                "INSERT INTO interest_clicks (post_id, topic, clicked_at) VALUES (?, ?, ?)",
                (post_id, tok, now_iso),
            )
            tcur = await conn.execute("SELECT * FROM interest_topics WHERE topic = ?", (tok,))
            existing = await tcur.fetchone()
            if existing:
                old_w = decay_weight(float(existing["weight"]), str(existing["last_clicked_at"]), now)
                new_w = round(old_w + 1.0, 3)
                new_clicks = int(existing["click_count"]) + 1
                muted = int(existing["muted"])
                was_tracked = int(existing["auto_tracked"])
                should_track = 1 if (not muted and (was_tracked or new_w >= AUTO_TRACK_THRESHOLD)) else 0
                if should_track and not was_tracked:
                    newly_tracked.append(str(existing["display_name"] or display))
                await conn.execute(
                    """
                    UPDATE interest_topics
                    SET weight = ?, click_count = ?, last_clicked_at = ?, auto_tracked = ?, category_slug = ?
                    WHERE topic = ?
                    """,
                    (new_w, new_clicks, now_iso, should_track, primary_cat, tok),
                )
            else:
                await conn.execute(
                    """
                    INSERT INTO interest_topics (topic, display_name, category_slug, click_count, weight, last_clicked_at, auto_tracked, muted)
                    VALUES (?, ?, ?, 1, 1.0, ?, 0, 0)
                    """,
                    (tok, display, primary_cat, now_iso),
                )
        await conn.commit()
    finally:
        await conn.close()

    # Kick off non-blocking fetch for newly auto-tracked topics
    if newly_tracked:
        asyncio.create_task(sync_auto_tracked_topics(force=False))

    active = await get_active_topics(primary_cat)
    return {
        "recorded": True,
        "newly_tracked": newly_tracked,
        "topics": active,
    }


async def get_active_topics(category_slug: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc)
    conn = await get_db()
    try:
        if category_slug:
            cur = await conn.execute(
                "SELECT * FROM interest_topics WHERE muted = 0 AND category_slug = ?",
                (category_slug,),
            )
        else:
            cur = await conn.execute("SELECT * FROM interest_topics WHERE muted = 0")
        rows = await cur.fetchall()
    finally:
        await conn.close()

    out: list[dict[str, Any]] = []
    for r in rows:
        w = decay_weight(float(r["weight"]), str(r["last_clicked_at"]), now)
        if w < MIN_VISIBLE_WEIGHT:
            continue
        out.append(
            {
                "topic": str(r["topic"]),
                "display_name": str(r["display_name"]),
                "category_slug": str(r["category_slug"]),
                "click_count": int(r["click_count"]),
                "weight": round(w, 2),
                "auto_tracked": bool(r["auto_tracked"]),
                "last_clicked_at": str(r["last_clicked_at"]),
                "last_fetched_at": r["last_fetched_at"],
            }
        )
    out.sort(key=lambda x: (x["auto_tracked"], x["weight"]), reverse=True)
    return out[:limit]


async def dismiss_topic(topic: str) -> bool:
    conn = await get_db()
    try:
        cur = await conn.execute(
            "UPDATE interest_topics SET muted = 1, auto_tracked = 0 WHERE topic = ?",
            (topic.strip().lower(),),
        )
        await conn.commit()
        return bool(cur.rowcount)
    finally:
        await conn.close()


async def sync_auto_tracked_topics(force: bool = False) -> dict[str, Any]:
    """Fetch free Google News RSS follow-up articles for the user's top auto-tracked topics."""
    now = datetime.now(timezone.utc)
    now_iso = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    active = await get_active_topics(category_slug=None, limit=12)
    targets = [t for t in active if t["auto_tracked"]][:5]

    due: list[dict[str, Any]] = []
    for t in targets:
        lf = t.get("last_fetched_at")
        if force or not lf:
            due.append(t)
            continue
        try:
            dt = date_parser.parse(str(lf))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if (now - dt.astimezone(timezone.utc)).total_seconds() >= 1800:  # 30 min
                due.append(t)
        except Exception:
            due.append(t)

    if not due:
        return {"synced_topics": 0, "new_posts": 0}

    settings = await get_all_settings()
    hl_kws = settings.get("highlight_keywords") or []
    mute_kws = settings.get("mute_keywords") or []
    auto_translate = bool(settings.get("auto_translate_enabled", True))
    total_new = 0

    for t in due:
        display = t["display_name"]
        has_cjk = any("\u4e00" <= c <= "\u9fff" for c in display)
        query = f'"{display}" when:3d'
        url = (
            build_google_news_rss_url(query, hl="zh-TW", gl="TW", ceid="TW:zh-Hant")
            if has_cjk
            else build_google_news_rss_url(query, hl="en-US", gl="US", ceid="US:en")
        )
        try:
            items, _ = await fetch_rss_url(url, default_author=f"延伸追蹤 · {display}", timeout=12.0, limit=10)
        except Exception as exc:
            logger.warning("Interest topic sync failed for %s: %s", display, exc)
            continue

        to_translate: list[tuple[int, str]] = []
        conn = await get_db()
        try:
            ch_id = await _ensure_followup_channel(conn)
            fake_ch = {"include_replies": False, "include_reposts": False, "include_short_posts": False}
            for item in items:
                dec = evaluate_post(item, fake_ch, hl_kws, mute_kws)
                trans_src = f"{item.title.strip()}\n{item.content_text.strip()[:700]}" if item.title.strip() else item.content_text.strip()
                tr_status = "pending" if (auto_translate and needs_translation(trans_src)) else "skipped"
                cur = await conn.execute(
                    """
                    INSERT OR IGNORE INTO posts (
                        channel_id, external_id, url, author_name, author_handle,
                        title, content_text, content_zh, translation_status,
                        media_urls_json, published_at, fetched_at,
                        is_reply, is_repost, is_quote, is_fallback_coverage,
                        noise_flag, noise_reason, matched_highlights_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, 0, 0, 0, 0, ?, ?, ?)
                    """,
                    (
                        ch_id,
                        item.external_id,
                        item.url,
                        item.author_name or f"延伸追蹤 · {display}",
                        f"延伸追蹤 · {display}",
                        item.title,
                        item.content_text,
                        tr_status,
                        json.dumps(item.media_urls, ensure_ascii=False),
                        item.published_at,
                        now_iso,
                        dec.noise_flag,
                        dec.noise_reason,
                        json.dumps(list(dict.fromkeys([*dec.matched_highlights, display])), ensure_ascii=False),
                    ),
                )
                if cur.rowcount and cur.lastrowid:
                    pid = int(cur.lastrowid)
                    await conn.execute(
                        "INSERT OR IGNORE INTO post_categories (post_id, category_slug) VALUES (?, ?)",
                        (pid, t["category_slug"]),
                    )
                    total_new += 1
                    if tr_status == "pending" and dec.noise_flag == "none":
                        to_translate.append((pid, trans_src))
            await conn.execute(
                "UPDATE interest_topics SET last_fetched_at = ? WHERE topic = ?",
                (now_iso, t["topic"]),
            )
            await conn.commit()
        finally:
            await conn.close()

        if to_translate:
            results = await asyncio.gather(*(translate_to_zh_tw(src) for _, src in to_translate[:6]), return_exceptions=True)
            conn = await get_db()
            try:
                for (pid, _), tr in zip(to_translate[:6], results):
                    if isinstance(tr, str) and tr.strip():
                        await conn.execute(
                            "UPDATE posts SET content_zh = ?, translation_status = 'done' WHERE id = ?",
                            (tr.strip(), pid),
                        )
                    else:
                        await conn.execute(
                            "UPDATE posts SET translation_status = 'failed' WHERE id = ?",
                            (pid,),
                        )
                await conn.commit()
            finally:
                await conn.close()

    return {"synced_topics": len(due), "new_posts": total_new}
