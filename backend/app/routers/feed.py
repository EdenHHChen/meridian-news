from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query

from app.db import get_all_settings, get_db
from app.models import (
    FeedResponse,
    MarkReadRequest,
    PostOut,
    PostPatchRequest,
    VipSpotlightItem,
)
from app.services.ai_service import explain_post_with_gemini
from app.services.heat_scorer import compute_heat_annotations
from app.services.translator import needs_translation, translate_to_zh_tw

router = APIRouter(prefix="/api", tags=["feed"])

_FTS_STRIP_RE = re.compile(r'["\'*^():\[\]{}<>~+-]+')


def _build_fts_match(raw_q: str) -> str:
    """Sanitize user query into safe FTS5 MATCH expression."""
    cleaned = _FTS_STRIP_RE.sub(" ", raw_q or "").strip()
    if not cleaned:
        return ""
    tokens = [tok.strip() for tok in re.split(r"\s+", cleaned) if tok.strip()]
    if not tokens:
        return ""
    # Skip FTS5 for pure punctuation or single-char non-ASCII searches (use LIKE fallback)
    escaped = [f'"{tok.replace(chr(34), "")}"' for tok in tokens if tok]
    return " AND ".join(escaped)


def _row_to_post_out(row: Any, categories_map: dict[int, list[str]]) -> PostOut:
    try:
        media_urls = json.loads(row["media_urls_json"] or "[]")
    except Exception:
        media_urls = []
    try:
        highlights = json.loads(row["matched_highlights_json"] or "[]")
    except Exception:
        highlights = []
    return PostOut(
        id=int(row["id"]),
        channel_id=int(row["channel_id"]),
        channel_name=str(row["channel_name"] or ""),
        channel_platform=str(row["channel_platform"] or ""),
        channel_is_vip=bool(row["channel_is_vip"]),
        external_id=str(row["external_id"] or ""),
        url=str(row["url"] or ""),
        author_name=str(row["author_name"] or ""),
        author_handle=str(row["author_handle"] or ""),
        title=str(row["title"] or ""),
        content_text=str(row["content_text"] or ""),
        content_zh=str(row["content_zh"] or ""),
        translation_status=str(row["translation_status"] or "pending"),
        media_urls=media_urls if isinstance(media_urls, list) else [],
        published_at=str(row["published_at"] or ""),
        fetched_at=str(row["fetched_at"] or ""),
        is_reply=bool(row["is_reply"]),
        is_repost=bool(row["is_repost"]),
        is_quote=bool(row["is_quote"]),
        is_fallback_coverage=bool(row["is_fallback_coverage"]),
        like_count=int(row["like_count"]) if row["like_count"] is not None else None,
        repost_count=int(row["repost_count"]) if row["repost_count"] is not None else None,
        reply_count=int(row["reply_count"]) if row["reply_count"] is not None else None,
        noise_flag=str(row["noise_flag"] or "none"),
        noise_reason=str(row["noise_reason"] or ""),
        matched_highlights=highlights if isinstance(highlights, list) else [],
        categories=categories_map.get(int(row["id"]), []),
        is_read=bool(row["is_read"]),
        is_bookmarked=bool(row["is_bookmarked"]),
        bookmark_note=str(row["bookmark_note"] or ""),
        ai_insight_zh=str(row["ai_insight_zh"] or ""),
    )


