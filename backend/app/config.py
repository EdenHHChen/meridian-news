from __future__ import annotations

from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "world_pulse.db"
FRONTEND_DIST_DIR = BASE_DIR.parent / "frontend" / "dist"
TAIPEI_TZ = ZoneInfo("Asia/Taipei")

APP_TITLE = "MERIDIAN · 子午線日報"
APP_VERSION = "1.0.0"
DEFAULT_PORT = 8030

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

RSS_USER_AGENT = "WorldPulseHub/1.0 (+http://127.0.0.1:8030; personal RSS reader)"
