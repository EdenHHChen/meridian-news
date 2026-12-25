from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.services.sync_engine import sync_engine

router = APIRouter(prefix="/api/sync", tags=["sync"])


@router.get("/status")
async def get_sync_status() -> dict[str, Any]:
    return sync_engine.status()


@router.post("")
async def trigger_sync(force: bool = Query(default=True)) -> dict[str, Any]:
    return await sync_engine.sync_all(force=force)


@router.post("/{channel_id}")
async def trigger_channel_sync(channel_id: int) -> dict[str, Any]:
    return await sync_engine.sync_channel(channel_id)
