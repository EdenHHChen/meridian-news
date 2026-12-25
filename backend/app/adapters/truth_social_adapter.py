from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any

import httpx
from dateutil import parser as date_parser

from app.adapters.base import BaseSourceAdapter, FetchResult, NormalizedPost
from app.adapters.registry import register_adapter
from app.adapters.rss_adapter import build_google_news_rss_url, clean_html_text, fetch_rss_url
from app.config import USER_AGENT

logger = logging.getLogger(__name__)

TRUMPS_TRUTH_FEED = "https://www.trumpstruth.org/feed"


def normalize_truth_handle(raw: str) -> str:
    val = (raw or "").strip()
    val = re.sub(r"^https?://(?:www\.)?truthsocial\.com/@?", "", val, flags=re.I)
    val = val.strip("/").lstrip("@")
    return val.split("/")[0].split("?")[0]


def _parse_mastodon_status(status: dict[str, Any], default_author: str, handle: str) -> NormalizedPost:
    reblog = status.get("reblog")
    is_repost = bool(reblog)
    source = reblog if isinstance(reblog, dict) else status
    content_html = str(source.get("content") or "")
    content_text, inline_images = clean_html_text(content_html)
    media_urls: list[str] = []
    for att in source.get("media_attachments") or []:
        if isinstance(att, dict):
            u = str(att.get("preview_url") or att.get("url") or "").strip()
            if u.startswith(("http://", "https://")) and u not in media_urls:
                media_urls.append(u)
    for img in inline_images:
        if img not in media_urls:
            media_urls.append(img)

    created = str(status.get("created_at") or "")
    try:
        dt = date_parser.parse(created)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        published_at = dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except Exception:
        published_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    account = source.get("account") if isinstance(source.get("account"), dict) else {}
    author_name = str(account.get("display_name") or default_author or handle).strip()
    author_handle = str(account.get("acct") or handle).strip()
    if is_repost and content_text:
        content_text = f"ReTruthed @{author_handle}: {content_text}"

    return NormalizedPost(
        external_id=str(status.get("id") or status.get("url") or ""),
        url=str(status.get("url") or f"https://truthsocial.com/@{handle}"),
        author_name=default_author if is_repost else author_name,
        author_handle=f"@{handle}",
        title="",
        content_text=content_text,
        media_urls=media_urls[:4],
        published_at=published_at,
        is_reply=bool(status.get("in_reply_to_id")),
        is_repost=is_repost,
        is_quote=bool(source.get("quote")),
        is_fallback_coverage=False,
    )


@register_adapter
class TruthSocialAdapter(BaseSourceAdapter):
    platform = "truth_social"
    display_name = "Truth Social"
    description = "Donald Trump 走免費公開歸檔 RSS（trumpstruth.org）；其他帳號走自訂 RSS Bridge 或公開 API。"
    input_label = "Truth Social 帳號 Handle"
    input_placeholder = "realDonaldTrump"
    input_help = "只需輸入帳號名稱（不需 @），也可在「自訂 RSS Bridge」欄位貼上專屬 RSS 網址。"
    supports_custom_feed = True

    async def fetch(self, channel: dict[str, Any], settings: dict[str, Any]) -> FetchResult:
        handle = normalize_truth_handle(channel.get("handle_or_url") or "")
        name = (channel.get("name") or handle).strip()
        custom_feed = (channel.get("custom_feed_url") or "").strip()
        allow_fallback = bool(channel.get("fallback_google_news", True))
        errors: list[str] = []

        # Tier 1: Custom RSS Bridge
        if custom_feed:
            try:
                items, _ = await fetch_rss_url(
                    custom_feed,
                    default_author=name,
                    default_handle=f"@{handle}",
                    timeout=14.0,
                    is_social_feed=True,
                )
                return FetchResult(items=items, provider_used="custom_rss_bridge", status="ok")
            except Exception as exc:
                errors.append(f"自訂 RSS Bridge 失敗：{exc}")

        # Tier 2: Trump's Truth free public archive RSS
        if handle.lower() == "realdonaldtrump":
            try:
                items, _ = await fetch_rss_url(
                    TRUMPS_TRUTH_FEED,
                    default_author=name or "Donald Trump",
                    default_handle="@realDonaldTrump",
                    timeout=15.0,
                    is_social_feed=True,
                    limit=25,
                )
                if items:
                    return FetchResult(items=items, provider_used="trumpstruth.org", status="ok")
                errors.append("trumpstruth.org 回傳空列表")
            except Exception as exc:
                logger.warning("trumpstruth.org failed: %s", exc)
                errors.append(f"trumpstruth.org 連線失敗：{exc}")

        # Tier 3: Mastodon-compatible public API probe
        if handle:
            try:
                headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
                async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers) as client:
                    lookup = await client.get(
                        "https://truthsocial.com/api/v1/accounts/lookup",
                        params={"acct": handle},
                    )
                    if lookup.status_code == 200:
                        account = lookup.json()
                        acc_id = account.get("id")
                        if acc_id:
                            st_resp = await client.get(
                                f"https://truthsocial.com/api/v1/accounts/{acc_id}/statuses",
                                params={"limit": 20},
                            )
                            if st_resp.status_code == 200:
                                statuses = st_resp.json()
                                if isinstance(statuses, list) and statuses:
                                    items = [
                                        _parse_mastodon_status(st, name, handle)
                                        for st in statuses
                                        if isinstance(st, dict)
                                    ]
                                    return FetchResult(
                                        items=items,
                                        provider_used="truthsocial_public_api",
                                        status="ok",
                                    )
                    errors.append(f"Truth Social 公開 API 回應 HTTP {lookup.status_code}")
            except Exception as exc:
                errors.append(f"Truth Social 公開 API 失敗：{exc}")

        # Tier 4: Free Google News fallback coverage
        if allow_fallback and (name or handle):
            try:
                query = f'"{name}" "Truth Social" when:7d' if name else f'"{handle}" "Truth Social" when:7d'
                gnews_url = build_google_news_rss_url(query)
                items, _ = await fetch_rss_url(
                    gnews_url,
                    default_author=name,
                    default_handle=f"@{handle}",
                    timeout=12.0,
                    is_fallback=True,
                    limit=15,
                )
                if items:
                    return FetchResult(
                        items=items,
                        provider_used="google_news_fallback",
                        status="degraded",
                        error_message="Truth Social 直連暫時受限，已自動切換為 Google News 間接報導備援。",
                    )
            except Exception as exc:
                errors.append(f"Google News 備援失敗：{exc}")

        return FetchResult(
            items=[],
            provider_used="truth_social",
            status="error",
            error_message="；".join(errors) or "無法取得 Truth Social 貼文",
        )
