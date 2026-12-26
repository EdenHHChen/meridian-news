from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class PlatformInfo(BaseModel):
    platform: str
    display_name: str
    description: str
    input_label: str = ""
    input_placeholder: str = ""
    input_help: str = ""
    supports_custom_feed: bool = False
    status: Literal["active", "planned"] = "active"


class CategoryBase(BaseModel):
    slug: str = Field(..., min_length=1, max_length=40, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    name: str = Field(..., min_length=1, max_length=40)
    icon: str = "Tag"
    color: str = "slate"
    sort_order: int = 100


class CategoryOut(CategoryBase):
    is_system: bool = False
    unread_count: int = 0
    channel_count: int = 0


class ChannelCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    platform: str = Field(..., min_length=1, max_length=40)
    handle_or_url: str = Field(..., min_length=1, max_length=500)
    custom_feed_url: str = ""
    avatar_url: str = ""
    is_vip: bool = False
    enabled: bool = True
    notify_on_new: bool = True
    include_replies: bool = False
    include_reposts: bool = False
    include_short_posts: bool = False
    fallback_google_news: bool = True
    sync_interval_minutes: int | None = Field(default=None, ge=5, le=1440)
    categories: list[str] = Field(default_factory=list)


class ChannelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    platform: str | None = None
    handle_or_url: str | None = Field(default=None, min_length=1, max_length=500)
    custom_feed_url: str | None = None
    avatar_url: str | None = None
    is_vip: bool | None = None
    enabled: bool | None = None
    notify_on_new: bool | None = None
    include_replies: bool | None = None
    include_reposts: bool | None = None
    include_short_posts: bool | None = None
    fallback_google_news: bool | None = None
    sync_interval_minutes: int | None = None
    categories: list[str] | None = None


class ChannelOut(BaseModel):
    id: int
    name: str
    platform: str
    handle_or_url: str
    custom_feed_url: str = ""
    avatar_url: str = ""
    is_vip: bool = False
    enabled: bool = True
    notify_on_new: bool = True
    include_replies: bool = False
    include_reposts: bool = False
    include_short_posts: bool = False
    fallback_google_news: bool = True
    sync_interval_minutes: int | None = None
    last_sync_at: str | None = None
    last_status: str = "never"
    last_provider: str = ""
    last_error: str = ""
    consecutive_failures: int = 0
    created_at: str
    categories: list[str] = Field(default_factory=list)
    unread_count: int = 0
    post_count: int = 0


class PostPreview(BaseModel):
    external_id: str
    url: str
    author_name: str
    author_handle: str
    title: str
    content_text: str
    media_urls: list[str] = Field(default_factory=list)
    published_at: str
    is_reply: bool = False
    is_repost: bool = False
    is_quote: bool = False
    is_fallback_coverage: bool = False


class TestChannelRequest(BaseModel):
    name: str = ""
    platform: str
    handle_or_url: str
    custom_feed_url: str = ""
    fallback_google_news: bool = True


class TestChannelResponse(BaseModel):
    ok: bool
    status: str
    provider_used: str
    error_message: str = ""
    total_found: int = 0
    previews: list[PostPreview] = Field(default_factory=list)


class PostOut(BaseModel):
    id: int
    channel_id: int
    channel_name: str
    channel_platform: str
    channel_is_vip: bool
    external_id: str
    url: str
    author_name: str
    author_handle: str
    title: str
    content_text: str
    content_zh: str
    translation_status: str
    media_urls: list[str] = Field(default_factory=list)
    published_at: str
    fetched_at: str
    is_reply: bool
    is_repost: bool
    is_quote: bool
    is_fallback_coverage: bool
    like_count: int | None = None
    repost_count: int | None = None
    reply_count: int | None = None
    noise_flag: str
    noise_reason: str
    matched_highlights: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    is_read: bool
    is_bookmarked: bool
    bookmark_note: str
    ai_insight_zh: str
    heat_level: int = 1
    heat_label: str = "一般動態"
    heat_score: int = 0
    heat_reason: str = ""


class FeedResponse(BaseModel):
    items: list[PostOut]
    total: int
    hidden_noise_count: int
    total_unread: int
    total_bookmarked: int
    total_highlighted: int
    unread_by_category: dict[str, int]
    unread_by_channel: dict[str, int]


class VipSpotlightItem(BaseModel):
    channel_id: int
    channel_name: str
    platform: str
    handle_or_url: str
    last_status: str
    last_provider: str
    last_error: str
    latest_post: PostOut | None = None


class PostPatchRequest(BaseModel):
    is_read: bool | None = None
    is_bookmarked: bool | None = None
    bookmark_note: str | None = None


class MarkReadRequest(BaseModel):
    category: str | None = None
    channel_id: int | None = None
    all: bool = False


class StoryCluster(BaseModel):
    title: str
    summary: str
    topic_key: str = ""
    categories: list[str] = Field(default_factory=list)
    channel_names: list[str] = Field(default_factory=list)
    post_ids: list[int] = Field(default_factory=list)


class BriefingOut(BaseModel):
    id: int | None = None
    scope_category: str
    time_window: str
    mode: str
    provider: str
    summary_markdown: str
    clusters: list[StoryCluster] = Field(default_factory=list)
    vip_watch: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str


class BriefingGenerateRequest(BaseModel):
    scope_category: str = "all"
    time_window: Literal["24h", "3d", "7d"] = "24h"


class SettingsOut(BaseModel):
    free_x_mirrors: list[str]
    x_google_news_fallback: bool
    auto_translate_enabled: bool
    reading_mode: Literal["bilingual", "zh_first", "original_first"]
    ai_provider: Literal["none", "gemini"]
    gemini_api_key_set: bool
    gemini_api_key_masked: str
    gemini_model: str
    auto_sync_enabled: bool
    vip_sync_interval_minutes: int
    normal_sync_interval_minutes: int
    highlight_keywords: list[str]
    mute_keywords: list[str]
    notifications_enabled: bool
    notify_vip: bool
    notify_highlights: bool
    quiet_hours_enabled: bool
    quiet_start: str
    quiet_end: str


class SettingsUpdateRequest(BaseModel):
    free_x_mirrors: list[str] | None = None
    x_google_news_fallback: bool | None = None
    auto_translate_enabled: bool | None = None
    reading_mode: Literal["bilingual", "zh_first", "original_first"] | None = None
    ai_provider: Literal["none", "gemini"] | None = None
    gemini_api_key: str | None = None
    gemini_model: str | None = None
    auto_sync_enabled: bool | None = None
    vip_sync_interval_minutes: int | None = Field(default=None, ge=5, le=1440)
    normal_sync_interval_minutes: int | None = Field(default=None, ge=5, le=1440)
    highlight_keywords: list[str] | None = None
    mute_keywords: list[str] | None = None
    notifications_enabled: bool | None = None
    notify_vip: bool | None = None
    notify_highlights: bool | None = None
    quiet_hours_enabled: bool | None = None
    quiet_start: str | None = None
    quiet_end: str | None = None
