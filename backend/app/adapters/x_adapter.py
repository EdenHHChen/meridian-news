from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

import httpx
from bs4 import BeautifulSoup
from dateutil import parser as date_parser

from app.adapters.base import BaseSourceAdapter, FetchResult, NormalizedPost
from app.adapters.registry import register_adapter
from app.adapters.rss_adapter import build_google_news_rss_url, fetch_rss_url
from app.config import USER_AGENT

logger = logging.getLogger(__name__)


def normalize_x_handle(raw: str) -> str:
    val = (raw or "").strip()
    val = re.sub(r"^https?://(?:www\.)?(?:x|twitter)\.com/@?", "", val, flags=re.I)
    val = val.strip("/").lstrip("@")
    return val.split("/")[0].split("?")[0]


def _parse_syndication_html(html_text: str, default_author: str, handle: str) -> list[NormalizedPost]:
    soup = BeautifulSoup(html_text, "html.parser")
    script = soup.find("script", id="__NEXT_DATA__")
    if not script or not script.string:
        return []
    data = json.loads(script.string)
    entries = (
        data.get("props", {})
        .get("pageProps", {})
        .get("timeline", {})
        .get("entries", [])
    )
    items: list[NormalizedPost] = []
    for entry in entries[:25]:
        if entry.get("type") != "tweet":
            continue
        tweet = entry.get("content", {}).get("tweet") or {}
        tweet_id = str(tweet.get("id_str") or "").strip()
        if not tweet_id:
            continue
        full_text = str(tweet.get("full_text") or tweet.get("text") or "").strip()
        user = tweet.get("user") or {}
        screen_name = str(user.get("screen_name") or handle).strip()
        author_name = str(user.get("name") or default_author or screen_name).strip()
        created_at = str(tweet.get("created_at") or "")
        try:
            dt = date_parser.parse(created_at)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            published_at = dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        except Exception:
            published_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

        media_urls: list[str] = []
        ext_media = tweet.get("extended_entities", {}).get("media") or tweet.get("entities", {}).get("media") or []
        for m in ext_media:
            u = str(m.get("media_url_https") or m.get("media_url") or "").strip()
            if u and u not in media_urls:
                media_urls.append(u)

        is_repost = bool(tweet.get("retweeted_status")) or full_text.startswith("RT @")
        is_reply = bool(tweet.get("in_reply_to_status_id_str")) or (full_text.startswith("@") and not is_repost)
        is_quote = bool(tweet.get("is_quote_status") or tweet.get("quoted_status"))

        def _safe_int(val: Any) -> int | None:
            if val is None or isinstance(val, bool):
                return None
            try:
                n = int(val)
                return n if n >= 0 else None
            except Exception:
                return None

        like_count = _safe_int(tweet.get("favorite_count"))
        repost_count = _safe_int(tweet.get("retweet_count"))
        reply_count = _safe_int(tweet.get("reply_count"))
        if reply_count is None:
            reply_count = _safe_int(tweet.get("conversation_count"))

        items.append(
            NormalizedPost(
                external_id=tweet_id,
                url=f"https://x.com/{screen_name}/status/{tweet_id}",
                author_name=author_name,
                author_handle=f"@{screen_name}",
                title="",
                content_text=full_text,
                media_urls=media_urls[:4],
                published_at=published_at,
                is_reply=is_reply,
                is_repost=is_repost,
                is_quote=is_quote,
                is_fallback_coverage=False,
                like_count=like_count,
                repost_count=repost_count,
                reply_count=reply_count,
            )
        )
    return items