@router.get("/feed", response_model=FeedResponse)
async def get_feed(
    category: str | None = Query(default=None),
    channel_id: int | None = Query(default=None),
    vip_only: bool = Query(default=False),
    unread_only: bool = Query(default=False),
    bookmarked_only: bool = Query(default=False),
    highlighted_only: bool = Query(default=False),
    include_noise: bool = Query(default=False),
    hours: int | None = Query(default=None, ge=1, le=24 * 365),
    q: str | None = Query(default=None),
    sort: Literal["latest", "highlights_first"] = Query(default="latest"),
    limit: int = Query(default=40, ge=1, le=150),
    offset: int = Query(default=0, ge=0),
) -> FeedResponse:
    conn = await get_db()
    try:
        base_clauses: list[str] = ["1=1"]
        base_params: list[Any] = []

        if category and category != "all":
            base_clauses.append(
                "EXISTS (SELECT 1 FROM post_categories pc WHERE pc.post_id = p.id AND pc.category_slug = ?)"
            )
            base_params.append(category)
        if channel_id is not None:
            base_clauses.append("p.channel_id = ?")
            base_params.append(channel_id)
        if vip_only:
            base_clauses.append("c.is_vip = 1")
        if unread_only:
            base_clauses.append("p.is_read = 0")
        if bookmarked_only:
            base_clauses.append("p.is_bookmarked = 1")
        if highlighted_only:
            base_clauses.append("p.matched_highlights_json != '[]'")
        if hours is not None:
            since_iso = (
                (datetime.now(timezone.utc) - timedelta(hours=hours))
                .replace(microsecond=0)
                .isoformat()
                .replace("+00:00", "Z")
            )
            base_clauses.append("p.published_at >= ?")
            base_params.append(since_iso)

        search_join = ""
        search_text = (q or "").strip()
        if search_text:
            # Prefer FTS5 for multi-char ASCII/space queries; use LIKE for CJK substrings or punctuation
            has_cjk = any("\u3040" <= ch <= "\u9fff" for ch in search_text)
            fts_expr = "" if has_cjk else _build_fts_match(search_text)
            if fts_expr:
                search_join = "JOIN posts_fts fts ON fts.rowid = p.id"
                base_clauses.append("posts_fts MATCH ?")
                base_params.append(fts_expr)
            else:
                like_pat = f"%{search_text}%"
                base_clauses.append(
                    "(p.title LIKE ? OR p.content_text LIKE ? OR p.content_zh LIKE ? OR p.author_name LIKE ? OR p.bookmark_note LIKE ?)"
                )
                base_params.extend([like_pat, like_pat, like_pat, like_pat, like_pat])

        base_where = " AND ".join(base_clauses)

        # Count hidden noise under current filter (without noise exclusion)
        noise_cur = await conn.execute(
            f"""
            SELECT COUNT(*) AS cnt
            FROM posts p
            JOIN channels c ON c.id = p.channel_id
            {search_join}
            WHERE {base_where} AND p.noise_flag != 'none'
            """,
            base_params,
        )
        hidden_noise_count = int((await noise_cur.fetchone())["cnt"])

        visible_clauses = list(base_clauses)
        if not include_noise and not bookmarked_only:
            visible_clauses.append("p.noise_flag = 'none'")
        visible_where = " AND ".join(visible_clauses)

        cnt_cur = await conn.execute(
            f"""
            SELECT COUNT(*) AS cnt
            FROM posts p
            JOIN channels c ON c.id = p.channel_id
            {search_join}
            WHERE {visible_where}
            """,
            base_params,
        )
        total = int((await cnt_cur.fetchone())["cnt"])

        order_sql = (
            "(CASE WHEN p.matched_highlights_json != '[]' THEN 0 ELSE 1 END) ASC, "
            "c.is_vip DESC, p.published_at DESC"
            if sort == "highlights_first"
            else "p.published_at DESC, p.id DESC"
        )

        data_cur = await conn.execute(
            f"""
            SELECT p.*, c.name AS channel_name, c.platform AS channel_platform, c.is_vip AS channel_is_vip
            FROM posts p
            JOIN channels c ON c.id = p.channel_id
            {search_join}
            WHERE {visible_where}
            ORDER BY {order_sql}
            LIMIT ? OFFSET ?
            """,
            [*base_params, limit, offset],
        )
        rows = await data_cur.fetchall()

        cat_map: dict[int, list[str]] = defaultdict(list)
        if rows:
            pids = [int(r["id"]) for r in rows]
            placeholders = ",".join("?" for _ in pids)
            ccur = await conn.execute(
                f"SELECT post_id, category_slug FROM post_categories WHERE post_id IN ({placeholders})",
                pids,
            )
            for cr in await ccur.fetchall():
                cat_map[int(cr["post_id"])].append(cr["category_slug"])

        items = [_row_to_post_out(r, cat_map) for r in rows]

        # Compute honest 4-tier attention heat scores using recent 72h corpus for cross-channel counts
        if items:
            since_72h = (
                (datetime.now(timezone.utc) - timedelta(hours=72))
                .replace(microsecond=0)
                .isoformat()
                .replace("+00:00", "Z")
            )
            corp_cur = await conn.execute(
                """
                SELECT p.id, p.channel_id, p.title, p.content_text, p.published_at,
                       p.matched_highlights_json, c.name AS channel_name, c.is_vip AS channel_is_vip
                FROM posts p
                JOIN channels c ON c.id = p.channel_id
                WHERE p.noise_flag = 'none' AND p.published_at >= ?
                ORDER BY p.published_at DESC
                LIMIT 350
                """,
                (since_72h,),
            )
            corp_rows = [dict(cr) for cr in await corp_cur.fetchall()]
            target_dicts = [
                {
                    "id": it.id,
                    "channel_id": it.channel_id,
                    "channel_name": it.channel_name,
                    "channel_is_vip": it.channel_is_vip,
                    "title": it.title,
                    "content_text": it.content_text,
                    "published_at": it.published_at,
                    "matched_highlights": it.matched_highlights,
                    "is_fallback_coverage": it.is_fallback_coverage,
                    "like_count": it.like_count,
                    "repost_count": it.repost_count,
                    "reply_count": it.reply_count,
                }
                for it in items
            ]
            heat_map = compute_heat_annotations(target_dicts, corp_rows or target_dicts)
            for it in items:
                h = heat_map.get(it.id)
                if h:
                    it.heat_level = h["heat_level"]
                    it.heat_label = h["heat_label"]
                    it.heat_score = h["heat_score"]
                    it.heat_reason = h["heat_reason"]
            if sort == "highlights_first":
                items.sort(key=lambda x: (x.heat_score, x.published_at), reverse=True)

        # Global badge counts (non-noise)
        u_cur = await conn.execute(
            "SELECT COUNT(*) AS c FROM posts WHERE noise_flag = 'none' AND is_read = 0"
        )
        total_unread = int((await u_cur.fetchone())["c"])

        b_cur = await conn.execute("SELECT COUNT(*) AS c FROM posts WHERE is_bookmarked = 1")
        total_bookmarked = int((await b_cur.fetchone())["c"])

        h_cur = await conn.execute(
            "SELECT COUNT(*) AS c FROM posts WHERE noise_flag = 'none' AND matched_highlights_json != '[]'"
        )
        total_highlighted = int((await h_cur.fetchone())["c"])

        uc_cur = await conn.execute(
            """
            SELECT pc.category_slug, COUNT(*) AS cnt
            FROM posts p
            JOIN post_categories pc ON pc.post_id = p.id
            WHERE p.noise_flag = 'none' AND p.is_read = 0
            GROUP BY pc.category_slug
            """
        )
        unread_by_category = {str(r["category_slug"]): int(r["cnt"]) for r in await uc_cur.fetchall()}

        uch_cur = await conn.execute(
            """
            SELECT channel_id, COUNT(*) AS cnt
            FROM posts
            WHERE noise_flag = 'none' AND is_read = 0
            GROUP BY channel_id
            """
        )
        unread_by_channel = {str(r["channel_id"]): int(r["cnt"]) for r in await uch_cur.fetchall()}

        return FeedResponse(
            items=items,
            total=total,
            hidden_noise_count=hidden_noise_count,
            total_unread=total_unread,
            total_bookmarked=total_bookmarked,
            total_highlighted=total_highlighted,
            unread_by_category=unread_by_category,
            unread_by_channel=unread_by_channel,
        )
    finally:
        await conn.close()


