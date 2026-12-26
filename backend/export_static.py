from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from app import db as db_module
from app.services.ai_service import build_rule_briefing
from app.services.heat_scorer import compute_heat_annotations
from app.services.sync_engine import sync_engine

OUTPUT_DIR = BASE_DIR.parent / "frontend" / "public" / "data"


async def export_snapshot(output_path: Path | None = None, *, skip_sync: bool = False) -> Path:
    out_file = output_path or (OUTPUT_DIR / "snapshot.json")
    out_file.parent.mkdir(parents=True, exist_ok=True)

    await db_module.init_db()
    await db_module.seed_default_data()

    if not skip_sync:
        print("Syncing all channels for static snapshot...")
        summary = await sync_engine.sync_all(force=True)
        print("Sync summary:", {k: summary.get(k) for k in ("synced_channels", "ok", "degraded", "error", "total_new")})

    conn = await db_module.get_db()
    try:
        cats = [
            dict(r)
            for r in await (await conn.execute("SELECT * FROM categories ORDER BY sort_order ASC, slug ASC")).fetchall()
        ]
        raw_channels = [
            dict(r)
            for r in await (await conn.execute("SELECT * FROM channels WHERE enabled = 1 ORDER BY is_vip DESC, id ASC")).fetchall()
        ]
        ch_cat_rows = await (await conn.execute("SELECT channel_id, category_slug FROM channel_categories")).fetchall()
        ch_cat_map: dict[int, list[str]] = {}
        for cr in ch_cat_rows:
            ch_cat_map.setdefault(int(cr["channel_id"]), []).append(str(cr["category_slug"]))

        channels = []
        for ch in raw_channels:
            ch["is_vip"] = bool(ch["is_vip"])
            ch["enabled"] = bool(ch["enabled"])
            ch["notify_on_new"] = bool(ch["notify_on_new"])
            ch["include_replies"] = bool(ch["include_replies"])
            ch["include_reposts"] = bool(ch["include_reposts"])
            ch["include_short_posts"] = bool(ch["include_short_posts"])
            ch["fallback_google_news"] = bool(ch["fallback_google_news"])
            ch["categories"] = ch_cat_map.get(int(ch["id"]), [])
            ch["unread_count"] = 0
            ch["post_count"] = 0
            channels.append(ch)

        since_14d = (
            (datetime.now(timezone.utc) - timedelta(days=14))
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z")
        )
        post_rows = await (
            await conn.execute(
                """
                SELECT p.*, c.name AS channel_name, c.platform AS channel_platform, c.is_vip AS channel_is_vip
                FROM posts p
                JOIN channels c ON c.id = p.channel_id
                WHERE p.published_at >= ?
                ORDER BY p.published_at DESC
                LIMIT 600
                """,
                (since_14d,),
            )
        ).fetchall()

        post_cat_map: dict[int, list[str]] = {}
        if post_rows:
            pids = [int(r["id"]) for r in post_rows]
            placeholders = ",".join("?" for _ in pids)
            pc_rows = await (
                await conn.execute(
                    f"SELECT post_id, category_slug FROM post_categories WHERE post_id IN ({placeholders})",
                    pids,
                )
            ).fetchall()
            for pr in pc_rows:
                post_cat_map.setdefault(int(pr["post_id"]), []).append(str(pr["category_slug"]))

        posts = []
        for r in post_rows:
            try:
                media = json.loads(r["media_urls_json"] or "[]")
            except Exception:
                media = []
            try:
                hl = json.loads(r["matched_highlights_json"] or "[]")
            except Exception:
                hl = []
            pid = int(r["id"])
            posts.append(
                {
                    "id": pid,
                    "channel_id": int(r["channel_id"]),
                    "channel_name": str(r["channel_name"]),
                    "channel_platform": str(r["channel_platform"]),
                    "channel_is_vip": bool(r["channel_is_vip"]),
                    "external_id": str(r["external_id"]),
                    "url": str(r["url"]),
                    "author_name": str(r["author_name"]),
                    "author_handle": str(r["author_handle"]),
                    "title": str(r["title"]),
                    "content_text": str(r["content_text"]),
                    "content_zh": str(r["content_zh"]),
                    "translation_status": str(r["translation_status"]),
                    "media_urls": media if isinstance(media, list) else [],
                    "published_at": str(r["published_at"]),
                    "fetched_at": str(r["fetched_at"]),
                    "is_reply": bool(r["is_reply"]),
                    "is_repost": bool(r["is_repost"]),
                    "is_quote": bool(r["is_quote"]),
                    "is_fallback_coverage": bool(r["is_fallback_coverage"]),
                    "like_count": int(r["like_count"]) if r["like_count"] is not None else None,
                    "repost_count": int(r["repost_count"]) if r["repost_count"] is not None else None,
                    "reply_count": int(r["reply_count"]) if r["reply_count"] is not None else None,
                    "noise_flag": str(r["noise_flag"]),
                    "noise_reason": str(r["noise_reason"]),
                    "matched_highlights": hl if isinstance(hl, list) else [],
                    "categories": post_cat_map.get(pid, []),
                    "is_read": False,
                    "is_bookmarked": False,
                    "bookmark_note": "",
                    "ai_insight_zh": "",
                }
            )
    finally:
        await conn.close()

    # Compute 4-tier heat annotations across non-noise posts
    clean_posts = [p for p in posts if p["noise_flag"] == "none"]
    heat_map = compute_heat_annotations(posts, clean_posts or posts)
    for p in posts:
        h = heat_map.get(p["id"])
        if h:
            p.update(h)

    # Update channel counts
    ch_post_counts: dict[int, int] = {}
    for p in clean_posts:
        ch_post_counts[p["channel_id"]] = ch_post_counts.get(p["channel_id"], 0) + 1
    for ch in channels:
        ch["post_count"] = ch_post_counts.get(int(ch["id"]), 0)
        ch["unread_count"] = ch["post_count"]

    # Build VIP spotlight
    vip_spotlight = []
    for ch in channels:
        if not ch["is_vip"]:
            continue
        latest = next((p for p in clean_posts if p["channel_id"] == ch["id"]), None)
        vip_spotlight.append(
            {
                "channel_id": ch["id"],
                "channel_name": ch["name"],
                "platform": ch["platform"],
                "handle_or_url": ch["handle_or_url"],
                "last_status": ch["last_status"],
                "last_provider": ch["last_provider"],
                "last_error": ch["last_error"],
                "latest_post": latest,
            }
        )

    # Build zero-key editorial briefings for each category
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    briefings: dict[str, dict] = {}
    for scope in ["all", *[c["slug"] for c in cats]]:
        subset = clean_posts if scope == "all" else [p for p in clean_posts if scope in p["categories"]]
        b = build_rule_briefing(subset[:120], scope_category=scope, time_window="24h")
        briefings[scope] = {
            "id": None,
            "scope_category": scope,
            "time_window": "24h",
            "mode": b["mode"],
            "provider": b["provider"],
            "summary_markdown": b["summary_markdown"],
            "clusters": b["clusters"],
            "vip_watch": b["vip_watch"],
            "created_at": generated_at,
        }

    # Format categories
    categories_out = [
        {
            "slug": c["slug"],
            "name": c["name"],
            "icon": c["icon"],
            "color": c["color"],
            "sort_order": int(c["sort_order"]),
            "is_system": bool(c["is_system"]),
            "unread_count": sum(1 for p in clean_posts if c["slug"] in p["categories"]),
            "channel_count": sum(1 for ch in channels if c["slug"] in ch["categories"]),
        }
        for c in cats
    ]

    snapshot = {
        "generated_at": generated_at,
        "categories": categories_out,
        "channels": channels,
        "vip_spotlight": vip_spotlight,
        "posts": posts,
        "briefings": briefings,
    }
    out_file.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote static snapshot: {out_file} ({len(posts)} posts, {out_file.stat().st_size // 1024} KB)")
    return out_file


if __name__ == "__main__":
    skip = os.environ.get("SKIP_SYNC", "").lower() in ("1", "true", "yes")
    asyncio.run(export_snapshot(skip_sync=skip))
