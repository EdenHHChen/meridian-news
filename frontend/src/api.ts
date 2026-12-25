import type {
  Briefing,
  Category,
  Channel,
  FeedResponse,
  InterestTopic,
  PlatformInfo,
  Post,
  Settings,
  SyncStatus,
  TestChannelResponse,
  TimeWindow,
  VipSpotlightItem,
} from './types';

const IS_STATIC_BUILD = import.meta.env.VITE_STATIC_MODE === 'true';

interface StaticSnapshot {
  generated_at: string;
  categories: Category[];
  channels: Channel[];
  vip_spotlight: VipSpotlightItem[];
  posts: Post[];
  briefings: Record<string, Briefing>;
}

const LOCAL_STATE_KEY = 'meridian_static_state_v1';

interface LocalUserState {
  readIds: number[];
  bookmarks: Record<string, { note: string }>;
  interests: Record<string, { display_name: string; category_slug: string; click_count: number; weight: number; last_clicked_at: string; muted?: boolean }>;
}

function loadLocalState(): LocalUserState {
  try {
    const raw = localStorage.getItem(LOCAL_STATE_KEY);
    if (raw) return JSON.parse(raw) as LocalUserState;
  } catch {
    // ignore
  }
  return { readIds: [], bookmarks: {}, interests: {} };
}

function saveLocalState(st: LocalUserState): void {
  try {
    localStorage.setItem(LOCAL_STATE_KEY, JSON.stringify(st));
  } catch {
    // ignore
  }
}

let snapshotCache: StaticSnapshot | null = null;
async function getSnapshot(forceReload = false): Promise<StaticSnapshot> {
  if (snapshotCache && !forceReload) return snapshotCache;
  const res = await fetch(`./data/snapshot.json?t=${Date.now()}`);
  if (!res.ok) throw new Error(`無法載入靜態報紙資料 (HTTP ${res.status})`);
  snapshotCache = (await res.json()) as StaticSnapshot;
  return snapshotCache;
}

function hydratePost(p: Post, st: LocalUserState): Post {
  const bm = st.bookmarks[String(p.id)];
  return {
    ...p,
    is_read: st.readIds.includes(p.id),
    is_bookmarked: Boolean(bm),
    bookmark_note: bm?.note || '',
  };
}