@router.get("/feed/vip-spotlight", response_model=list[VipSpotlightItem])
async def get_vip_spotlight() -> list[VipSpotlightItem]:
    conn = await get_db()
    try:
        ch_cur = await conn.execute(
            "SELECT * FROM channels WHERE is_vip = 1 AND enabled = 1 ORDER BY id ASC"
        )
        vip_channels = await ch_cur.fetchall()
        out: list[VipSpotlightItem] = []
        for ch in vip_channels:
            pcur = await conn.execute(
                """
                SELECT p.*, c.name AS channel_name, c.platform AS channel_platform, c.is_vip AS channel_is_vip
                FROM posts p
                JOIN channels c ON c.id = p.channel_id
                WHERE p.channel_id = ? AND p.noise_flag = 'none'
                ORDER BY p.published_at DESC
                LIMIT 1
                """,
                (ch["id"],),
            )
            prow = await pcur.fetchone()
            latest_post: PostOut | None = None
            if prow:
                ccur = await conn.execute(
                    "SELECT category_slug FROM post_categories WHERE post_id = ?",
                    (prow["id"],),
                )
                cats = [cr["category_slug"] for cr in await ccur.fetchall()]
                latest_post = _row_to_post_out(prow, {int(prow["id"]): cats})
            out.append(
                VipSpotlightItem(
                    channel_id=int(ch["id"]),
                    channel_name=str(ch["name"]),
                    platform=str(ch["platform"]),
                    handle_or_url=str(ch["handle_or_url"]),
                    last_status=str(ch["last_status"] or "never"),
                    last_provider=str(ch["last_provider"] or ""),
                    last_error=str(ch["last_error"] or ""),
                    latest_post=latest_post,
                )
            )
        return out
    finally:
        await conn.close()


