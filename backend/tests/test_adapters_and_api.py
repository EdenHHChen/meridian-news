from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app import db as db_module
from app.adapters.base import NormalizedPost
from app.adapters.rss_adapter import normalize_feed_url, parse_rss_xml
from app.adapters.truth_social_adapter import TruthSocialAdapter
from app.adapters.x_adapter import XAdapter


def test_substack_url_normalization():
    assert normalize_feed_url("https://example.substack.com") == "https://example.substack.com/feed"
    assert normalize_feed_url("https://example.substack.com/") == "https://example.substack.com/feed"
    assert normalize_feed_url("https://example.substack.com/feed") == "https://example.substack.com/feed"
    assert normalize_feed_url("https://feeds.bbci.co.uk/news/world/rss.xml") == "https://feeds.bbci.co.uk/news/world/rss.xml"


def test_parse_rss_xml_extracts_media_and_text():
    sample_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">
      <channel>
        <title>Test Feed</title>
        <item>
          <guid>item-1</guid>
          <title>F1 Grand Prix Qualifying Results</title>
          <link>https://example.com/f1-1</link>
          <description><![CDATA[<p>Max took pole position with a stunning lap.</p><img src="https://example.com/img1.jpg"/>]]></description>
          <pubDate>Fri, 25 Dec 2026 06:00:00 GMT</pubDate>
        </item>
      </channel>
    </rss>
    """
    items = parse_rss_xml(sample_xml, default_author="Motorsport F1", default_handle="motorsport.com")
    assert len(items) == 1
    assert items[0].external_id == "item-1"
    assert "Max took pole position" in items[0].content_text
    assert "https://example.com/img1.jpg" in items[0].media_urls
    assert items[0].published_at == "2026-12-25T06:00:00Z"


@pytest.mark.asyncio
async def test_x_adapter_falls_back_to_google_news_when_mirrors_fail():
    adapter = XAdapter()
    fake_post = NormalizedPost(
        external_id="g1",
        url="https://news.google.com/articles/1",
        author_name="Reuters",
        author_handle="@elonmusk",
        title="Elon Musk posts about SpaceX launch - Reuters",
        content_text="Coverage of latest post.",
        published_at="2026-12-25T07:00:00Z",
        is_fallback_coverage=True,
    )

    async def fake_fetch_rss(url, **kwargs):
        if "news.google.com" in url:
            return [fake_post], "<rss/>"
        raise RuntimeError("Mirror rate limited")

    with patch("app.adapters.x_adapter.fetch_rss_url", side_effect=fake_fetch_rss):
        with patch("app.adapters.x_adapter.httpx.AsyncClient") as mock_client:
            mock_inst = AsyncMock()
            mock_resp = AsyncMock()
            mock_resp.status_code = 429
            mock_resp.text = ""
            mock_inst.get.return_value = mock_resp
            mock_client.return_value.__aenter__.return_value = mock_inst

            res = await adapter.fetch(
                {"name": "Elon Musk", "handle_or_url": "@elonmusk", "fallback_google_news": True},
                {"free_x_mirrors": ["https://dead.mirror/{handle}/rss"], "x_google_news_fallback": True},
            )
            assert res.status == "degraded"
            assert res.provider_used == "google_news_fallback"
            assert len(res.items) == 1
            assert res.items[0].is_fallback_coverage is True


@pytest.mark.asyncio
async def test_truth_social_adapter_uses_trumpstruth():
    adapter = TruthSocialAdapter()
    fake_post = NormalizedPost(
        external_id="t1",
        url="https://truthsocial.com/@realDonaldTrump/posts/1",
        author_name="Donald Trump",
        author_handle="@realDonaldTrump",
        title="",
        content_text="Great news for American manufacturing!",
        published_at="2026-12-25T07:00:00Z",
    )
    with patch("app.adapters.truth_social_adapter.fetch_rss_url", return_value=([fake_post], "<rss/>")) as mocked:
        res = await adapter.fetch(
            {"name": "Donald Trump", "handle_or_url": "realDonaldTrump", "fallback_google_news": True},
            {},
        )
        assert res.status == "ok"
        assert res.provider_used == "trumpstruth.org"
        assert len(res.items) == 1
        assert "trumpstruth.org/feed" in mocked.call_args.args[0]


@pytest.mark.asyncio
async def test_fastapi_crud_fts_bookmarks_and_masked_settings(tmp_path, monkeypatch):
    test_db = tmp_path / "test_world_pulse.db"
    monkeypatch.setattr(db_module, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db_module, "DB_PATH", test_db)

    await db_module.init_db()
    seeded = await db_module.seed_default_data()
    assert seeded >= 15

    # Insert sample post directly to verify FTS5 search with punctuation
    conn = await db_module.get_db()
    try:
        cur = await conn.execute("SELECT id FROM channels WHERE name = 'Motorsport.com F1'")
        ch_id = int((await cur.fetchone())["id"])
        pcur = await conn.execute(
            """
            INSERT INTO posts (channel_id, external_id, url, author_name, author_handle, title, content_text, content_zh, translation_status, published_at, fetched_at, noise_flag)
            VALUES (?, 'f1-test', 'https://example.com/f1', 'Motorsport', 'motorsport.com', 'F-1 Qualifying Recap', 'Ferrari leads F-1 testing in Bahrain while @elonmusk watches.', '法拉利在巴林 F-1 測試領先。', 'done', '2026-12-25T08:00:00Z', '2026-12-25T08:01:00Z', 'none')
            """,
            (ch_id,),
        )
        pid = int(pcur.lastrowid)
        await conn.execute("INSERT INTO post_categories (post_id, category_slug) VALUES (?, 'sports')", (pid,))
        await conn.commit()
    finally:
        await conn.close()

    from app.main import app

    client = TestClient(app)

    assert client.get("/api/health").json() == {"status": "ok"}

    # Confirm required seed channels exist
    ch_names = {c["name"] for c in client.get("/api/channels").json()}
    for required in ("Donald Trump", "Elon Musk", "Fox News Politics", "ESPN NFL", "Motorsport.com F1", "CPBL 中華職棒", "NPB 日本職棒"):
        assert required in ch_names

    # FTS5 punctuation-safe searches
    r1 = client.get("/api/feed", params={"q": "F-1"})
    assert r1.status_code == 200
    assert r1.json()["total"] == 1

    r2 = client.get("/api/feed", params={"q": "@elonmusk"})
    assert r2.status_code == 200
    assert r2.json()["total"] == 1

    # CJK search
    r3 = client.get("/api/feed", params={"q": "法拉利"})
    assert r3.status_code == 200
    assert r3.json()["total"] == 1

    # Bookmark + note
    patched = client.patch(f"/api/posts/{pid}", json={"is_bookmarked": True, "bookmark_note": "關注巴林圈速"}).json()
    assert patched["is_bookmarked"] is True
    assert patched["bookmark_note"] == "關注巴林圈速"

    # Settings masking: save a key, verify it's masked and not overwritten by masked echo
    s1 = client.put("/api/settings", json={"ai_provider": "gemini", "gemini_api_key": "AIzaSyTestSecretKey1234"}).json()
    assert s1["gemini_api_key_set"] is True
    assert "SecretKey" not in s1["gemini_api_key_masked"]
    s2 = client.put("/api/settings", json={"gemini_api_key": s1["gemini_api_key_masked"]}).json()
    assert s2["gemini_api_key_set"] is True
    raw_after = await db_module.get_all_settings()
    assert raw_after["gemini_api_key"] == "AIzaSyTestSecretKey1234"

    # Custom category create & delete; system category protected
    assert client.delete("/api/categories/politics").status_code == 400
    assert client.post("/api/categories", json={"slug": "tech", "name": "科技", "color": "cyan"}).status_code == 201
    assert client.delete("/api/categories/tech").status_code == 200
