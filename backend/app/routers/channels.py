from __future__ import annotations

from collections import defaultdict
from typing import Any

from fastapi import APIRouter, HTTPException

from app.adapters import get_adapter, list_platforms
from app.db import get_all_settings, get_db, utc_now_iso
from app.models import (
    CategoryBase,
    CategoryOut,
    ChannelCreate,
    ChannelOut,
    ChannelUpdate,
    PlatformInfo,
    PostPreview,
    TestChannelRequest,
    TestChannelResponse,
)

router = APIRouter(prefix="/api", tags=["channels"])


@router.get("/platforms", response_model=list[PlatformInfo])
async def get_platforms() -> list[PlatformInfo]:
    return [PlatformInfo(**p) for p in list_platforms(include_planned=True)]


@router.get("/categories", response_model=list[CategoryOut])
async def get_categories() -> list[CategoryOut]:
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT * FROM categories ORDER BY sort_order ASC, slug ASC")
        cats = await cur.fetchall()

        ucur = await conn.execute(
            """
            SELECT pc.category_slug, COUNT(*) AS cnt
            FROM posts p
            JOIN post_categories pc ON pc.post_id = p.id
            WHERE p.noise_flag = 'none' AND p.is_read = 0
            GROUP BY pc.category_slug
            """
        )
        unread_map = {str(r["category_slug"]): int(r["cnt"]) for r in await ucur.fetchall()}

        ccur = await conn.execute(
            "SELECT category_slug, COUNT(*) AS cnt FROM channel_categories GROUP BY category_slug"
        )
        ch_count_map = {str(r["category_slug"]): int(r["cnt"]) for r in await ccur.fetchall()}

        return [
            CategoryOut(
                slug=str(r["slug"]),
                name=str(r["name"]),
                icon=str(r["icon"]),
                color=str(r["color"]),
                sort_order=int(r["sort_order"]),
                is_system=bool(r["is_system"]),
                unread_count=unread_map.get(str(r["slug"]), 0),
                channel_count=ch_count_map.get(str(r["slug"]), 0),
            )
            for r in cats
        ]
    finally:
        await conn.close()


