from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import APP_TITLE, APP_VERSION, FRONTEND_DIST_DIR
from app.db import get_all_settings, get_db, init_db, seed_default_data
from app.routers import briefings, channels, feed, interests, settings, sync
from app.services.interest_engine import sync_auto_tracked_topics
from app.services.sync_engine import sync_engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("world-pulse-hub")


async def _auto_sync_loop() -> None:
    await asyncio.sleep(3)
    try:
        conn = await get_db()
        cur = await conn.execute("SELECT COUNT(*) AS c FROM posts")
        cnt = int((await cur.fetchone())["c"])
        await conn.close()
        if cnt == 0:
            logger.info("Initial empty database detected — running startup catch-up sync...")
            await sync_engine.sync_all(force=True)
    except Exception as exc:
        logger.warning("Startup sync check failed: %s", exc)

    while True:
        try:
            await asyncio.sleep(60)
            cfg = await get_all_settings()
            if cfg.get("auto_sync_enabled", True) and not sync_engine.running:
                await sync_engine.sync_all(force=False)
                await sync_auto_tracked_topics(force=False)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.warning("Scheduled sync error: %s", exc)
            await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    seeded = await seed_default_data()
    if seeded:
        logger.info("Seeded %s default channels.", seeded)
    task = asyncio.create_task(_auto_sync_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(title=APP_TITLE, version=APP_VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def no_cache_api_and_html(request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/api/") or path == "/" or path.endswith(".html"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    return response


app.include_router(feed.router)
app.include_router(channels.router)
app.include_router(sync.router)
app.include_router(briefings.router)
app.include_router(interests.router)
app.include_router(settings.router)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            return {"detail": "Not Found"}
        candidate = FRONTEND_DIST_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
