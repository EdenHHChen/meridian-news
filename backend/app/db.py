from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import aiosqlite

from app.config import DATA_DIR, DB_PATH

DEFAULT_CATEGORIES: list[dict[str, Any]] = [
    {"slug": "politics", "name": "國際政治", "icon": "Landmark", "color": "rose", "sort_order": 1, "is_system": 1},
    {"slug": "tech_markets", "name": "科技與股市", "icon": "Cpu", "color": "amber", "sort_order": 2, "is_system": 1},
    {"slug": "economy", "name": "經濟", "icon": "TrendingUp", "color": "emerald", "sort_order": 3, "is_system": 1},
    {"slug": "sports", "name": "體育", "icon": "Trophy", "color": "sky", "sort_order": 4, "is_system": 1},
    {"slug": "entertainment", "name": "娛樂", "icon": "Film", "color": "violet", "sort_order": 5, "is_system": 1},
]

DEFAULT_SETTINGS: dict[str, Any] = {
    "free_x_mirrors": [
        "https://bird.makeup/users/{handle}.rss",
        "https://nitter.poast.org/{handle}/rss",
        "https://nitter.privacydev.net/{handle}/rss",
        "https://rsshub.app/twitter/user/{handle}",
    ],
    "x_google_news_fallback": True,
    "auto_translate_enabled": True,
    "reading_mode": "bilingual",  # bilingual | zh_first | original_first
    "ai_provider": "none",  # none | gemini
    "gemini_api_key": "",
    "gemini_model": "gemini-2.5-flash",
    "auto_sync_enabled": True,
    "vip_sync_interval_minutes": 10,
    "normal_sync_interval_minutes": 20,
    "highlight_keywords": [
        "tariff",
        "Fed",
        "TSMC",
        "Taiwan",
        "AI",
        "rate cut",
        "SpaceX",
        "NFL",
        "F1",
        "CPBL",
        "NPB",
        "中華職棒",
        "大谷",
    ],
    "mute_keywords": [],
    "notifications_enabled": True,
    "notify_vip": True,
    "notify_highlights": True,
    "quiet_hours_enabled": True,
    "quiet_start": "23:00",
    "quiet_end": "08:00",
}

