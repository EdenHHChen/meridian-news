from __future__ import annotations

import asyncio
import logging
import sys
from datetime import datetime
from typing import Any

from app.config import TAIPEI_TZ

logger = logging.getLogger(__name__)


def _parse_hhmm(val: str, fallback: int) -> int:
    try:
        parts = str(val).strip().split(":")
        h, m = int(parts[0]), int(parts[1])
        if 0 <= h <= 23 and 0 <= m <= 59:
            return h * 60 + m
    except Exception:
        pass
    return fallback


def is_quiet_hours(now_local: datetime, enabled: bool, start_hhmm: str, end_hhmm: str) -> bool:
    """Check if `now_local` falls inside [start_hhmm, end_hhmm). Supports midnight wrap-around."""
    if not enabled:
        return False
    cur_min = now_local.hour * 60 + now_local.minute
    start_min = _parse_hhmm(start_hhmm, 23 * 60)
    end_min = _parse_hhmm(end_hhmm, 8 * 60)
    if start_min == end_min:
        return False
    if start_min < end_min:
        return start_min <= cur_min < end_min
    # Crosses midnight, e.g., 23:00 -> 08:00
    return cur_min >= start_min or cur_min < end_min


def build_osascript_args(title: str, subtitle: str, body: str) -> list[str]:
    """Build safe parameterized osascript argv list (no string interpolation into AppleScript)."""
    clean_body = (body or "").replace("\r", " ").replace("\n", " ").strip()[:180]
    clean_title = (title or "WorldPulse Hub").replace("\r", " ").replace("\n", " ").strip()[:80]
    clean_subtitle = (subtitle or "").replace("\r", " ").replace("\n", " ").strip()[:80]
    return [
        "osascript",
        "-e",
        "on run argv",
        "-e",
        "display notification (item 1 of argv) with title (item 2 of argv) subtitle (item 3 of argv)",
        "-e",
        "end run",
        "--",
        clean_body,
        clean_title,
        clean_subtitle,
    ]


async def send_macos_notification(title: str, subtitle: str, body: str) -> bool:
    if sys.platform != "darwin":
        logger.info("Skipping macOS notification on non-darwin platform: %s - %s", title, body)
        return False
    cmd = build_osascript_args(title, subtitle, body)
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await asyncio.wait_for(proc.communicate(), timeout=8.0)
        if proc.returncode != 0:
            logger.warning("osascript notification failed: %s", stderr.decode("utf-8", errors="ignore"))
            return False
        return True
    except Exception as exc:
        logger.warning("Failed to send macOS notification: %s", exc)
        return False


def summarize_notification_batch(items: list[dict[str, Any]]) -> tuple[str, str, str] | None:
    if not items:
        return None
    if len(items) == 1:
        it = items[0]
        kind = "VIP 更新" if it.get("channel_is_vip") else "高亮關鍵字"
        title = f"WorldPulse · {kind}"
        subtitle = str(it.get("channel_name") or "")
        body = str(it.get("content_zh") or it.get("title") or it.get("content_text") or "")
        return title, subtitle, body

    names: list[str] = []
    for it in items:
        nm = str(it.get("channel_name") or "").strip()
        if nm and nm not in names:
            names.append(nm)
    has_vip = any(it.get("channel_is_vip") for it in items)
    title = "WorldPulse · VIP 新動態" if has_vip else "WorldPulse · 高亮情報"
    head_names = "、".join(names[:3])
    if len(names) > 3:
        head_names += " 等"
    subtitle = f"{head_names}（共 {len(items)} 則）"
    first = items[0]
    body = str(first.get("content_zh") or first.get("title") or first.get("content_text") or "")
    return title, subtitle, body


async def notify_new_posts(
    new_posts: list[dict[str, Any]],
    settings: dict[str, Any],
    *,
    now_local: datetime | None = None,
) -> bool:
    if not settings.get("notifications_enabled", True):
        return False
    now_dt = now_local or datetime.now(TAIPEI_TZ)
    if is_quiet_hours(
        now_dt,
        bool(settings.get("quiet_hours_enabled", True)),
        str(settings.get("quiet_start") or "23:00"),
        str(settings.get("quiet_end") or "08:00"),
    ):
        logger.info("Notifications suppressed due to quiet hours.")
        return False

    notify_vip = bool(settings.get("notify_vip", True))
    notify_highlights = bool(settings.get("notify_highlights", True))
    eligible: list[dict[str, Any]] = []
    for p in new_posts:
        if p.get("noise_flag") != "none":
            continue
        if not p.get("channel_notify_on_new", True):
            continue
        is_vip_hit = notify_vip and bool(p.get("channel_is_vip"))
        is_hl_hit = notify_highlights and bool(p.get("matched_highlights"))
        if is_vip_hit or is_hl_hit:
            eligible.append(p)

    payload = summarize_notification_batch(eligible)
    if not payload:
        return False
    return await send_macos_notification(*payload)
