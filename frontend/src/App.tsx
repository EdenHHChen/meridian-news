import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Bookmark, CheckCheck, RefreshCw, X } from 'lucide-react';
import { api } from './api';
import { BriefingPanel } from './components/BriefingPanel';
import { ChannelManagerModal } from './components/ChannelManagerModal';
import { HeatIndicator } from './components/HeatIndicator';
import { PostDetailModal } from './components/PostDetailModal';
import { getEditorialHeadline, PostGridCard } from './components/PostGridCard';
import { SettingsModal } from './components/SettingsModal';
import { TopBar } from './components/TopBar';
import { VipSpotlight } from './components/VipSpotlight';
import type {
  Briefing,
  Category,
  Channel,
  InterestTopic,
  PlatformInfo,
  Post,
  ReadingMode,
  Settings,
  StoryCluster,
  SyncStatus,
  ThemeMode,
  TimeWindow,
  VipSpotlightItem,
} from './types';
import { formatRelativeTime, statusDotClass, statusLabel } from './utils';

export default function App() {
  const [theme, setTheme] = useState<ThemeMode>(() => {
    const saved = localStorage.getItem('wph_theme');
    return saved === 'dark' ? 'dark' : 'light';
  });
  const [readingMode, setReadingMode] = useState<ReadingMode>(() => {
    const saved = localStorage.getItem('wph_reading_mode');
    return saved === 'zh_first' || saved === 'original_first' ? saved : 'bilingual';
  });
  const [selectedCategory, setSelectedCategory] = useState<string>('politics');
  const [selectedChannelId, setSelectedChannelId] = useState<number | null>(null);
  const [bookmarkedMode, setBookmarkedMode] = useState(false);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [highlightedOnly, setHighlightedOnly] = useState(false);
  const [hoursFilter, setHoursFilter] = useState<number | null>(168);
  const [includeNoise, setIncludeNoise] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState('');
  const [activeCluster, setActiveCluster] = useState<StoryCluster | null>(null);

  const [platforms, setPlatforms] = useState<PlatformInfo[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [channels, setChannels] = useState<Channel[]>([]);
  const [vipItems, setVipItems] = useState<VipSpotlightItem[]>([]);
  const [posts, setPosts] = useState<Post[]>([]);
  const [total, setTotal] = useState(0);
  const [hiddenNoiseCount, setHiddenNoiseCount] = useState(0);
  const [totalBookmarked, setTotalBookmarked] = useState(0);
  const [unreadByCategory, setUnreadByCategory] = useState<Record<string, number>>({});

  const [briefing, setBriefing] = useState<Briefing | null>(null);
  const [briefingWindow, setBriefingWindow] = useState<TimeWindow>('24h');
  const [briefingLoading, setBriefingLoading] = useState(false);
  const [interestTopics, setInterestTopics] = useState<InterestTopic[]>([]);

  const [settings, setSettings] = useState<Settings | null>(null);
  const [syncStatus, setSyncStatus] = useState<SyncStatus>({
    running: false,
    current_channel: '',
    last_run_at: null,
    last_summary: {},
  });
  const [loadingFeed, setLoadingFeed] = useState(false);
  const [activePost, setActivePost] = useState<Post | null>(null);
  const [showChannelModal, setShowChannelModal] = useState(false);
  const [showSettingsModal, setShowSettingsModal] = useState(false);
  const [toast, setToast] = useState<string>('');

  const searchInputRef = useRef<HTMLInputElement>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast((cur) => (cur === msg ? '' : cur)), 3000);
  };

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('wph_theme', theme);
  }, [theme]);

  useEffect(() => {
    localStorage.setItem('wph_reading_mode', readingMode);
  }, [readingMode]);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedQuery(searchQuery.trim()), 250);
    return () => window.clearTimeout(t);
  }, [searchQuery]);

  const categoriesMap = useMemo(() => {
    const m: Record<string, Category> = {};
    categories.forEach((c) => {
      m[c.slug] = c;
    });
    return m;
  }, [categories]);

  const activeTabChannels = useMemo(
    () => channels.filter((c) => c.categories.includes(selectedCategory)),
    [channels, selectedCategory]
  );

  const showVipStrip =
    !bookmarkedMode &&
    !debouncedQuery &&
    (selectedCategory === 'politics' || selectedCategory === 'economy' || selectedCategory === 'tech_markets');

  const loadMetadata = useCallback(async () => {
    const [p, cats, chs, vips, cfg] = await Promise.all([
      api.getPlatforms(),
      api.getCategories(),
      api.getChannels(),
      api.getVipSpotlight(),
      api.getSettings(),
    ]);
    setPlatforms(p);
    setCategories(cats);
    setChannels(chs);
    setVipItems(vips);
    setSettings(cfg);
  }, []);

  const loadFeed = useCallback(async () => {
    setLoadingFeed(true);
    try {
      const isGlobalView = bookmarkedMode || Boolean(debouncedQuery);
      const resp = await api.getFeed({
        category: !isGlobalView && selectedChannelId === null ? selectedCategory : undefined,
        channel_id: !isGlobalView ? selectedChannelId ?? undefined : undefined,
        unread_only: !bookmarkedMode && unreadOnly,
        bookmarked_only: bookmarkedMode,
        highlighted_only: !bookmarkedMode && highlightedOnly,
        include_noise: includeNoise,
        hours: isGlobalView ? undefined : hoursFilter ?? undefined,
        q: debouncedQuery || undefined,
        limit: 80,
      });
      setPosts(resp.items);
      setTotal(resp.total);
      setHiddenNoiseCount(resp.hidden_noise_count);
      setTotalBookmarked(resp.total_bookmarked);
      setUnreadByCategory(resp.unread_by_category);
    } finally {
      setLoadingFeed(false);
    }
  }, [
    selectedCategory,
    selectedChannelId,
    bookmarkedMode,
    unreadOnly,
    highlightedOnly,
    includeNoise,
    hoursFilter,
    debouncedQuery,
  ]);

  const loadBriefing = useCallback(async () => {
    if (bookmarkedMode || debouncedQuery) return;
    try {
      const b = await api.getLatestBriefing(selectedCategory, briefingWindow);
      setBriefing(b);
    } catch {
      setBriefing(null);
    }
  }, [selectedCategory, briefingWindow, bookmarkedMode, debouncedQuery]);

  const loadInterests = useCallback(async () => {
    try {
      const list = await api.getInterests(selectedCategory);
      setInterestTopics(list);
    } catch {
      setInterestTopics([]);
    }
  }, [selectedCategory]);

  const refreshAll = useCallback(async () => {
    await Promise.all([loadMetadata(), loadFeed(), loadBriefing(), loadInterests()]);
  }, [loadMetadata, loadFeed, loadBriefing, loadInterests]);

  useEffect(() => {
    loadInterests();
  }, [loadInterests]);

  useEffect(() => {
    loadMetadata().catch((e) => showToast(`載入失敗：${e.message}`));
  }, [loadMetadata]);

  useEffect(() => {
    loadFeed().catch((e) => showToast(`載入動態失敗：${e.message}`));
  }, [loadFeed]);

  useEffect(() => {
    loadBriefing();
  }, [loadBriefing]);

  useEffect(() => {
    const timer = window.setInterval(async () => {
      try {
        const st = await api.getSyncStatus();
        setSyncStatus((prev) => {
          if (prev.running && !st.running) refreshAll();
          return st;
        });
      } catch {
        // ignore transient poll error
      }
    }, syncStatus.running ? 2000 : 12000);
    return () => window.clearInterval(timer);
  }, [syncStatus.running, refreshAll]);

  const handleSelectCategory = (slug: string) => {
    setBookmarkedMode(false);
    setSearchQuery('');
    setDebouncedQuery('');
    setSelectedChannelId(null);
    setActiveCluster(null);
    setSelectedCategory(slug);
  };

  const handleSyncAll = useCallback(async () => {
    if (syncStatus.running) return;
    setSyncStatus((s) => ({ ...s, running: true, current_channel: '準備同步…' }));
    try {
      const res = await api.triggerSync(true);
      await refreshAll();
      showToast(`已更新：新增 ${Number(res.total_new ?? 0)} 則報導`);
    } catch (e) {
      showToast(`更新失敗：${(e as Error).message}`);
    } finally {
      const st = await api.getSyncStatus().catch(() => ({
        running: false,
        current_channel: '',
        last_run_at: null,
        last_summary: {},
      }));
      setSyncStatus(st);
    }
  }, [syncStatus.running, refreshAll]);

  const handleGenerateBriefing = async () => {
    setBriefingLoading(true);
    try {
      const b = await api.generateBriefing(selectedCategory, briefingWindow);
      setBriefing(b);
      showToast(b.mode === 'ai' ? '編輯室 AI 簡報已更新' : '編輯室簡報已更新');
    } catch (e) {
      showToast(`生成簡報失敗：${(e as Error).message}`);
    } finally {
      setBriefingLoading(false);
    }
  };

  const handlePatchPost = async (
    id: number,
    payload: { is_read?: boolean; is_bookmarked?: boolean; bookmark_note?: string }
  ) => {
    const updated = await api.patchPost(id, payload);
    setPosts((prev) => prev.map((p) => (p.id === id ? updated : p)));
    setActivePost((cur) => (cur && cur.id === id ? updated : cur));
    loadFeed();
  };

  const handleOpenPost = (post: Post) => {
    setActivePost(post);
    if (!post.is_read) {
      handlePatchPost(post.id, { is_read: true }).catch(() => {});
    }
    api
      .recordPostClick(post.id)
      .then((res) => {
        if (res.topics) setInterestTopics(res.topics);
        if (res.newly_tracked && res.newly_tracked.length > 0) {
          showToast(`已開始自動延伸追蹤：「${res.newly_tracked.join('、')}」`);
        }
      })
      .catch(() => {});
  };

  const handleDismissInterest = async (topic: string) => {
    try {
      await api.dismissInterest(topic);
      setInterestTopics((prev) => prev.filter((t) => t.topic !== topic));
    } catch (e) {
      showToast(`取消追蹤失敗：${(e as Error).message}`);
    }
  };

  const handleRetryTranslate = async (id: number) => {
    const updated = await api.retryTranslate(id);
    setPosts((prev) => prev.map((p) => (p.id === id ? updated : p)));
    setActivePost((cur) => (cur && cur.id === id ? updated : cur));
    showToast(updated.translation_status === 'done' ? '繁中翻譯完成' : '翻譯失敗或無需翻譯');
  };

  const handleAiExplain = async (id: number) => {
    try {
      const updated = await api.aiExplainPost(id);
      setPosts((prev) => prev.map((p) => (p.id === id ? updated : p)));
      setActivePost((cur) => (cur && cur.id === id ? updated : cur));
    } catch (e) {
      showToast((e as Error).message);
    }
  };

  const handleMarkAllRead = async () => {
    const res = await api.markRead({
      channel_id: selectedChannelId ?? undefined,
      category: selectedChannelId === null ? selectedCategory : undefined,
      all: false,
    });
    showToast(`已標記 ${res.updated} 則為已讀`);
    await refreshAll();
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (e.key === '/') {
        e.preventDefault();
        searchInputRef.current?.focus();
      } else if (e.key === 'r' && !e.metaKey && !e.ctrlKey) {
        handleSyncAll();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [handleSyncAll]);

  const displayedPosts = useMemo(() => {
    if (!activeCluster) return posts;
    const idSet = new Set(activeCluster.post_ids);
    return posts.filter((p) => idSet.has(p.id));
  }, [posts, activeCluster]);

  // Classic front-page hero when browsing a clean tab (no active search/bookmark/channel filter)
  const useFrontPageHero =
    !bookmarkedMode &&
    !debouncedQuery &&
    selectedChannelId === null &&
    !activeCluster &&
    displayedPosts.length >= 4;

  const leadPost = useFrontPageHero ? displayedPosts[0] : null;
  const secondaryPosts = useFrontPageHero ? displayedPosts.slice(1, 4) : [];
  const gridPosts = useFrontPageHero ? displayedPosts.slice(4) : displayedPosts;

  const aiEnabled = Boolean(settings && settings.ai_provider === 'gemini' && settings.gemini_api_key_set);
  const currentCatName = categoriesMap[selectedCategory]?.name || selectedCategory;

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <TopBar
        categories={categories}
        selectedCategory={selectedCategory}
        unreadByCategory={unreadByCategory}
        onSelectCategory={handleSelectCategory}
        bookmarkedMode={bookmarkedMode}
        totalBookmarked={totalBookmarked}
        onToggleBookmarkedMode={() => {
          setBookmarkedMode((v) => !v);
          setSelectedChannelId(null);
          setActiveCluster(null);
        }}
        searchInputRef={searchInputRef}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        readingMode={readingMode}
        onReadingModeChange={setReadingMode}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === 'light' ? 'dark' : 'light'))}
        syncStatus={syncStatus}
        onSyncAll={handleSyncAll}
        onOpenChannelManager={() => setShowChannelModal(true)}
        onOpenSettings={() => setShowSettingsModal(true)}
      />

      <main className="mx-auto max-w-6xl px-4 sm:px-6 py-4 space-y-4">
        {/* Global search / bookmark header */}
        {(bookmarkedMode || debouncedQuery) && (
          <div className="flex items-center justify-between border-b border-line pb-2.5 text-sm">
            <span className="font-editorial font-bold">
              {bookmarkedMode ? '收藏書籤' : `搜尋結果：「${debouncedQuery}」`}
            </span>
            <button
              onClick={() => {
                setBookmarkedMode(false);
                setSearchQuery('');
                setDebouncedQuery('');
              }}
              className="inline-flex items-center gap-1 text-xs text-muted hover:text-ink underline underline-offset-4 decoration-line"
            >
              <X className="h-3 w-3" />
              返回 {currentCatName}
            </button>
          </div>
        )}

        {/* Quiet VIP Dispatches Strip (only on 國際政治 & 經濟) */}
        {showVipStrip && (
          <VipSpotlight
            items={vipItems}
            selectedChannelId={selectedChannelId}
            onSelectChannel={(id) => setSelectedChannelId((cur) => (cur === id ? null : id))}
          />
        )}

        {/* Quiet underline channel filter row */}
        {!bookmarkedMode && !debouncedQuery && activeTabChannels.length > 0 && (
          <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 border-b border-line/70 pb-2.5 text-xs">
            <button
              onClick={() => {
                setSelectedChannelId(null);
                setActiveCluster(null);
              }}
              className={`transition ${
                selectedChannelId === null
                  ? 'text-ink font-semibold underline underline-offset-4 decoration-vip'
                  : 'text-subtle hover:text-ink'
              }`}
            >
              全部來源
            </button>
            {activeTabChannels.map((ch) => {
              const active = selectedChannelId === ch.id;
              const tip = `${statusLabel(ch.last_status)}${ch.last_provider ? ` (${ch.last_provider})` : ''}${
                ch.last_error ? `\n${ch.last_error}` : ''
              }`;
              return (
                <button
                  key={ch.id}
                  onClick={() => {
                    setActiveCluster(null);
                    setSelectedChannelId(active ? null : ch.id);
                  }}
                  title={tip}
                  className={`inline-flex items-center gap-1.5 transition ${
                    active
                      ? 'text-ink font-semibold underline underline-offset-4 decoration-vip'
                      : 'text-subtle hover:text-ink'
                  }`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${statusDotClass(ch.last_status)}`} />
                  <span>{ch.name}</span>
                </button>
              );
            })}
          </div>
        )}

        {/* Editorial Briefing Bar (collapsed by default) */}
        {!bookmarkedMode && !debouncedQuery && selectedChannelId === null && (
          <BriefingPanel
            briefing={briefing}
            loading={briefingLoading}
            timeWindow={briefingWindow}
            onTimeWindowChange={setBriefingWindow}
            onGenerate={handleGenerateBriefing}
            aiEnabled={aiEnabled}
            onOpenSettings={() => setShowSettingsModal(true)}
            onJumpToPostIds={(cluster) => {
              setActiveCluster(cluster);
              showToast(`已篩選話題：${cluster.topic_key || cluster.title}`);
            }}
          />
        )}

        {/* Quiet Learned Interests Row (7-day half-life decay) */}
        {!bookmarkedMode && !debouncedQuery && interestTopics.length > 0 && (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-subtle">
            <span className="uppercase tracking-[0.14em] text-[10px]">近期關注</span>
            {interestTopics.map((it) => (
              <span key={it.topic} className="inline-flex items-center gap-1">
                <button
                  onClick={() => setSearchQuery(it.display_name)}
                  className={`transition hover:text-ink ${
                    it.auto_tracked ? 'text-vip font-medium underline underline-offset-4 decoration-vip/50' : 'text-muted'
                  }`}
                  title={
                    it.auto_tracked
                      ? `已點擊 ${it.click_count} 次・權重 ${it.weight}・自動延伸追蹤中（點按搜尋）`
                      : `已點擊 ${it.click_count} 次・權重 ${it.weight}（再點相關報導將自動延伸追蹤）`
                  }
                >
                  {it.display_name}
                </button>
                <button
                  onClick={() => handleDismissInterest(it.topic)}
                  className="text-subtle/60 hover:text-ink transition"
                  title={`不再追蹤「${it.display_name}」`}
                >
                  <X className="h-2.5 w-2.5" />
                </button>
              </span>
            ))}
          </div>
        )}

        {/* Quiet secondary controls */}
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-subtle">
          <div className="flex items-center gap-4">
            {activeCluster && (
              <button
                onClick={() => setActiveCluster(null)}
                className="inline-flex items-center gap-1 text-vip font-medium underline underline-offset-4"
              >
                話題：{activeCluster.topic_key || activeCluster.title}
                <X className="h-3 w-3" />
              </button>
            )}
            {!bookmarkedMode && (
              <>
                <button
                  onClick={() => setUnreadOnly((v) => !v)}
                  className={`transition ${
                    unreadOnly ? 'text-ink font-semibold underline underline-offset-4 decoration-vip' : 'hover:text-ink'
                  }`}
                >
                  只看未讀
                </button>
                <button
                  onClick={() => setHighlightedOnly((v) => !v)}
                  className={`transition ${
                    highlightedOnly ? 'text-vip font-semibold underline underline-offset-4 decoration-vip' : 'hover:text-ink'
                  }`}
                >
                  重點關注
                </button>
              </>
            )}
          </div>

          <div className="flex items-center gap-4">
            {!bookmarkedMode && !debouncedQuery && (
              <select
                value={hoursFilter ?? ''}
                onChange={(e) => setHoursFilter(e.target.value ? Number(e.target.value) : null)}
                className="bg-transparent text-[11px] text-muted focus:outline-none cursor-pointer"
              >
                <option value="24">近 24 小時</option>
                <option value="72">近 3 天</option>
                <option value="168">近 7 天</option>
                <option value="">全部時間</option>
              </select>
            )}
            <button
              onClick={() => setIncludeNoise((v) => !v)}
              className={`transition ${includeNoise ? 'text-vip font-semibold' : 'hover:text-ink'}`}
            >
              {includeNoise ? '已顯示已過濾' : `略過 ${hiddenNoiseCount} 則`}
            </button>
            {!bookmarkedMode && (
              <button onClick={handleMarkAllRead} className="inline-flex items-center gap-1 hover:text-ink transition">
                <CheckCheck className="h-3 w-3" />
                全部已讀
              </button>
            )}
          </div>
        </div>

        {/* Feed Content */}
        {loadingFeed && posts.length === 0 ? (
          <div className="flex items-center justify-center py-20 text-sm text-subtle gap-2 font-editorial">
            <RefreshCw className="h-4 w-4 animate-spin" />
            正在排版最新報紙…
          </div>
        ) : displayedPosts.length === 0 ? (
          <div className="border-t border-b border-line py-20 text-center space-y-2">
            <div className="font-editorial text-lg text-ink">本期版面尚無報導</div>
            <div className="text-xs text-subtle">可放寬時間範圍、取消「只看未讀」，或點擊右上角「更新」。</div>
          </div>
        ) : (
          <div className="space-y-6">
            {/* Classic Front Page Hero: 1 Lead Story + 3 Secondary Briefs */}
            {leadPost && (
              <section className="grid grid-cols-1 lg:grid-cols-12 gap-0 lg:gap-8 border-b border-ink/70 pb-6 pt-1">
                {/* Lead Story */}
                <article
                  onClick={() => handleOpenPost(leadPost)}
                  className="group lg:col-span-7 cursor-pointer flex flex-col justify-between pb-6 lg:pb-0 lg:pr-8 lg:border-r border-b lg:border-b-0 border-line"
                >
                  <div className="space-y-3">
                    <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-vip">
                      <span>頭條 · {leadPost.channel_name}</span>
                      <span className="text-subtle font-normal tracking-normal normal-case">
                        {formatRelativeTime(leadPost.published_at)}
                      </span>
                    </div>
                    <h2 className="font-editorial text-2xl sm:text-4xl font-bold leading-[1.22] text-ink group-hover:text-vip transition">
                      {getEditorialHeadline(leadPost, readingMode).headline}
                    </h2>
                    {getEditorialHeadline(leadPost, readingMode).excerpt && (
                      <p className="text-sm leading-relaxed text-muted line-clamp-3">
                        {getEditorialHeadline(leadPost, readingMode).excerpt}
                      </p>
                    )}
                  </div>
                  <div className="mt-4 flex items-center justify-between text-[11px] text-subtle">
                    <div className="flex items-center gap-4">
                      <HeatIndicator post={leadPost} />
                      <span className="underline underline-offset-4 decoration-line group-hover:decoration-vip group-hover:text-vip transition">
                        閱讀全文
                      </span>
                    </div>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        handlePatchPost(leadPost.id, { is_bookmarked: !leadPost.is_bookmarked });
                      }}
                      className={leadPost.is_bookmarked ? 'text-vip' : 'hover:text-ink'}
                      title={leadPost.is_bookmarked ? '取消收藏' : '收藏'}
                    >
                      <Bookmark className={`h-4 w-4 ${leadPost.is_bookmarked ? 'fill-current' : ''}`} />
                    </button>
                  </div>
                </article>

                {/* 3 Secondary Briefs */}
                <div className="lg:col-span-5 divide-y divide-line flex flex-col justify-between">
                  {secondaryPosts.map((sp) => (
                    <article
                      key={sp.id}
                      onClick={() => handleOpenPost(sp)}
                      className="group cursor-pointer py-3.5 first:pt-5 lg:first:pt-0 last:pb-0 space-y-1.5"
                    >
                      <div className="flex items-center justify-between text-[10px] uppercase tracking-[0.14em] text-subtle">
                        <span className={sp.channel_is_vip ? 'text-vip font-semibold' : 'font-medium'}>
                          {sp.channel_name}
                        </span>
                        <span className="normal-case tracking-normal">
                          {formatRelativeTime(sp.published_at)}
                        </span>
                      </div>
                      <h3
                        className={`font-editorial text-[17px] leading-[1.4] line-clamp-2 transition ${
                          sp.is_read
                            ? 'font-medium text-muted group-hover:text-ink'
                            : 'font-semibold text-ink group-hover:text-vip'
                        }`}
                      >
                        {getEditorialHeadline(sp, readingMode).headline}
                      </h3>
                      <div>
                        <HeatIndicator post={sp} />
                      </div>
                    </article>
                  ))}
                </div>
              </section>
            )}

            {/* 3-Column Hairline Headline Grid */}
            {gridPosts.length > 0 && (
              <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-x-8 gap-y-0">
                {gridPosts.map((post) => (
                  <PostGridCard
                    key={post.id}
                    post={post}
                    readingMode={readingMode}
                    onOpen={handleOpenPost}
                    onToggleBookmark={(e, p) => {
                      e.stopPropagation();
                      handlePatchPost(p.id, { is_bookmarked: !p.is_bookmarked });
                    }}
                  />
                ))}
              </section>
            )}

            <footer className="py-6 text-center text-[11px] tracking-wide text-subtle border-t border-line/60">
              本期共收錄 {total} 則 · 顯示 {displayedPosts.length} 則 · 點擊標題展開雙語全文閱讀
            </footer>
          </div>
        )}
      </main>

      <PostDetailModal
        post={activePost}
        readingMode={readingMode}
        categoriesMap={categoriesMap}
        aiEnabled={aiEnabled}
        onClose={() => setActivePost(null)}
        onPatch={handlePatchPost}
        onRetryTranslate={handleRetryTranslate}
        onAiExplain={handleAiExplain}
        onSelectChannel={(id) => {
          setActiveCluster(null);
          setSelectedChannelId(id);
        }}
      />

      <ChannelManagerModal
        open={showChannelModal}
        onClose={() => setShowChannelModal(false)}
        platforms={platforms}
        categories={categories}
        channels={channels}
        settings={settings}
        onRefreshAll={refreshAll}
        onSettingsUpdated={(s) => setSettings(s)}
      />

      <SettingsModal
        open={showSettingsModal}
        onClose={() => setShowSettingsModal(false)}
        settings={settings}
        onSaved={(s) => {
          setSettings(s);
          setReadingMode(s.reading_mode);
        }}
      />

      {toast && (
        <div className="fixed bottom-5 right-5 z-50 rounded border border-ink/20 bg-surface px-4 py-2 text-xs font-medium text-ink shadow-lg">
          {toast}
        </div>
      )}
    </div>
  );
}
