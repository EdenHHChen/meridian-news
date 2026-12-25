from __future__ import annotations

import hashlib
import html
import logging
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus, urlparse

import feedparser
import httpx
from bs4 import BeautifulSoup
from dateutil import parser as date_parser

from app.adapters.base import BaseSourceAdapter, FetchResult, NormalizedPost
from app.adapters.registry import register_adapter
from app.config import RSS_USER_AGENT, USER_AGENT

logger = logging.getLogger(__name__)


def normalize_feed_url(raw: str) -> str:
    url = (raw or "").strip()
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path.rstrip("/")
    # Auto-normalize Substack base URLs: https://name.substack.com -> /feed
    if host.endswith(".substack.com") and path in ("", "/"):
        return f"{parsed.scheme}://{parsed.netloc}/feed"
    return url


def clean_html_text(raw_html: str) -> tuple[str, list[str]]:
    if not raw_html:
        return "", []
    soup = BeautifulSoup(raw_html, "html.parser")
    images: list[str] = []
    for img in soup.find_all("img"):
        src = (img.get("src") or "").strip()
        if src.startswith(("http://", "https://")) and src not in images:
            # Skip tiny tracking pixels
            if not re.search(r"(1x1|pixel|spacer|tracking)", src, re.I):
                images.append(src)
    for tag in soup.find_all(["script", "style"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    text = html.unescape(text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    text = "\n".join(ln for ln in lines if ln).strip()
    return text, images


_TZINFOS = {
    "EST": -5 * 3600,
    "EDT": -4 * 3600,
    "CST": -6 * 3600,
    "CDT": -5 * 3600,
    "MST": -7 * 3600,
    "MDT": -6 * 3600,
    "PST": -8 * 3600,
    "PDT": -7 * 3600,
    "JST": 9 * 3600,
    "UTC": 0,
    "GMT": 0,
}


def parse_published_iso(entry: Any) -> str:
    for field in ("published", "updated", "created"):
        val = entry.get(field) if isinstance(entry, dict) else getattr(entry, field, None)
        if val:
            try:
                dt = date_parser.parse(str(val), tzinfos=_TZINFOS)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
            except Exception:
                pass
    for field in ("published_parsed", "updated_parsed"):
        parsed_t = entry.get(field) if isinstance(entry, dict) else getattr(entry, field, None)
        if parsed_t:
            try:
                dt = datetime(*parsed_t[:6], tzinfo=timezone.utc)
                return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")
            except Exception:
                pass
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def extract_media_urls(entry: Any, inline_images: list[str]) -> list[str]:
    urls: list[str] = []
    for key in ("media_content", "media_thumbnail"):
        items = entry.get(key) or []
        if isinstance(items, dict):
            items = [items]
        for it in items:
            u = (it.get("url") or "").strip() if isinstance(it, dict) else ""
            if u.startswith(("http://", "https://")) and u not in urls:
                # Filter non-image media if type is given
                mtype = str(it.get("type") or "").lower()
                if not mtype or mtype.startswith("image/"):
                    urls.append(u)
    for enc in entry.get("enclosures") or []:
        u = (enc.get("href") or enc.get("url") or "").strip() if isinstance(enc, dict) else ""
        mtype = str(enc.get("type") or "").lower() if isinstance(enc, dict) else ""
        if u.startswith(("http://", "https://")) and u not in urls:
            if mtype.startswith("image/") or re.search(r"\.(jpg|jpeg|png|webp|gif)(\?|$)", u, re.I):
                urls.append(u)
    for img in inline_images:
        if img not in urls:
            urls.append(img)
    return urls[:4]


def _make_external_id(entry: Any, url: str, title: str, published_at: str) -> str:
    raw = (entry.get("id") or entry.get("guid") or url or "").strip()
    if raw:
        return raw[:240]
    digest = hashlib.sha256(f"{title}|{published_at}".encode("utf-8")).hexdigest()[:24]
    return f"hash-{digest}"


def parse_rss_xml(
    xml_text: str,
    default_author: str = "",
    default_handle: str = "",
    *,
    is_fallback: bool = False,
    limit: int = 30,
    is_social_feed: bool = False,
) -> list[NormalizedPost]:
    parsed = feedparser.parse(xml_text)
    feed_title = str(parsed.feed.get("title") or "").strip()
    items: list[NormalizedPost] = []
    for entry in (parsed.entries or [])[:limit]:
        link = str(entry.get("link") or "").strip()
        raw_title = str(entry.get("title") or "").strip()
        title, _ = clean_html_text(raw_title)

        raw_html = ""
        if entry.get("content") and isinstance(entry.get("content"), list):
            raw_html = str(entry["content"][0].get("value") or "")
        if not raw_html:
            raw_html = str(entry.get("summary") or entry.get("description") or "")

        content_text, inline_images = clean_html_text(raw_html)
        # Avoid duplicate identical title+content for short social feeds
        if is_social_feed and content_text and title and content_text.startswith(title[:40]):
            title = ""
        elif is_social_feed and not content_text and title:
            content_text = title
            title = ""

        # For Google News RSS, strip trailing " - Source Name" only if content is nearly identical
        author_name = str(entry.get("author") or default_author or feed_title).strip()
        if is_fallback and " - " in title:
            source_hint = title.rsplit(" - ", 1)[-1].strip()
            if 1 <= len(source_hint) <= 40:
                author_name = source_hint

        # Detect repost / reply markers (especially for social RSS bridges)
        check_head = (raw_title or content_text).lstrip()
        is_repost = bool(
            re.match(r"^(RT\s+@|RT\s+by\b|Retweeted\b|ReTruth(?:ed)?\b|\[ReTruth\])", check_head, re.I)
        )
        is_reply = bool(re.match(r"^(R\s+to\s+@|Re:\s*@|@[A-Za-z0-9_]+\b)", check_head, re.I)) and not is_repost
        is_quote = bool(re.search(r"\bQT\b|quoted\s+tweet", content_text, re.I))

        published_at = parse_published_iso(entry)
        media_urls = extract_media_urls(entry, inline_images)
        external_id = _make_external_id(entry, link, title or content_text[:80], published_at)

        items.append(
            NormalizedPost(
                external_id=external_id,
                url=link,
                author_name=author_name,
                author_handle=default_handle,
                title=title,
                content_text=content_text,
                media_urls=media_urls,
                published_at=published_at,
                is_reply=is_reply,
                is_repost=is_repost,
                is_quote=is_quote,
                is_fallback_coverage=is_fallback,
            )
        )
    return items


async def fetch_rss_url(
    url: str,
    *,
    default_author: str = "",
    default_handle: str = "",
    timeout: float = 12.0,
    is_fallback: bool = False,
    is_social_feed: bool = False,
    limit: int = 30,
) -> tuple[list[NormalizedPost], str]:
    headers = {
        "User-Agent": RSS_USER_AGENT if "news.google.com" not in url else USER_AGENT,
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    }
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers=headers) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        body = resp.text
        if not body or ("<rss" not in body.lower() and "<feed" not in body.lower() and "<rdf" not in body.lower()):
            raise ValueError("Response is not a valid RSS/Atom XML feed")
        items = parse_rss_xml(
            body,
            default_author=default_author,
            default_handle=default_handle,
            is_fallback=is_fallback,
            limit=limit,
            is_social_feed=is_social_feed,
        )
        return items, body


def build_google_news_rss_url(query: str, *, hl: str = "en-US", gl: str = "US", ceid: str = "US:en") -> str:
    return f"https://news.google.com/rss/search?q={quote_plus(query)}&hl={hl}&gl={gl}&ceid={ceid}"


@register_adapter
class RssAdapter(BaseSourceAdapter):
    platform = "rss"
    display_name = "RSS / Substack / Google News"
    description = "支援標準 RSS/Atom、Substack 電子報（自動補 /feed）與 Google News 關鍵字查詢源（100% 免費且穩定）。"
    input_label = "RSS 或 Substack 網址"
    input_placeholder = "https://example.com/rss.xml 或 https://author.substack.com"
    input_help = "輸入 Substack 網址會自動補上 /feed；也可貼上 Google News RSS 搜尋網址。"
    supports_custom_feed = False

    async def fetch(self, channel: dict[str, Any], settings: dict[str, Any]) -> FetchResult:
        raw_url = (channel.get("custom_feed_url") or channel.get("handle_or_url") or "").strip()
        feed_url = normalize_feed_url(raw_url)
        if not feed_url:
            return FetchResult(items=[], provider_used="rss", status="error", error_message="RSS 網址不能為空")
        try:
            items, _ = await fetch_rss_url(
                feed_url,
                default_author=channel.get("name") or "",
                default_handle=urlparse(feed_url).netloc,
                timeout=15.0,
            )
            return FetchResult(items=items, provider_used="rss_direct", status="ok")
        except Exception as exc:
            logger.warning("RSS fetch failed for %s (%s): %s", channel.get("name"), feed_url, exc)
            return FetchResult(
                items=[],
                provider_used="rss_direct",
                status="error",
                error_message=f"RSS 抓取失敗：{exc}",
            )
