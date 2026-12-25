from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.services.interest_engine import (
    dismiss_topic,
    get_active_topics,
    record_post_click,
    sync_auto_tracked_topics,
)

router = APIRouter(prefix="/api", tags=["interests"])


@router.get("/interests")
async def list_interests(category: str | None = Query(default=None)) -> list[dict[str, Any]]:
    return await get_active_topics(category_slug=category, limit=10)


@router.post("/posts/{post_id}/click")
async def click_post(post_id: int) -> dict[str, Any]:
    res = await record_post_click(post_id)
    if not res["recorded"]:
        raise HTTPException(status_code=404, detail="找不到該貼文")
    return res


@router.delete("/interests/{topic}")
async def remove_interest(topic: str) -> dict[str, str]:
    ok = await dismiss_topic(topic)
    if not ok:
        raise HTTPException(status_code=404, detail="找不到該關注議題")
    return {"dismissed": topic}


@router.post("/interests/sync")
async def trigger_interest_sync() -> dict[str, Any]:
    return await sync_auto_tracked_topics(force=True)
