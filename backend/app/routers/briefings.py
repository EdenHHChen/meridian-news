from __future__ import annotations

import json
from typing import Literal

from fastapi import APIRouter, Query

from app.db import get_all_settings, get_db
from app.models import BriefingGenerateRequest, BriefingOut, StoryCluster
from app.services.ai_service import generate_briefing_from_db

router = APIRouter(prefix="/api/briefings", tags=["briefings"])


@router.get("/latest", response_model=BriefingOut | None)
async def get_latest_briefing(
    scope_category: str = Query(default="all"),
    time_window: Literal["24h", "3d", "7d"] = Query(default="24h"),
) -> BriefingOut | None:
    conn = await get_db()
    try:
        cur = await conn.execute(
            """
            SELECT * FROM briefings
            WHERE scope_category = ? AND time_window = ?
            ORDER BY id DESC LIMIT 1
            """,
            (scope_category, time_window),
        )
        row = await cur.fetchone()
        if not row:
            return None
        try:
            clusters = [StoryCluster(**c) for c in json.loads(row["clusters_json"] or "[]")]
        except Exception:
            clusters = []
        try:
            vip_watch = json.loads(row["vip_watch_json"] or "[]")
        except Exception:
            vip_watch = []
        return BriefingOut(
            id=int(row["id"]),
            scope_category=str(row["scope_category"]),
            time_window=str(row["time_window"]),
            mode=str(row["mode"]),
            provider=str(row["provider"]),
            summary_markdown=str(row["summary_markdown"]),
            clusters=clusters,
            vip_watch=vip_watch,
            created_at=str(row["created_at"]),
        )
    finally:
        await conn.close()


@router.post("/generate", response_model=BriefingOut)
async def generate_briefing(req: BriefingGenerateRequest) -> BriefingOut:
    settings = await get_all_settings()
    data = await generate_briefing_from_db(
        scope_category=req.scope_category,
        time_window=req.time_window,
        settings=settings,
    )
    return BriefingOut(**data)