@register_adapter
class XAdapter(BaseSourceAdapter):
    platform = "x"
    display_name = "X (Twitter)"
    description = "100% 免費四層備援：自訂免費 RSS Bridge → 公開鏡像輪詢 → 公開嵌入頁探測 → Google News 間接報導備援。"
    input_label = "X 帳號 Handle"
    input_placeholder = "elonmusk"
    input_help = "輸入帳號名稱（不需 @）。若免費公開鏡像限流，可自動降級為 Google News 報導備援或貼上自架免費 RSS Bridge。"
    supports_custom_feed = True

    async def fetch(self, channel: dict[str, Any], settings: dict[str, Any]) -> FetchResult:
        handle = normalize_x_handle(channel.get("handle_or_url") or "")
        name = (channel.get("name") or handle).strip()
        custom_feed = (channel.get("custom_feed_url") or "").strip()
        mirrors = settings.get("free_x_mirrors") or []
        global_fallback = bool(settings.get("x_google_news_fallback", True))
        channel_fallback = bool(channel.get("fallback_google_news", True))
        errors: list[str] = []

        if not handle and not custom_feed:
            return FetchResult(items=[], provider_used="x", status="error", error_message="X Handle 不能為空")

        # Tier 1: Custom free RSS bridge URL configured on channel
        if custom_feed:
            try:
                items, _ = await fetch_rss_url(
                    custom_feed,
                    default_author=name,
                    default_handle=f"@{handle}",
                    timeout=12.0,
                    is_social_feed=True,
                )
                if items:
                    return FetchResult(items=items, provider_used="custom_rss_bridge", status="ok")
                errors.append("自訂 RSS Bridge 回傳空列表")
            except Exception as exc:
                errors.append(f"自訂 RSS Bridge 失敗：{exc}")

        # Tier 2: Free X syndication embed timeline probe (fastest & direct when available)
        try:
            synd_url = f"https://syndication.twitter.com/srv/timeline-profile/screen-name/{handle}"
            headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"}
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers=headers) as client:
                resp = await client.get(synd_url)
                if resp.status_code == 200 and "__NEXT_DATA__" in resp.text:
                    items = _parse_syndication_html(resp.text, name, handle)
                    # X syndication embed often returns old 2022 top/pinned tweets; keep only recent 14 days
                    cutoff = (datetime.now(timezone.utc) - __import__("datetime").timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
                    recent_items = [it for it in items if it.published_at >= cutoff]
                    if recent_items:
                        return FetchResult(items=recent_items, provider_used="x_syndication", status="ok")
                    if items:
                        errors.append("X syndication 僅回傳歷史舊推文，已略過")
                errors.append(f"X syndication HTTP {resp.status_code}")
        except Exception as exc:
            errors.append(f"X syndication 失敗：{exc.__class__.__name__}")

        # Tier 3: Free public mirror pool (short timeout so dead mirrors fail fast)
        for tpl in mirrors:
            tpl = str(tpl or "").strip()
            if not tpl:
                continue
            url = tpl.replace("{handle}", handle)
            try:
                items, _ = await fetch_rss_url(
                    url,
                    default_author=name,
                    default_handle=f"@{handle}",
                    timeout=7.0,
                    is_social_feed=True,
                    limit=25,
                )
                if items:
                    host = url.split("/")[2] if "://" in url else url
                    return FetchResult(items=items, provider_used=f"mirror:{host}", status="ok")
                errors.append(f"鏡像 {url} 回傳空列表")
            except Exception as exc:
                errors.append(f"鏡像 {url} 失敗：{exc.__class__.__name__}")

        # Tier 4: Graceful Google News free fallback coverage (clearly labeled degraded)
        if global_fallback and channel_fallback:
            try:
                # Strip parenthetical Chinese notes from channel name for cleaner English search query
                clean_name = re.sub(r"\s*[（(].*?[)）]\s*", " ", name).strip()
                x_terms = '("posted on X" OR "on X" OR "X post" OR tweet OR tweeted OR Twitter)'
                if clean_name and clean_name.lower() != handle.lower():
                    query = f'("{clean_name}" OR "@{handle}") {x_terms} when:7d'
                else:
                    query = f'"{handle}" {x_terms} when:7d'
                gnews_url = build_google_news_rss_url(query)
                items, _ = await fetch_rss_url(
                    gnews_url,
                    default_author=name,
                    default_handle=f"@{handle}",
                    timeout=12.0,
                    is_fallback=True,
                    limit=20,
                )
                if items:
                    return FetchResult(
                        items=items,
                        provider_used="google_news_fallback",
                        status="degraded",
                        error_message=(
                            "免費 X 鏡像目前受限，已自動切換為 Google News 間接報導備援"
                            "（亦可於頻道設定填入免費 RSS Bridge 網址）"
                        ),
                    )
                errors.append("Google News 備援回傳空列表")
            except Exception as exc:
                errors.append(f"Google News 備援失敗：{exc}")

        return FetchResult(
            items=[],
            provider_used="x_free_mirrors",
            status="error",
            error_message="；".join(errors[:4]) or "所有免費 X 來源皆暫時無法連線",
        )
