from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.db import get_all_settings, save_settings
from app.models import SettingsOut, SettingsUpdateRequest
from app.services.notifier import send_macos_notification

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:4]}{'*' * (len(key) - 8)}{key[-4:]}"


def _format_settings_out(raw: dict[str, Any]) -> SettingsOut:
    gkey = str(raw.get("gemini_api_key") or "")
    return SettingsOut(
        free_x_mirrors=[str(x).strip() for x in (raw.get("free_x_mirrors") or []) if str(x).strip()],
        x_google_news_fallback=bool(raw.get("x_google_news_fallback", True)),
        auto_translate_enabled=bool(raw.get("auto_translate_enabled", True)),
        reading_mode=raw.get("reading_mode") if raw.get("reading_mode") in ("bilingual", "zh_first", "original_first") else "bilingual",
        ai_provider="gemini" if raw.get("ai_provider") == "gemini" else "none",
        gemini_api_key_set=bool(gkey),
        gemini_api_key_masked=_mask_key(gkey),
        gemini_model=str(raw.get("gemini_model") or "gemini-2.5-flash"),
        auto_sync_enabled=bool(raw.get("auto_sync_enabled", True)),
        vip_sync_interval_minutes=int(raw.get("vip_sync_interval_minutes", 15)),
        normal_sync_interval_minutes=int(raw.get("normal_sync_interval_minutes", 45)),
        highlight_keywords=[str(x).strip() for x in (raw.get("highlight_keywords") or []) if str(x).strip()],
        mute_keywords=[str(x).strip() for x in (raw.get("mute_keywords") or []) if str(x).strip()],
        notifications_enabled=bool(raw.get("notifications_enabled", True)),
        notify_vip=bool(raw.get("notify_vip", True)),
        notify_highlights=bool(raw.get("notify_highlights", True)),
        quiet_hours_enabled=bool(raw.get("quiet_hours_enabled", True)),
        quiet_start=str(raw.get("quiet_start") or "23:00"),
        quiet_end=str(raw.get("quiet_end") or "08:00"),
    )


@router.get("", response_model=SettingsOut)
async def get_settings() -> SettingsOut:
    return _format_settings_out(await get_all_settings())


@router.put("", response_model=SettingsOut)
async def update_settings(req: SettingsUpdateRequest) -> SettingsOut:
    updates: dict[str, Any] = {}
    data = req.model_dump(exclude_unset=True)

    for k, v in data.items():
        if v is None:
            continue
        if k == "gemini_api_key":
            # Avoid overwriting existing secret with a masked string echoed from UI
            if isinstance(v, str) and "*" in v and len(v) >= 6:
                continue
            updates[k] = str(v).strip()
        elif k in ("free_x_mirrors", "highlight_keywords", "mute_keywords"):
            cleaned = [str(x).strip() for x in v if str(x).strip()]
            updates[k] = list(dict.fromkeys(cleaned))
        elif k == "vip_sync_interval_minutes":
            updates[k] = max(5, min(1440, int(v)))
        elif k == "normal_sync_interval_minutes":
            updates[k] = max(5, min(1440, int(v)))
        else:
            updates[k] = v

    saved = await save_settings(updates)
    return _format_settings_out(saved)


@router.post("/test-notification")
async def test_notification() -> dict[str, Any]:
    ok = await send_macos_notification(
        title="MERIDIAN · 子午線日報",
        subtitle="macOS 桌面通知正常運作",
        body="當 VIP 頻道發文或命中重點關鍵字時（且不在靜音時段），你會收到類似的提醒。",
    )
    return {"ok": ok}