@router.patch("/posts/{post_id}", response_model=PostOut)
async def patch_post(post_id: int, req: PostPatchRequest) -> PostOut:
    conn = await get_db()
    try:
        sets: list[str] = []
        params: list[Any] = []
        if req.is_read is not None:
            sets.append("is_read = ?")
            params.append(int(req.is_read))
        if req.is_bookmarked is not None:
            sets.append("is_bookmarked = ?")
            params.append(int(req.is_bookmarked))
        if req.bookmark_note is not None:
            sets.append("bookmark_note = ?")
            params.append(req.bookmark_note)
        if sets:
            params.append(post_id)
            await conn.execute(f"UPDATE posts SET {', '.join(sets)} WHERE id = ?", params)
            await conn.commit()

        cur = await conn.execute(
            """
            SELECT p.*, c.name AS channel_name, c.platform AS channel_platform, c.is_vip AS channel_is_vip
            FROM posts p JOIN channels c ON c.id = p.channel_id
            WHERE p.id = ?
            """,
            (post_id,),
        )
        row = await cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="找不到該貼文")
        ccur = await conn.execute(
            "SELECT category_slug FROM post_categories WHERE post_id = ?",
            (post_id,),
        )
        cats = [cr["category_slug"] for cr in await ccur.fetchall()]
        return _row_to_post_out(row, {post_id: cats})
    finally:
        await conn.close()


@router.post("/posts/mark-read")
async def mark_read(req: MarkReadRequest) -> dict[str, int]:
    conn = await get_db()
    try:
        if req.all:
            cur = await conn.execute("UPDATE posts SET is_read = 1 WHERE is_read = 0 AND noise_flag = 'none'")
        elif req.channel_id is not None:
            cur = await conn.execute(
                "UPDATE posts SET is_read = 1 WHERE is_read = 0 AND channel_id = ?",
                (req.channel_id,),
            )
        elif req.category and req.category != "all":
            cur = await conn.execute(
                """
                UPDATE posts SET is_read = 1
                WHERE is_read = 0 AND noise_flag = 'none'
                  AND EXISTS (SELECT 1 FROM post_categories pc WHERE pc.post_id = posts.id AND pc.category_slug = ?)
                """,
                (req.category,),
            )
        else:
            cur = await conn.execute("UPDATE posts SET is_read = 1 WHERE is_read = 0 AND noise_flag = 'none'")
        await conn.commit()
        return {"updated": cur.rowcount or 0}
    finally:
        await conn.close()