@router.post("/categories", response_model=CategoryOut, status_code=201)
async def create_category(req: CategoryBase) -> CategoryOut:
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT slug FROM categories WHERE slug = ?", (req.slug,))
        if await cur.fetchone():
            raise HTTPException(status_code=409, detail=f"分類代號 {req.slug} 已存在")
        await conn.execute(
            """
            INSERT INTO categories (slug, name, icon, color, sort_order, is_system)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (req.slug, req.name.strip(), req.icon, req.color, req.sort_order),
        )
        await conn.commit()
        return CategoryOut(**req.model_dump(), is_system=False, unread_count=0, channel_count=0)
    finally:
        await conn.close()


@router.delete("/categories/{slug}")
async def delete_category(slug: str) -> dict[str, str]:
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT is_system FROM categories WHERE slug = ?", (slug,))
        row = await cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="找不到該分類")
        if bool(row["is_system"]):
            raise HTTPException(status_code=400, detail="內建系統分類不可刪除")
        await conn.execute("DELETE FROM categories WHERE slug = ?", (slug,))
        await conn.commit()
        return {"deleted": slug}
    finally:
        await conn.close()


async def _fetch_channel_out(conn: Any, channel_id: int) -> ChannelOut:
    cur = await conn.execute("SELECT * FROM channels WHERE id = ?", (channel_id,))
    row = await cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="找不到該頻道")
    ccur = await conn.execute(
        "SELECT category_slug FROM channel_categories WHERE channel_id = ?",
        (channel_id,),
    )
    cats = [str(r["category_slug"]) for r in await ccur.fetchall()]
    ucur = await conn.execute(
        "SELECT COUNT(*) AS cnt FROM posts WHERE channel_id = ? AND noise_flag = 'none' AND is_read = 0",
        (channel_id,),
    )
    unread = int((await ucur.fetchone())["cnt"])
    pcur = await conn.execute(
        "SELECT COUNT(*) AS cnt FROM posts WHERE channel_id = ?",
        (channel_id,),
    )
    post_count = int((await pcur.fetchone())["cnt"])
    return ChannelOut(
        id=int(row["id"]),
        name=str(row["name"]),
        platform=str(row["platform"]),
        handle_or_url=str(row["handle_or_url"]),
        custom_feed_url=str(row["custom_feed_url"] or ""),
        avatar_url=str(row["avatar_url"] or ""),
        is_vip=bool(row["is_vip"]),
        enabled=bool(row["enabled"]),
        notify_on_new=bool(row["notify_on_new"]),
        include_replies=bool(row["include_replies"]),
        include_reposts=bool(row["include_reposts"]),
        include_short_posts=bool(row["include_short_posts"]),
        fallback_google_news=bool(row["fallback_google_news"]),
        sync_interval_minutes=row["sync_interval_minutes"],
        last_sync_at=row["last_sync_at"],
        last_status=str(row["last_status"] or "never"),
        last_provider=str(row["last_provider"] or ""),
        last_error=str(row["last_error"] or ""),
        consecutive_failures=int(row["consecutive_failures"] or 0),
        created_at=str(row["created_at"]),
        categories=cats,
        unread_count=unread,
        post_count=post_count,
    )


@router.get("/channels", response_model=list[ChannelOut])
async def get_channels() -> list[ChannelOut]:
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT * FROM channels ORDER BY is_vip DESC, id ASC")
        rows = await cur.fetchall()
        ccur = await conn.execute("SELECT channel_id, category_slug FROM channel_categories")
        cat_map: dict[int, list[str]] = defaultdict(list)
        for cr in await ccur.fetchall():
            cat_map[int(cr["channel_id"])].append(str(cr["category_slug"]))

        ucur = await conn.execute(
            """
            SELECT channel_id, COUNT(*) AS cnt
            FROM posts
            WHERE noise_flag = 'none' AND is_read = 0
            GROUP BY channel_id
            """
        )
        unread_map = {int(r["channel_id"]): int(r["cnt"]) for r in await ucur.fetchall()}

        pcur = await conn.execute("SELECT channel_id, COUNT(*) AS cnt FROM posts GROUP BY channel_id")
        post_map = {int(r["channel_id"]): int(r["cnt"]) for r in await pcur.fetchall()}

        return [
            ChannelOut(
                id=int(r["id"]),
                name=str(r["name"]),
                platform=str(r["platform"]),
                handle_or_url=str(r["handle_or_url"]),
                custom_feed_url=str(r["custom_feed_url"] or ""),
                avatar_url=str(r["avatar_url"] or ""),
                is_vip=bool(r["is_vip"]),
                enabled=bool(r["enabled"]),
                notify_on_new=bool(r["notify_on_new"]),
                include_replies=bool(r["include_replies"]),
                include_reposts=bool(r["include_reposts"]),
                include_short_posts=bool(r["include_short_posts"]),
                fallback_google_news=bool(r["fallback_google_news"]),
                sync_interval_minutes=r["sync_interval_minutes"],
                last_sync_at=r["last_sync_at"],
                last_status=str(r["last_status"] or "never"),
                last_provider=str(r["last_provider"] or ""),
                last_error=str(r["last_error"] or ""),
                consecutive_failures=int(r["consecutive_failures"] or 0),
                created_at=str(r["created_at"]),
                categories=cat_map.get(int(r["id"]), []),
                unread_count=unread_map.get(int(r["id"]), 0),
                post_count=post_map.get(int(r["id"]), 0),
            )
            for r in rows
        ]
    finally:
        await conn.close()


@router.post("/channels/test", response_model=TestChannelResponse)
async def test_channel(req: TestChannelRequest) -> TestChannelResponse:
    adapter = get_adapter(req.platform)
    if not adapter:
        raise HTTPException(status_code=400, detail=f"不支援的平台類型：{req.platform}")
    settings = await get_all_settings()
    fake_channel = {
        "name": req.name or req.handle_or_url,
        "platform": req.platform,
        "handle_or_url": req.handle_or_url,
        "custom_feed_url": req.custom_feed_url,
        "fallback_google_news": req.fallback_google_news,
    }
    res = await adapter.fetch(fake_channel, settings)
    previews = [
        PostPreview(
            external_id=it.external_id,
            url=it.url,
            author_name=it.author_name,
            author_handle=it.author_handle,
            title=it.title,
            content_text=it.content_text[:280],
            media_urls=it.media_urls,
            published_at=it.published_at,
            is_reply=it.is_reply,
            is_repost=it.is_repost,
            is_quote=it.is_quote,
            is_fallback_coverage=it.is_fallback_coverage,
        )
        for it in res.items[:3]
    ]
    return TestChannelResponse(
        ok=res.status in ("ok", "degraded") and len(res.items) > 0,
        status=res.status,
        provider_used=res.provider_used,
        error_message=res.error_message,
        total_found=len(res.items),
        previews=previews,
    )


@router.post("/channels", response_model=ChannelOut, status_code=201)
async def create_channel(req: ChannelCreate) -> ChannelOut:
    if not get_adapter(req.platform):
        raise HTTPException(status_code=400, detail=f"尚未實作的平台：{req.platform}")
    conn = await get_db()
    try:
        now = utc_now_iso()
        cur = await conn.execute(
            """
            INSERT INTO channels (
                name, platform, handle_or_url, custom_feed_url, avatar_url,
                is_vip, enabled, notify_on_new, include_replies, include_reposts,
                include_short_posts, fallback_google_news, sync_interval_minutes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.name.strip(),
                req.platform,
                req.handle_or_url.strip(),
                req.custom_feed_url.strip(),
                req.avatar_url.strip(),
                int(req.is_vip),
                int(req.enabled),
                int(req.notify_on_new),
                int(req.include_replies),
                int(req.include_reposts),
                int(req.include_short_posts),
                int(req.fallback_google_news),
                req.sync_interval_minutes,
                now,
            ),
        )
        channel_id = int(cur.lastrowid)
        for slug in dict.fromkeys(req.categories):
            await conn.execute(
                "INSERT OR IGNORE INTO channel_categories (channel_id, category_slug) VALUES (?, ?)",
                (channel_id, slug),
            )
        await conn.commit()
        return await _fetch_channel_out(conn, channel_id)
    finally:
        await conn.close()