DEFAULT_SEED_CHANNELS: list[dict[str, Any]] = [
    {
        "name": "Donald Trump",
        "platform": "truth_social",
        "handle_or_url": "realDonaldTrump",
        "is_vip": 1,
        "sync_interval_minutes": 10,
        "categories": ["politics", "economy"],
    },
    {
        "name": "Elon Musk",
        "platform": "x",
        "handle_or_url": "elonmusk",
        "is_vip": 1,
        "categories": ["politics", "economy", "tech_markets"],
    },
    {
        "name": "Fox News Politics",
        "platform": "rss",
        "handle_or_url": "https://moxie.foxnews.com/google-publisher/politics.xml",
        "is_vip": 0,
        "categories": ["politics"],
    },
    {
        "name": "BBC World News",
        "platform": "rss",
        "handle_or_url": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "is_vip": 0,
        "categories": ["politics"],
    },
    {
        "name": "Reuters World & Geopolitics",
        "platform": "rss",
        "handle_or_url": "https://news.google.com/rss/search?q=site:reuters.com+when:1d&hl=en-US&gl=US&ceid=US:en",
        "is_vip": 0,
        "sync_interval_minutes": 10,
        "categories": ["politics"],
    },
    {
        "name": "Google News 全球頭條 (EN)",
        "platform": "rss",
        "handle_or_url": "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-US&gl=US&ceid=US:en",
        "is_vip": 0,
        "sync_interval_minutes": 10,
        "categories": ["politics"],
    },
    {
        "name": "Google News 國際頭條 (繁中)",
        "platform": "rss",
        "handle_or_url": "https://news.google.com/rss/headlines/section/topic/WORLD?hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
        "is_vip": 0,
        "sync_interval_minutes": 10,
        "categories": ["politics"],
    },
    {
        "name": "Fox News World",
        "platform": "rss",
        "handle_or_url": "https://moxie.foxnews.com/google-publisher/world.xml",
        "is_vip": 0,
        "sync_interval_minutes": 10,
        "categories": ["politics"],
    },
    {
        "name": "The Guardian World",
        "platform": "rss",
        "handle_or_url": "https://www.theguardian.com/world/rss",
        "is_vip": 0,
        "sync_interval_minutes": 15,
        "categories": ["politics"],
    },
    {
        "name": "Al Jazeera",
        "platform": "rss",
        "handle_or_url": "https://www.aljazeera.com/xml/rss/all.xml",
        "is_vip": 0,
        "sync_interval_minutes": 15,
        "categories": ["politics"],
    },
    {
        "name": "CNBC Economy & Markets",
        "platform": "rss",
        "handle_or_url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258",
        "is_vip": 0,
        "categories": ["economy"],
    },
    {
        "name": "WSJ Markets",
        "platform": "rss",
        "handle_or_url": "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain",
        "is_vip": 0,
        "categories": ["economy", "tech_markets"],
    },
    {
        "name": "Jensen Huang",
        "platform": "x",
        "handle_or_url": "JensenHuang",
        "is_vip": 0,
        "sync_interval_minutes": 15,
        "categories": ["tech_markets"],
    },
    {
        "name": "Mark Zuckerberg",
        "platform": "x",
        "handle_or_url": "finkd",
        "is_vip": 0,
        "sync_interval_minutes": 20,
        "categories": ["tech_markets"],
    },
    {
        "name": "Sergey Brin (媒體動態)",
        "platform": "rss",
        "handle_or_url": "https://news.google.com/rss/search?q=%22Sergey+Brin%22+when:30d&hl=en-US&gl=US&ceid=US:en",
        "is_vip": 0,
        "sync_interval_minutes": 30,
        "categories": ["tech_markets"],
    },
    {
        "name": "Jeff Bezos",
        "platform": "x",
        "handle_or_url": "JeffBezos",
        "is_vip": 0,
        "sync_interval_minutes": 20,
        "categories": ["tech_markets"],
    },
    {
        "name": "Gavin Baker",
        "platform": "x",
        "handle_or_url": "GavinSBaker",
        "is_vip": 0,
        "sync_interval_minutes": 15,
        "categories": ["tech_markets"],
    },
    {
        "name": "Mark Minervini",
        "platform": "x",
        "handle_or_url": "markminervini",
        "is_vip": 0,
        "sync_interval_minutes": 15,
        "categories": ["tech_markets"],
    },
    {
        "name": "SemiAnalysis",
        "platform": "rss",
        "handle_or_url": "https://www.semianalysis.com/feed",
        "is_vip": 0,
        "sync_interval_minutes": 20,
        "categories": ["tech_markets"],
    },
    {
        "name": "The Information",
        "platform": "rss",
        "handle_or_url": "https://www.theinformation.com/feed",
        "is_vip": 0,
        "sync_interval_minutes": 15,
        "categories": ["tech_markets"],
    },
    {
        "name": "TechCrunch",
        "platform": "rss",
        "handle_or_url": "https://techcrunch.com/feed/",
        "is_vip": 0,
        "sync_interval_minutes": 20,
        "categories": ["tech_markets"],
    },
    {
        "name": "The Verge",
        "platform": "rss",
        "handle_or_url": "https://www.theverge.com/rss/index.xml",
        "is_vip": 0,
        "sync_interval_minutes": 20,
        "categories": ["tech_markets"],
    },
    {
        "name": "CNBC Technology",
        "platform": "rss",
        "handle_or_url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=19854910",
        "is_vip": 0,
        "sync_interval_minutes": 15,
        "categories": ["tech_markets"],
    },
    {
        "name": "MarketWatch Top Stories",
        "platform": "rss",
        "handle_or_url": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
        "is_vip": 0,
        "sync_interval_minutes": 15,
        "categories": ["tech_markets"],
    },
    {
        "name": "半導體與 AI 即時頭條",
        "platform": "rss",
        "handle_or_url": "https://news.google.com/rss/search?q=(NVIDIA+OR+TSMC+OR+semiconductor+OR+%22AI+chips%22)+when:2d&hl=en-US&gl=US&ceid=US:en",
        "is_vip": 0,
        "sync_interval_minutes": 15,
        "categories": ["tech_markets"],
    },
    {
        "name": "Nick Timiraos (Fed 傳聲筒)",
        "platform": "x",
        "handle_or_url": "NickTimiraos",
        "is_vip": 0,
        "categories": ["economy"],
    },
    {
        "name": "ESPN NFL",
        "platform": "rss",
        "handle_or_url": "https://www.espn.com/espn/rss/nfl/news",
        "is_vip": 0,
        "categories": ["sports"],
    },
    {
        "name": "Adam Schefter (NFL 爆料)",
        "platform": "x",
        "handle_or_url": "AdamSchefter",
        "is_vip": 0,
        "categories": ["sports"],
    },
    {
        "name": "Motorsport.com F1",
        "platform": "rss",
        "handle_or_url": "https://www.motorsport.com/rss/f1/news/",
        "is_vip": 0,
        "categories": ["sports"],
    },
    {
        "name": "CPBL 中華職棒",
        "platform": "rss",
        "handle_or_url": "https://news.google.com/rss/search?q=%E4%B8%AD%E8%8F%AF%E8%81%B7%E6%A3%92+OR+CPBL&hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
        "is_vip": 0,
        "categories": ["sports"],
    },
    {
        "name": "NPB 日本職棒",
        "platform": "rss",
        "handle_or_url": "https://news.google.com/rss/search?q=NPB+OR+%E6%97%A5%E6%9C%AC%E8%81%B7%E6%A3%92&hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
        "is_vip": 0,
        "categories": ["sports"],
    },
    {
        "name": "NPB 日職新聞原汁源 (FreeFielder)",
        "platform": "rss",
        "handle_or_url": "https://freefielder.jp/npbnews/feed/rss.xml",
        "is_vip": 0,
        "categories": ["sports"],
    },
    {
        "name": "ESPN Top Headlines",
        "platform": "rss",
        "handle_or_url": "https://www.espn.com/espn/rss/news",
        "is_vip": 0,
        "categories": ["sports"],
    },
    {
        "name": "Shams Charania (NBA 爆料)",
        "platform": "x",
        "handle_or_url": "ShamsCharania",
        "is_vip": 0,
        "categories": ["sports"],
    },
    {
        "name": "Variety",
        "platform": "rss",
        "handle_or_url": "https://variety.com/feed/",
        "is_vip": 0,
        "categories": ["entertainment"],
    },
    {
        "name": "The Hollywood Reporter",
        "platform": "rss",
        "handle_or_url": "https://www.hollywoodreporter.com/feed/",
        "is_vip": 0,
        "categories": ["entertainment"],
    },
    {
        "name": "IGN Entertainment",
        "platform": "rss",
        "handle_or_url": "https://feeds.feedburner.com/ign/news",
        "is_vip": 0,
        "categories": ["entertainment"],
    },
]

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS categories (
    slug TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    icon TEXT NOT NULL DEFAULT 'Tag',
    color TEXT NOT NULL DEFAULT 'slate',
    sort_order INTEGER NOT NULL DEFAULT 100,
    is_system INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    platform TEXT NOT NULL,
    handle_or_url TEXT NOT NULL,
    custom_feed_url TEXT NOT NULL DEFAULT '',
    avatar_url TEXT NOT NULL DEFAULT '',
    is_vip INTEGER NOT NULL DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1,
    notify_on_new INTEGER NOT NULL DEFAULT 1,
    include_replies INTEGER NOT NULL DEFAULT 0,
    include_reposts INTEGER NOT NULL DEFAULT 0,
    include_short_posts INTEGER NOT NULL DEFAULT 0,
    fallback_google_news INTEGER NOT NULL DEFAULT 1,
    sync_interval_minutes INTEGER NULL,
    last_sync_at TEXT NULL,
    last_status TEXT NOT NULL DEFAULT 'never',
    last_provider TEXT NOT NULL DEFAULT '',
    last_error TEXT NOT NULL DEFAULT '',
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS channel_categories (
    channel_id INTEGER NOT NULL,
    category_slug TEXT NOT NULL,
    PRIMARY KEY (channel_id, category_slug),
    FOREIGN KEY (channel_id) REFERENCES channels(id) ON DELETE CASCADE,
    FOREIGN KEY (category_slug) REFERENCES categories(slug) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,
    external_id TEXT NOT NULL,
    url TEXT NOT NULL,
    author_name TEXT NOT NULL DEFAULT '',
    author_handle TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL DEFAULT '',
    content_text TEXT NOT NULL DEFAULT '',
    content_zh TEXT NOT NULL DEFAULT '',
    translation_status TEXT NOT NULL DEFAULT 'pending',
    media_urls_json TEXT NOT NULL DEFAULT '[]',
    published_at TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    is_reply INTEGER NOT NULL DEFAULT 0,
    is_repost INTEGER NOT NULL DEFAULT 0,
    is_quote INTEGER NOT NULL DEFAULT 0,
    is_fallback_coverage INTEGER NOT NULL DEFAULT 0,
    like_count INTEGER NULL,
    repost_count INTEGER NULL,
    reply_count INTEGER NULL,
    noise_flag TEXT NOT NULL DEFAULT 'none',
    noise_reason TEXT NOT NULL DEFAULT '',
    matched_highlights_json TEXT NOT NULL DEFAULT '[]',
    is_read INTEGER NOT NULL DEFAULT 0,
    is_bookmarked INTEGER NOT NULL DEFAULT 0,
    bookmark_note TEXT NOT NULL DEFAULT '',
    ai_insight_zh TEXT NOT NULL DEFAULT '',
    UNIQUE(channel_id, external_id),
    FOREIGN KEY (channel_id) REFERENCES channels(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_posts_published_at ON posts(published_at DESC);
CREATE INDEX IF NOT EXISTS idx_posts_channel_id ON posts(channel_id);
CREATE INDEX IF NOT EXISTS idx_posts_noise_flag ON posts(noise_flag);
CREATE INDEX IF NOT EXISTS idx_posts_is_read ON posts(is_read);
CREATE INDEX IF NOT EXISTS idx_posts_is_bookmarked ON posts(is_bookmarked);

CREATE TABLE IF NOT EXISTS post_categories (
    post_id INTEGER NOT NULL,
    category_slug TEXT NOT NULL,
    PRIMARY KEY (post_id, category_slug),
    FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
    FOREIGN KEY (category_slug) REFERENCES categories(slug) ON DELETE CASCADE
);

CREATE VIRTUAL TABLE IF NOT EXISTS posts_fts USING fts5(
    title,
    content_text,
    content_zh,
    author_name,
    bookmark_note,
    content='posts',
    content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS posts_ai AFTER INSERT ON posts BEGIN
    INSERT INTO posts_fts(rowid, title, content_text, content_zh, author_name, bookmark_note)
    VALUES (new.id, new.title, new.content_text, new.content_zh, new.author_name, new.bookmark_note);
END;

CREATE TRIGGER IF NOT EXISTS posts_ad AFTER DELETE ON posts BEGIN
    INSERT INTO posts_fts(posts_fts, rowid, title, content_text, content_zh, author_name, bookmark_note)
    VALUES ('delete', old.id, old.title, old.content_text, old.content_zh, old.author_name, old.bookmark_note);
END;

CREATE TRIGGER IF NOT EXISTS posts_au AFTER UPDATE OF title, content_text, content_zh, author_name, bookmark_note ON posts BEGIN
    INSERT INTO posts_fts(posts_fts, rowid, title, content_text, content_zh, author_name, bookmark_note)
    VALUES ('delete', old.id, old.title, old.content_text, old.content_zh, old.author_name, old.bookmark_note);
    INSERT INTO posts_fts(rowid, title, content_text, content_zh, author_name, bookmark_note)
    VALUES (new.id, new.title, new.content_text, new.content_zh, new.author_name, new.bookmark_note);
END;

CREATE TABLE IF NOT EXISTS briefings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scope_category TEXT NOT NULL,
    time_window TEXT NOT NULL,
    mode TEXT NOT NULL,
    summary_markdown TEXT NOT NULL,
    clusters_json TEXT NOT NULL DEFAULT '[]',
    vip_watch_json TEXT NOT NULL DEFAULT '[]',
    provider TEXT NOT NULL DEFAULT 'rule',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS interest_topics (
    topic TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    category_slug TEXT NOT NULL DEFAULT 'politics',
    click_count INTEGER NOT NULL DEFAULT 0,
    weight REAL NOT NULL DEFAULT 0.0,
    last_clicked_at TEXT NOT NULL,
    auto_tracked INTEGER NOT NULL DEFAULT 0,
    muted INTEGER NOT NULL DEFAULT 0,
    last_fetched_at TEXT NULL
);

CREATE TABLE IF NOT EXISTS interest_clicks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER NOT NULL,
    topic TEXT NOT NULL,
    clicked_at TEXT NOT NULL
);
"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


async def get_db() -> aiosqlite.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = await aiosqlite.connect(str(DB_PATH))
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA foreign_keys = ON;")
    await conn.execute("PRAGMA journal_mode = WAL;")
    await conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


async def init_db() -> None:
    conn = await get_db()
    try:
        await conn.executescript(SCHEMA_SQL)
        # Idempotent migrations for existing databases
        for col_name in ("like_count", "repost_count", "reply_count"):
            try:
                await conn.execute(f"ALTER TABLE posts ADD COLUMN {col_name} INTEGER NULL")
            except Exception:
                pass
        # Ensure default categories exist
        for cat in DEFAULT_CATEGORIES:
            await conn.execute(
                """
                INSERT OR IGNORE INTO categories (slug, name, icon, color, sort_order, is_system)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (cat["slug"], cat["name"], cat["icon"], cat["color"], cat["sort_order"], cat["is_system"]),
            )
        # Ensure default settings exist
        for key, value in DEFAULT_SETTINGS.items():
            await conn.execute(
                "INSERT OR IGNORE INTO settings (key, value_json) VALUES (?, ?)",
                (key, json.dumps(value, ensure_ascii=False)),
            )
        await conn.commit()
    finally:
        await conn.close()


async def seed_default_data() -> int:
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT COUNT(*) AS c FROM channels")
        row = await cur.fetchone()
        if row and int(row["c"]) > 0:
            return 0
        now = utc_now_iso()
        inserted = 0
        for ch in DEFAULT_SEED_CHANNELS:
            cur = await conn.execute(
                """
                INSERT INTO channels (
                    name, platform, handle_or_url, is_vip, enabled, notify_on_new,
                    include_replies, include_reposts, include_short_posts,
                    fallback_google_news, sync_interval_minutes, created_at
                ) VALUES (?, ?, ?, ?, 1, 1, 0, 0, 0, 1, ?, ?)
                """,
                (
                    ch["name"],
                    ch["platform"],
                    ch["handle_or_url"],
                    int(ch.get("is_vip", 0)),
                    ch.get("sync_interval_minutes"),
                    now,
                ),
            )
            channel_id = cur.lastrowid
            for slug in ch["categories"]:
                await conn.execute(
                    "INSERT OR IGNORE INTO channel_categories (channel_id, category_slug) VALUES (?, ?)",
                    (channel_id, slug),
                )
            inserted += 1
        await conn.commit()
        return inserted
    finally:
        await conn.close()


async def get_all_settings() -> dict[str, Any]:
    result = dict(DEFAULT_SETTINGS)
    conn = await get_db()
    try:
        cur = await conn.execute("SELECT key, value_json FROM settings")
        rows = await cur.fetchall()
        for row in rows:
            try:
                result[row["key"]] = json.loads(row["value_json"])
            except Exception:
                continue
        return result
    finally:
        await conn.close()


async def save_settings(updates: dict[str, Any]) -> dict[str, Any]:
    conn = await get_db()
    try:
        for key, value in updates.items():
            await conn.execute(
                """
                INSERT INTO settings (key, value_json) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                """,
                (key, json.dumps(value, ensure_ascii=False)),
            )
        await conn.commit()
    finally:
        await conn.close()
    return await get_all_settings()
