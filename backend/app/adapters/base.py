from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass
class NormalizedPost:
    external_id: str
    url: str
    author_name: str
    author_handle: str
    title: str
    content_text: str
    published_at: str
    media_urls: list[str] = field(default_factory=list)
    is_reply: bool = False
    is_repost: bool = False
    is_quote: bool = False
    is_fallback_coverage: bool = False
    like_count: int | None = None
    repost_count: int | None = None
    reply_count: int | None = None


@dataclass
class FetchResult:
    items: list[NormalizedPost] = field(default_factory=list)
    provider_used: str = ""
    status: Literal["ok", "degraded", "error"] = "ok"
    error_message: str = ""


class BaseSourceAdapter(ABC):
    """Unified interface for all pluggable news/social source adapters."""

    platform: str = ""
    display_name: str = ""
    description: str = ""
    input_label: str = "Handle / URL"
    input_placeholder: str = ""
    input_help: str = ""
    supports_custom_feed: bool = True

    def metadata(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "display_name": self.display_name,
            "description": self.description,
            "input_label": self.input_label,
            "input_placeholder": self.input_placeholder,
            "input_help": self.input_help,
            "supports_custom_feed": self.supports_custom_feed,
            "status": "active",
        }

    @abstractmethod
    async def fetch(self, channel: dict[str, Any], settings: dict[str, Any]) -> FetchResult:
        """Fetch latest posts for a configured channel."""
        raise NotImplementedError