@router.post("/posts/{post_id}/translate", response_model=PostOut)
async def retry_translate(post_id: int) -> PostOut:
    conn = await get_db()
    try:
        cur = await conn.execute(
            """
            SELECT p.*, c.name AS channel_name, c.platform AS channel_platform, c.is_vip AS channel_is_vip
            FROM posts p JOIN channels c ON c.id = p.channel_id
            WHERE p.id = ?
            """,
            (post_id,),
        )
        row = await cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="找不到該貼文")
        title = str(row["title"] or "").strip()
        content = str(row["content_text"] or "").strip()
        source = f"{title}\n{content[:1200]}" if title and content and content != title else (title or content)
    finally:
        await conn.close()

    if not needs_translation(source):
        status = "skipped"
        translated = ""
    else:
        tr = await translate_to_zh_tw(source)
        if tr:
            status = "done"
            translated = tr
        else:
            status = "failed"
            translated = ""

    conn = await get_db()
    try:
        await conn.execute(
            "UPDATE posts SET content_zh = ?, translation_status = ? WHERE id = ?",
            (translated, status, post_id),
        )
        await conn.commit()
        cur = await conn.execute(
            """
            SELECT p.*, c.name AS channel_name, c.platform AS channel_platform, c.is_vip AS channel_is_vip
            FROM posts p JOIN channels c ON c.id = p.channel_id
            WHERE p.id = ?
            """,
            (post_id,),
        )
        row = await cur.fetchone()
        ccur = await conn.execute("SELECT category_slug FROM post_categories WHERE post_id = ?", (post_id,))
        cats = [cr["category_slug"] for cr in await ccur.fetchall()]
        return _row_to_post_out(row, {post_id: cats})
    finally:
        await conn.close()


@router.post("/posts/{post_id}/ai-explain", response_model=PostOut)
async def ai_explain_post(post_id: int) -> PostOut:
    settings = await get_all_settings()
    if settings.get("ai_provider") != "gemini" or not settings.get("gemini_api_key"):
        raise HTTPException(
            status_code=400,
            detail="尚未設定選配的 Gemini 免費額度 API Key（可於設定頁填入解鎖單篇深度解讀）",
        )
    conn = await get_db()
    try:
        cur = await conn.execute(
            """
            SELECT p.*, c.name AS channel_name, c.platform AS channel_platform, c.is_vip AS channel_is_vip
            FROM posts p JOIN channels c ON c.id = p.channel_id
            WHERE p.id = ?
            """,
            (post_id,),
        )
        row = await cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="找不到該貼文")
        post_dict = dict(row)
    finally:
        await conn.close()

    insight = await explain_post_with_gemini(post_dict, settings)
    if not insight:
        raise HTTPException(status_code=502, detail="Gemini 解讀失敗，請稍後再試或檢查 API Key 額度")

    conn = await get_db()
    try:
        await conn.execute("UPDATE posts SET ai_insight_zh = ? WHERE id = ?", (insight, post_id))
        await conn.commit()
        cur = await conn.execute(
            """
            SELECT p.*, c.name AS channel_name, c.platform AS channel_platform, c.is_vip AS channel_is_vip
            FROM posts p JOIN channels c ON c.id = p.channel_id
            WHERE p.id = ?
            """,
            (post_id,),
        )
        row = await cur.fetchone()
        ccur = await conn.execute("SELECT category_slug FROM post_categories WHERE post_id = ?", (post_id,))
        cats = [cr["category_slug"] for cr in await ccur.fetchall()]
        return _row_to_post_out(row, {post_id: cats})
    finally:
        await conn.close()
