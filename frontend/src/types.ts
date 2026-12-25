export type ReadingMode = 'bilingual' | 'zh_first' | 'original_first';
export type ThemeMode = 'dark' | 'light';
export type TimeWindow = '24h' | '3d' | '7d';

export interface PlatformInfo {
  platform: string;
  display_name: string;
  description: string;
  input_label: string;
  input_placeholder: string;
  input_help: string;
  supports_custom_feed: boolean;
  status: 'active' | 'planned';
}

export interface Category {
  slug: string;
  name: string;
  icon: string;
  color: string;
  sort_order: number;
  is_system: boolean;
  unread_count: number;
  channel_count: number;
}

export interface Channel {
  id: number;
  name: string;
  platform: string;
  handle_or_url: string;
  custom_feed_url: string;
  avatar_url: string;
  is_vip: boolean;
  enabled: boolean;
  notify_on_new: boolean;
  include_replies: boolean;
  include_reposts: boolean;
  include_short_posts: boolean;
  fallback_google_news: boolean;
  sync_interval_minutes: number | null;
  last_sync_at: string | null;
  last_status: 'never' | 'ok' | 'degraded' | 'error' | string;
  last_provider: string;
  last_error: string;
  consecutive_failures: number;
  created_at: string;
  categories: string[];
  unread_count: number;
  post_count: number;
}

export interface Post {
  id: number;
  channel_id: number;
  channel_name: string;
  channel_platform: string;
  channel_is_vip: boolean;
  external_id: string;
  url: string;
  author_name: string;
  author_handle: string;
  title: string;
  content_text: string;
  content_zh: string;
  translation_status: 'pending' | 'done' | 'skipped' | 'failed' | string;
  media_urls: string[];
  published_at: string;
  fetched_at: string;
  is_reply: boolean;
  is_repost: boolean;
  is_quote: boolean;
  is_fallback_coverage: boolean;
  noise_flag: 'none' | 'reply' | 'repost' | 'ultra_short' | 'muted' | string;
  noise_reason: string;
  matched_highlights: string[];
  categories: string[];
  is_read: boolean;
  is_bookmarked: boolean;
  bookmark_note: string;
  ai_insight_zh: string;
  heat_level?: number;
  heat_label?: string;
  heat_score?: number;
  heat_reason?: string;
}

export interface FeedResponse {
  items: Post[];
  total: number;
  hidden_noise_count: number;
  total_unread: number;
  total_bookmarked: number;
  total_highlighted: number;
  unread_by_category: Record<string, number>;
  unread_by_channel: Record<string, number>;
}

export interface VipSpotlightItem {
  channel_id: number;
  channel_name: string;
  platform: string;
  handle_or_url: string;
  last_status: string;
  last_provider: string;
  last_error: string;
  latest_post: Post | null;
}

export interface StoryCluster {
  title: string;
  summary: string;
  topic_key: string;
  categories: string[];
  channel_names: string[];
  post_ids: number[];
}

export interface Briefing {
  id: number | null;
  scope_category: string;
  time_window: TimeWindow | string;
  mode: 'rule' | 'ai' | string;
  provider: string;
  summary_markdown: string;
  clusters: StoryCluster[];
  vip_watch: Array<{
    channel_name: string;
    post_id: number;
    snippet: string;
    published_at?: string;
    is_fallback_coverage?: boolean;
  }>;
  created_at: string;
}

export interface Settings {
  free_x_mirrors: string[];
  x_google_news_fallback: boolean;
  auto_translate_enabled: boolean;
  reading_mode: ReadingMode;
  ai_provider: 'none' | 'gemini';
  gemini_api_key_set: boolean;
  gemini_api_key_masked: string;
  gemini_model: string;
  auto_sync_enabled: boolean;
  vip_sync_interval_minutes: number;
  normal_sync_interval_minutes: number;
  highlight_keywords: string[];
  mute_keywords: string[];
  notifications_enabled: boolean;
  notify_vip: boolean;
  notify_highlights: boolean;
  quiet_hours_enabled: boolean;
  quiet_start: string;
  quiet_end: string;
}

export interface TestChannelResponse {
  ok: boolean;
  status: string;
  provider_used: string;
  error_message: string;
  total_found: number;
  previews: Array<{
    external_id: string;
    url: string;
    author_name: string;
    author_handle: string;
    title: string;
    content_text: string;
    published_at: string;
    is_fallback_coverage: boolean;
  }>;
}

export interface SyncStatus {
  running: boolean;
  current_channel: string;
  last_run_at: string | null;
  last_summary: Record<string, unknown>;
}

export interface InterestTopic {
  topic: string;
  display_name: string;
  category_slug: string;
  click_count: number;
  weight: number;
  auto_tracked: boolean;
  last_clicked_at: string;
  last_fetched_at: string | null;
}
