from __future__ import annotations

from typing import Any, Type

from app.adapters.base import BaseSourceAdapter

_REGISTRY: dict[str, BaseSourceAdapter] = {}

PLANNED_PLATFORMS: list[dict[str, Any]] = [
    {
        "platform": "youtube",
        "display_name": "YouTube 頻道",
        "description": "預留外掛：自動抓取新影片、縮圖與免費字幕摘要。",
        "input_label": "頻道 ID / Handle",
        "input_placeholder": "@channelname",
        "input_help": "後續只需新增 youtube_adapter.py 並加上 @register_adapter 即可啟用。",
        "supports_custom_feed": True,
        "status": "planned",
    },
    {
        "platform": "reddit",
        "display_name": "Reddit 看板",
        "description": "預留外掛：追蹤 r/worldnews、r/nba、r/formula1 等熱門討論。",
        "input_label": "看板名稱",
        "input_placeholder": "r/formula1",
        "input_help": "未來新增 reddit_adapter.py 即可直接整合。",
        "supports_custom_feed": True,
        "status": "planned",
    },
    {
        "platform": "telegram",
        "display_name": "Telegram 公開頻道",
        "description": "預留外掛：讀取公開國際快訊與財經頻道。",
        "input_label": "公開頻道 ID",
        "input_placeholder": "@channel",
        "input_help": "未來新增 telegram_adapter.py 即可直接整合。",
        "supports_custom_feed": False,
        "status": "planned",
    },
    {
        "platform": "podcast",
        "display_name": "Podcast RSS",
        "description": "預留外掛：追蹤節目單集更新與簡介。",
        "input_label": "Podcast Feed URL",
        "input_placeholder": "https://.../feed.xml",
        "input_help": "未來新增 podcast_adapter.py 即可直接整合。",
        "supports_custom_feed": True,
        "status": "planned",
    },
]


def register_adapter(cls: Type[BaseSourceAdapter]) -> Type[BaseSourceAdapter]:
    instance = cls()
    if not instance.platform:
        raise ValueError(f"Adapter {cls.__name__} must define a non-empty platform attribute.")
    _REGISTRY[instance.platform] = instance
    return cls


def get_adapter(platform: str) -> BaseSourceAdapter | None:
    return _REGISTRY.get(platform)


def list_platforms(include_planned: bool = True) -> list[dict[str, Any]]:
    # Preferred display order for active adapters
    order = ["truth_social", "x", "rss"]
    active: list[dict[str, Any]] = []
    for key in order:
        if key in _REGISTRY:
            active.append(_REGISTRY[key].metadata())
    for key, adapter in _REGISTRY.items():
        if key not in order:
            active.append(adapter.metadata())
    if include_planned:
        return active + PLANNED_PLATFORMS
    return active