@router.put("/channels/{channel_id}", response_model=ChannelOut)
async def update_channel(channel_id: int, req: ChannelUpdate) -> ChannelOut:
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT id FROM channels WHERE id = ?", (channel_id,))
        if not await cur.fetchone():
            raise HTTPException(status_code=404, detail="找不到該頻道")
        data = req.model_dump(exclude_unset=True)
        categories = data.pop("categories", None)

        if "platform" in data and data["platform"] and not get_adapter(data["platform"]):
            raise HTTPException(status_code=400, detail=f"尚未實作的平台：{data['platform']}")

        bool_fields = {
            "is_vip", "enabled", "notify_on_new",
            "include_replies", "include_reposts", "include_short_posts", "fallback_google_news",
        }
        sets: list[str] = []
        params: list[Any] = []
        for k, v in data.items():
            if k in bool_fields and v is not None:
                sets.append(f"{k} = ?")
                params.append(int(bool(v)))
            else:
                sets.append(f"{k} = ?")
                params.append(v.strip() if isinstance(v, str) else v)

        if sets:
            params.append(channel_id)
            await conn.execute(f"UPDATE channels SET {', '.join(sets)} WHERE id = ?", params)

        if categories is not None:
            await conn.execute("DELETE FROM channel_categories WHERE channel_id = ?", (channel_id,))
            for slug in dict.fromkeys(categories):
                await conn.execute(
                    "INSERT OR IGNORE INTO channel_categories (channel_id, category_slug) VALUES (?, ?)",
                    (channel_id, slug),
                )
            # Keep existing posts synced with the channel's updated category tags
            await conn.execute(
                "DELETE FROM post_categories WHERE post_id IN (SELECT id FROM posts WHERE channel_id = ?)",
                (channel_id,),
            )
            for slug in dict.fromkeys(categories):
                await conn.execute(
                    """
                    INSERT OR IGNORE INTO post_categories (post_id, category_slug)
                    SELECT id, ? FROM posts WHERE channel_id = ?
                    """,
                    (slug, channel_id),
                )

        await conn.commit()
        return await _fetch_channel_out(conn, channel_id)
    finally:
        await conn.close()


@router.delete("/channels/{channel_id}")
async def delete_channel(channel_id: int) -> dict[str, int]:
    conn = await get_db()
    try:
        cur = await conn.execute("DELETE FROM channels WHERE id = ?", (channel_id,))
        if not cur.rowcount:
            raise HTTPException(status_code=404, detail="找不到該頻道")
        await conn.commit()
        return {"deleted": channel_id}
    finally:
        await conn.close()