function getDefaultStaticSettings(): Settings {
  return {
    free_x_mirrors: [],
    x_google_news_fallback: true,
    auto_translate_enabled: true,
    reading_mode: 'bilingual',
    ai_provider: 'none',
    gemini_api_key_set: false,
    gemini_api_key_masked: '',
    gemini_model: 'gemini-2.5-flash',
    auto_sync_enabled: true,
    vip_sync_interval_minutes: 25,
    normal_sync_interval_minutes: 25,
    highlight_keywords: [],
    mute_keywords: [],
    notifications_enabled: false,
    notify_vip: false,
    notify_highlights: false,
    quiet_hours_enabled: false,
    quiet_start: '23:00',
    quiet_end: '08:00',
  };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      if (data?.detail) msg = String(data.detail);
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const isStaticMode = IS_STATIC_BUILD;

export const api = {
  getPlatforms: async () => {
    if (IS_STATIC_BUILD) return [] as PlatformInfo[];
    return request<PlatformInfo[]>('/api/platforms');
  },

  getCategories: async () => {
    if (IS_STATIC_BUILD) return (await getSnapshot()).categories;
    return request<Category[]>('/api/categories');
  },
  createCategory: (payload: { slug: string; name: string; color: string; icon?: string; sort_order?: number }) =>
    request<Category>('/api/categories', { method: 'POST', body: JSON.stringify(payload) }),
  deleteCategory: (slug: string) =>
    request<{ deleted: string }>(`/api/categories/${encodeURIComponent(slug)}`, { method: 'DELETE' }),

  getChannels: async () => {
    if (IS_STATIC_BUILD) return (await getSnapshot()).channels;
    return request<Channel[]>('/api/channels');
  },
  createChannel: (payload: Partial<Channel> & { name: string; platform: string; handle_or_url: string }) =>
    request<Channel>('/api/channels', { method: 'POST', body: JSON.stringify(payload) }),
  updateChannel: (id: number, payload: Partial<Channel>) =>
    request<Channel>(`/api/channels/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteChannel: (id: number) => request<{ deleted: number }>(`/api/channels/${id}`, { method: 'DELETE' }),
  testChannel: (payload: {
    name: string;
    platform: string;
    handle_or_url: string;
    custom_feed_url: string;
    fallback_google_news: boolean;
  }) => request<TestChannelResponse>('/api/channels/test', { method: 'POST', body: JSON.stringify(payload) }),

  getFeed: async (params: Record<string, string | number | boolean | undefined | null>): Promise<FeedResponse> => {
    if (IS_STATIC_BUILD) {
      const snap = await getSnapshot();
      const st = loadLocalState();
      const all = snap.posts.map((p) => hydratePost(p, st));

      const cat = params.category ? String(params.category) : '';
      const chId = params.channel_id !== undefined ? Number(params.channel_id) : null;
      const unreadOnly = Boolean(params.unread_only);
      const bookmarkedOnly = Boolean(params.bookmarked_only);
      const highlightedOnly = Boolean(params.highlighted_only);
      const includeNoise = Boolean(params.include_noise);
      const hours = params.hours !== undefined ? Number(params.hours) : null;
      const q = params.q ? String(params.q).trim().toLowerCase() : '';
      const limit = params.limit ? Number(params.limit) : 80;

      const sinceMs = hours ? Date.now() - hours * 3600 * 1000 : null;
      const base = all.filter((p) => {
        if (cat && cat !== 'all' && !p.categories.includes(cat)) return false;
        if (chId !== null && p.channel_id !== chId) return false;
        if (unreadOnly && p.is_read) return false;
        if (bookmarkedOnly && !p.is_bookmarked) return false;
        if (highlightedOnly && p.matched_highlights.length === 0) return false;
        if (sinceMs && Date.parse(p.published_at) < sinceMs) return false;
        if (q) {
          const hay = `${p.title} ${p.content_text} ${p.content_zh} ${p.author_name} ${p.channel_name} ${p.bookmark_note}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });

      const hiddenNoise = base.filter((p) => p.noise_flag !== 'none').length;
      const visible = includeNoise || bookmarkedOnly ? base : base.filter((p) => p.noise_flag === 'none');
      const nonNoise = all.filter((p) => p.noise_flag === 'none');

      const unreadByCat: Record<string, number> = {};
      const unreadByCh: Record<string, number> = {};
      for (const p of nonNoise) {
        if (!p.is_read) {
          p.categories.forEach((c) => {
            unreadByCat[c] = (unreadByCat[c] || 0) + 1;
          });
          const key = String(p.channel_id);
          unreadByCh[key] = (unreadByCh[key] || 0) + 1;
        }
      }

      return {
        items: visible.slice(0, limit),
        total: visible.length,
        hidden_noise_count: hiddenNoise,
        total_unread: nonNoise.filter((p) => !p.is_read).length,
        total_bookmarked: all.filter((p) => p.is_bookmarked).length,
        total_highlighted: nonNoise.filter((p) => p.matched_highlights.length > 0).length,
        unread_by_category: unreadByCat,
        unread_by_channel: unreadByCh,
      };
    }

    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '' && v !== false) {
        qs.set(k, String(v));
      }
    });
    return request<FeedResponse>(`/api/feed?${qs.toString()}`);
  },

  getVipSpotlight: async () => {
    if (IS_STATIC_BUILD) {
      const snap = await getSnapshot();
      const st = loadLocalState();
      return snap.vip_spotlight.map((v) => ({
        ...v,
        latest_post: v.latest_post ? hydratePost(v.latest_post, st) : null,
      }));
    }
    return request<VipSpotlightItem[]>('/api/feed/vip-spotlight');
  },

  patchPost: async (id: number, payload: { is_read?: boolean; is_bookmarked?: boolean; bookmark_note?: string }) => {
    if (IS_STATIC_BUILD) {
      const snap = await getSnapshot();
      const st = loadLocalState();
      if (payload.is_read !== undefined) {
        if (payload.is_read && !st.readIds.includes(id)) st.readIds.push(id);
        if (!payload.is_read) st.readIds = st.readIds.filter((x) => x !== id);
      }
      if (payload.is_bookmarked !== undefined) {
        if (payload.is_bookmarked) {
          st.bookmarks[String(id)] = { note: payload.bookmark_note ?? st.bookmarks[String(id)]?.note ?? '' };
        } else {
          delete st.bookmarks[String(id)];
        }
      } else if (payload.bookmark_note !== undefined) {
        st.bookmarks[String(id)] = { note: payload.bookmark_note };
      }
      saveLocalState(st);
      const found = snap.posts.find((p) => p.id === id);
      if (!found) throw new Error('找不到該貼文');
      return hydratePost(found, st);
    }
    return request<Post>(`/api/posts/${id}`, { method: 'PATCH', body: JSON.stringify(payload) });
  },

  markRead: async (payload: { category?: string | null; channel_id?: number | null; all?: boolean }) => {
    if (IS_STATIC_BUILD) {
      const snap = await getSnapshot();
      const st = loadLocalState();
      let updated = 0;
      for (const p of snap.posts) {
        const match =
          payload.all ||
          (payload.channel_id != null && p.channel_id === payload.channel_id) ||
          (payload.category && p.categories.includes(payload.category));
        if (match && !st.readIds.includes(p.id)) {
          st.readIds.push(p.id);
          updated += 1;
        }
      }
      saveLocalState(st);
      return { updated };
    }
    return request<{ updated: number }>('/api/posts/mark-read', { method: 'POST', body: JSON.stringify(payload) });
  },

  retryTranslate: (id: number) => request<Post>(`/api/posts/${id}/translate`, { method: 'POST' }),
  aiExplainPost: (id: number) => request<Post>(`/api/posts/${id}/ai-explain`, { method: 'POST' }),

  getSyncStatus: async (): Promise<SyncStatus> => {
    if (IS_STATIC_BUILD) {
      const snap = await getSnapshot();
      return { running: false, current_channel: '', last_run_at: snap.generated_at, last_summary: {} };
    }
    return request<SyncStatus>('/api/sync/status');
  },
  triggerSync: async (force = true): Promise<Record<string, unknown>> => {
    if (IS_STATIC_BUILD) {
      await getSnapshot(true);
      return { total_new: 0 };
    }
    return request<Record<string, unknown>>(`/api/sync?force=${force}`, { method: 'POST' });
  },
  triggerChannelSync: (channelId: number) =>
    request<Record<string, unknown>>(`/api/sync/${channelId}`, { method: 'POST' }),

  getLatestBriefing: async (scopeCategory: string, timeWindow: TimeWindow): Promise<Briefing | null> => {
    if (IS_STATIC_BUILD) {
      const snap = await getSnapshot();
      return snap.briefings[scopeCategory] || snap.briefings['all'] || null;
    }
    return request<Briefing | null>(
      `/api/briefings/latest?scope_category=${encodeURIComponent(scopeCategory)}&time_window=${timeWindow}`
    );
  },
  generateBriefing: async (scopeCategory: string, timeWindow: TimeWindow): Promise<Briefing> => {
    if (IS_STATIC_BUILD) {
      const snap = await getSnapshot(true);
      return snap.briefings[scopeCategory] || snap.briefings['all'];
    }
    return request<Briefing>('/api/briefings/generate', {
      method: 'POST',
      body: JSON.stringify({ scope_category: scopeCategory, time_window: timeWindow }),
    });
  },

  getSettings: async () => {
    if (IS_STATIC_BUILD) return getDefaultStaticSettings();
    return request<Settings>('/api/settings');
  },
  updateSettings: async (payload: Partial<Settings> & { gemini_api_key?: string }) => {
    if (IS_STATIC_BUILD) return { ...getDefaultStaticSettings(), ...payload } as Settings;
    return request<Settings>('/api/settings', { method: 'PUT', body: JSON.stringify(payload) });
  },
  testNotification: () => request<{ ok: boolean }>('/api/settings/test-notification', { method: 'POST' }),

  getInterests: async (category?: string): Promise<InterestTopic[]> => {
    if (IS_STATIC_BUILD) {
      const st = loadLocalState();
      return Object.entries(st.interests)
        .filter(([, v]) => !v.muted && (!category || v.category_slug === category))
        .map(([topic, v]) => ({
          topic,
          display_name: v.display_name,
          category_slug: v.category_slug,
          click_count: v.click_count,
          weight: v.weight,
          auto_tracked: v.weight >= 1.8,
          last_clicked_at: v.last_clicked_at,
          last_fetched_at: null,
        }))
        .sort((a, b) => b.weight - a.weight)
        .slice(0, 8);
    }
    return request<InterestTopic[]>(
      category ? `/api/interests?category=${encodeURIComponent(category)}` : '/api/interests'
    );
  },
  recordPostClick: async (postId: number) => {
    if (IS_STATIC_BUILD) {
      const snap = await getSnapshot();
      const post = snap.posts.find((p) => p.id === postId);
      if (!post) return { recorded: false, newly_tracked: [], topics: [] };
      const st = loadLocalState();
      const cat = post.categories[0] || 'politics';
      const nowIso = new Date().toISOString();
      const newly: string[] = [];
      for (const kw of post.matched_highlights.slice(0, 3)) {
        const key = kw.toLowerCase();
        const ex = st.interests[key];
        const nextW = (ex ? ex.weight : 0) + 1;
        if (!ex?.muted && nextW >= 1.8 && (!ex || ex.weight < 1.8)) newly.push(kw);
        st.interests[key] = {
          display_name: kw,
          category_slug: cat,
          click_count: (ex?.click_count || 0) + 1,
          weight: Math.round(nextW * 100) / 100,
          last_clicked_at: nowIso,
          muted: ex?.muted,
        };
      }
      saveLocalState(st);
      return { recorded: true, newly_tracked: newly, topics: await api.getInterests(cat) };
    }
    return request<{ recorded: boolean; newly_tracked: string[]; topics: InterestTopic[] }>(
      `/api/posts/${postId}/click`,
      { method: 'POST' }
    );
  },
  dismissInterest: async (topic: string) => {
    if (IS_STATIC_BUILD) {
      const st = loadLocalState();
      const key = topic.toLowerCase();
      if (st.interests[key]) {
        st.interests[key].muted = true;
        saveLocalState(st);
      }
      return { dismissed: topic };
    }
    return request<{ dismissed: string }>(`/api/interests/${encodeURIComponent(topic)}`, { method: 'DELETE' });
  },
};
