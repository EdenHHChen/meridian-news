from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

from dateutil import parser as date_parser

from app.adapters import get_adapter
from app.db import get_all_settings, get_db, utc_now_iso
from app.services.filter_engine import evaluate_post
from app.services.notifier import notify_new_posts
from app.services.translator import needs_translation, translate_to_zh_tw

logger = logging.getLogger(__name__)


class SyncEngine:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self.running: bool = False
        self.last_run_at: str | None = None
        self.last_summary: dict[str, Any] = {}
        self.current_channel: str = ""

    def status(self) -> dict[str, Any]:
        return {
            "running": self.running,
            "current_channel": self.current_channel,
            "last_run_at": self.last_run_at,
            "last_summary": self.last_summary,
        }

    async def _load_channel_with_categories(self, channel_id: int | None = None) -> list[dict[str, Any]]:
        conn = await get_db()
        try:
            if channel_id is not None:
                cur = await conn.execute("SELECT * FROM channels WHERE id = ?", (channel_id,))
            else:
                cur = await conn.execute("SELECT * FROM channels WHERE enabled = 1 ORDER BY is_vip DESC, id ASC")
            rows = await cur.fetchall()
            channels: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                ccur = await conn.execute(
                    "SELECT category_slug FROM channel_categories WHERE channel_id = ?",
                    (d["id"],),
                )
                d["categories"] = [cr["category_slug"] for cr in await ccur.fetchall()]
                channels.append(d)
            return channels
        finally:
            await conn.close()

    def _is_channel_due(self, ch: dict[str, Any], settings: dict[str, Any], now_utc: datetime) -> bool:
        last_sync = ch.get("last_sync_at")
        if not last_sync:
            return True
        # Fast recovery after Mac sleep/wake or transient network errors: retry failed channels in 2 min
        if ch.get("last_status") == "error":
            try:
                last_dt = date_parser.parse(str(last_sync))
                if last_dt.tzinfo is None:
                    last_dt = last_dt.replace(tzinfo=timezone.utc)
                elapsed_min = (now_utc - last_dt.astimezone(timezone.utc)).total_seconds() / 60.0
                return elapsed_min >= 2.0
            except Exception:
                return True
        interval_min = ch.get("sync_interval_minutes")
        if not interval_min:
            interval_min = (
                int(settings.get("vip_sync_interval_minutes", 10))
                if ch.get("is_vip")
                else int(settings.get("normal_sync_interval_minutes", 20))
            )
        try:
            last_dt = date_parser.parse(str(last_sync))
            if last_dt.tzinfo is None:
                last_dt = last_dt.replace(tzinfo=timezone.utc)
            elapsed_min = (now_utc - last_dt.astimezone(timezone.utc)).total_seconds() / 60.0
            return elapsed_min >= max(5, int(interval_min))
        except Exception:
            return True

    async def _sync_single(self, ch: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
        self.current_channel = ch["name"]
        adapter = get_adapter(ch["platform"])
        now_iso = utc_now_iso()
        is_initial_backfill = not bool(ch.get("last_sync_at"))

        if not adapter:
            conn = await get_db()
            try:
                await conn.execute(
                    """
                    UPDATE channels
                    SET last_sync_at = ?, last_status = 'error', last_error = ?, consecutive_failures = consecutive_failures + 1
                    WHERE id = ?
                    """,
                    (now_iso, f"找不到平台外掛：{ch['platform']}", ch["id"]),
                )
                await conn.commit()
            finally:
                await conn.close()
            return {"channel_id": ch["id"], "name": ch["name"], "status": "error", "new_posts": 0, "notify_items": []}

        result = await adapter.fetch(ch, settings)
        highlight_kws = settings.get("highlight_keywords") or []
        mute_kws = settings.get("mute_keywords") or []
        auto_translate = bool(settings.get("auto_translate_enabled", True))

        new_post_records: list[dict[str, Any]] = []
        inserted_ids_for_translation: list[tuple[int, str]] = []

        conn = await get_db()
        try:
            for item in result.items:
                decision = evaluate_post(item, ch, highlight_kws, mute_kws)
                # Decide initial translation status
                trans_source = item.title.strip() if item.title.strip() else item.content_text.strip()
                if item.title.strip() and item.content_text.strip() and item.content_text.strip() != item.title.strip():
                    # Keep concise combined source for translation of news RSS items
                    trans_source = f"{item.title.strip()}\n{item.content_text.strip()[:900]}"
                if not auto_translate:
                    trans_status = "pending"
                    content_zh = ""
                elif not needs_translation(trans_source):
                    trans_status = "skipped"
                    content_zh = ""
                else:
                    trans_status = "pending"
                    content_zh = ""

                cur = await conn.execute(
                    """
                    INSERT OR IGNORE INTO posts (
                        channel_id, external_id, url, author_name, author_handle,
                        title, content_text, content_zh, translation_status,
                        media_urls_json, published_at, fetched_at,
                        is_reply, is_repost, is_quote, is_fallback_coverage,
                        like_count, repost_count, reply_count,
                        noise_flag, noise_reason, matched_highlights_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ch["id"],
                        item.external_id,
                        item.url,
                        item.author_name,
                        item.author_handle,
                        item.title,
                        item.content_text,
                        content_zh,
                        trans_status,
                        json.dumps(item.media_urls, ensure_ascii=False),
                        item.published_at,
                        now_iso,
                        int(item.is_reply),
                        int(item.is_repost),
                        int(item.is_quote),
                        int(item.is_fallback_coverage),
                        item.like_count,
                        item.repost_count,
                        item.reply_count,
                        decision.noise_flag,
                        decision.noise_reason,
                        json.dumps(decision.matched_highlights, ensure_ascii=False),
                    ),
                )
                if cur.rowcount and cur.lastrowid:
                    pid = int(cur.lastrowid)
                    for slug in ch.get("categories") or []:
                        await conn.execute(
                            "INSERT OR IGNORE INTO post_categories (post_id, category_slug) VALUES (?, ?)",
                            (pid, slug),
                        )
                    rec = {
                        "id": pid,
                        "channel_id": ch["id"],
                        "channel_name": ch["name"],
                        "channel_is_vip": bool(ch.get("is_vip")),
                        "channel_notify_on_new": bool(ch.get("notify_on_new", True)),
                        "title": item.title,
                        "content_text": item.content_text,
                        "content_zh": "",
                        "noise_flag": decision.noise_flag,
                        "matched_highlights": decision.matched_highlights,
                    }
                    new_post_records.append(rec)
                    if trans_status == "pending" and decision.noise_flag == "none":
                        inserted_ids_for_translation.append((pid, trans_source))

            # Update channel health status
            if result.status == "error":
                await conn.execute(
                    """
                    UPDATE channels
                    SET last_sync_at = ?, last_status = 'error', last_provider = ?,
                        last_error = ?, consecutive_failures = consecutive_failures + 1
                    WHERE id = ?
                    """,
                    (now_iso, result.provider_used, result.error_message[:400], ch["id"]),
                )
            else:
                await conn.execute(
                    """
                    UPDATE channels
                    SET last_sync_at = ?, last_status = ?, last_provider = ?,
                        last_error = ?, consecutive_failures = 0
                    WHERE id = ?
                    """,
                    (now_iso, result.status, result.provider_used, result.error_message[:400], ch["id"]),
                )
            await conn.commit()
        finally:
            await conn.close()

        # Translate up to 15 newest non-noise posts per channel per sync cycle
        if auto_translate and inserted_ids_for_translation:
            to_translate = inserted_ids_for_translation[:15]
            tasks = [translate_to_zh_tw(src) for _, src in to_translate]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            rec_map = {r["id"]: r for r in new_post_records}
            conn = await get_db()
            try:
                for (pid, _), tr in zip(to_translate, results):
                    if isinstance(tr, str) and tr.strip():
                        await conn.execute(
                            "UPDATE posts SET content_zh = ?, translation_status = 'done' WHERE id = ?",
                            (tr.strip(), pid),
                        )
                        if pid in rec_map:
                            rec_map[pid]["content_zh"] = tr.strip()
                    else:
                        await conn.execute(
                            "UPDATE posts SET translation_status = 'failed' WHERE id = ?",
                            (pid,),
                        )
                await conn.commit()
            finally:
                await conn.close()

        notify_items = [] if is_initial_backfill else new_post_records
        return {
            "channel_id": ch["id"],
            "name": ch["name"],
            "status": result.status,
            "provider": result.provider_used,
            "fetched": len(result.items),
            "new_posts": len(new_post_records),
            "error": result.error_message,
            "notify_items": notify_items,
        }

    async def sync_channel(self, channel_id: int) -> dict[str, Any]:
        async with self._lock:
            self.running = True
            try:
                settings = await get_all_settings()
                channels = await self._load_channel_with_categories(channel_id)
                if not channels:
                    return {"status": "error", "error": "Channel not found"}
                res = await self._sync_single(channels[0], settings)
                notify_items = res.pop("notify_items", [])
                if notify_items:
                    await notify_new_posts(notify_items, settings)
                self.last_run_at = utc_now_iso()
                self.last_summary = {"channels": [res], "total_new": res.get("new_posts", 0)}
                return res
            finally:
                self.running = False
                self.current_channel = ""

    async def sync_all(self, *, force: bool = False) -> dict[str, Any]:
        if self._lock.locked():
            return {"status": "already_running", "message": "同步正在進行中"}
        async with self._lock:
            self.running = True
            try:
                settings = await get_all_settings()
                channels = await self._load_channel_with_categories()
                now_utc = datetime.now(timezone.utc)
                targets = channels if force else [ch for ch in channels if self._is_channel_due(ch, settings, now_utc)]

                summaries: list[dict[str, Any]] = []
                all_notify: list[dict[str, Any]] = []
                for ch in targets:
                    res = await self._sync_single(ch, settings)
                    all_notify.extend(res.pop("notify_items", []))
                    summaries.append(res)

                if all_notify:
                    await notify_new_posts(all_notify, settings)

                total_new = sum(s.get("new_posts", 0) for s in summaries)
                ok_count = sum(1 for s in summaries if s.get("status") == "ok")
                degraded_count = sum(1 for s in summaries if s.get("status") == "degraded")
                error_count = sum(1 for s in summaries if s.get("status") == "error")

                self.last_run_at = utc_now_iso()
                self.last_summary = {
                    "synced_channels": len(summaries),
                    "ok": ok_count,
                    "degraded": degraded_count,
                    "error": error_count,
                    "total_new": total_new,
                    "channels": summaries,
                }
                return self.last_summary
            finally:
                self.running = False
                self.current_channel = ""


sync_engine = SyncEngine()
