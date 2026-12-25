import React, { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Crown,
  FlaskConical,
  Pause,
  Play,
  Plus,
  Trash2,
  X,
} from 'lucide-react';
import { api } from '../api';
import type { Category, Channel, PlatformInfo, Settings, TestChannelResponse } from '../types';
import { categoryColorClass, formatRelativeTime, platformBadge, statusDotClass, statusLabel } from '../utils';

interface ChannelManagerModalProps {
  open: boolean;
  onClose: () => void;
  platforms: PlatformInfo[];
  categories: Category[];
  channels: Channel[];
  settings: Settings | null;
  onRefreshAll: () => Promise<void>;
  onSettingsUpdated: (s: Settings) => void;
}

const COLOR_OPTIONS = ['rose', 'emerald', 'sky', 'violet', 'amber', 'cyan', 'slate'];

export const ChannelManagerModal: React.FC<ChannelManagerModalProps> = ({
  open,
  onClose,
  platforms,
  categories,
  channels,
  settings,
  onRefreshAll,
  onSettingsUpdated,
}) => {
  const [tab, setTab] = useState<'list' | 'add' | 'rules'>('list');

  // Add / Edit form
  const [editingId, setEditingId] = useState<number | null>(null);
  const [name, setName] = useState('');
  const [platform, setPlatform] = useState('rss');
  const [handleOrUrl, setHandleOrUrl] = useState('');
  const [customFeedUrl, setCustomFeedUrl] = useState('');
  const [selectedCats, setSelectedCats] = useState<string[]>(['politics']);
  const [isVip, setIsVip] = useState(false);
  const [notifyOnNew, setNotifyOnNew] = useState(true);
  const [includeReplies, setIncludeReplies] = useState(false);
  const [includeReposts, setIncludeReposts] = useState(false);
  const [includeShortPosts, setIncludeShortPosts] = useState(false);
  const [fallbackGnews, setFallbackGnews] = useState(true);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<TestChannelResponse | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  // Custom category & keywords
  const [newCatSlug, setNewCatSlug] = useState('');
  const [newCatName, setNewCatName] = useState('');
  const [newCatColor, setNewCatColor] = useState('cyan');
  const [hlInput, setHlInput] = useState('');
  const [muteInput, setMuteInput] = useState('');

  if (!open) return null;

  const activePlatforms = platforms.filter((p) => p.status === 'active');
  const plannedPlatforms = platforms.filter((p) => p.status === 'planned');
  const selectedPlatformInfo = activePlatforms.find((p) => p.platform === platform) || activePlatforms[0];

  const resetForm = () => {
    setEditingId(null);
    setName('');
    setPlatform('rss');
    setHandleOrUrl('');
    setCustomFeedUrl('');
    setSelectedCats(['politics']);
    setIsVip(false);
    setNotifyOnNew(true);
    setIncludeReplies(false);
    setIncludeReposts(false);
    setIncludeShortPosts(false);
    setFallbackGnews(true);
    setTestResult(null);
    setError('');
  };

  const startEdit = (ch: Channel) => {
    setEditingId(ch.id);
    setName(ch.name);
    setPlatform(ch.platform);
    setHandleOrUrl(ch.handle_or_url);
    setCustomFeedUrl(ch.custom_feed_url || '');
    setSelectedCats(ch.categories.length ? ch.categories : ['politics']);
    setIsVip(ch.is_vip);
    setNotifyOnNew(ch.notify_on_new);
    setIncludeReplies(ch.include_replies);
    setIncludeReposts(ch.include_reposts);
    setIncludeShortPosts(ch.include_short_posts);
    setFallbackGnews(ch.fallback_google_news);
    setTestResult(null);
    setError('');
    setTab('add');
  };

  const toggleCat = (slug: string) => {
    setSelectedCats((prev) =>
      prev.includes(slug) ? prev.filter((x) => x !== slug) : [...prev, slug]
    );
  };

  const handleTest = async () => {
    if (!handleOrUrl.trim()) {
      setError('請先輸入帳號 Handle 或 RSS 網址');
      return;
    }
    setError('');
    setTesting(true);
    setTestResult(null);
    try {
      const res = await api.testChannel({
        name: name.trim() || handleOrUrl.trim(),
        platform,
        handle_or_url: handleOrUrl.trim(),
        custom_feed_url: customFeedUrl.trim(),
        fallback_google_news: fallbackGnews,
      });
      setTestResult(res);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setTesting(false);
    }
  };

  const handleSaveChannel = async () => {
    if (!name.trim() || !handleOrUrl.trim()) {
      setError('頻道名稱與來源帳號／網址為必填');
      return;
    }
    if (selectedCats.length === 0) {
      setError('請至少選擇一個分類');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const payload = {
        name: name.trim(),
        platform,
        handle_or_url: handleOrUrl.trim(),
        custom_feed_url: customFeedUrl.trim(),
        categories: selectedCats,
        is_vip: isVip,
        notify_on_new: notifyOnNew,
        include_replies: includeReplies,
        include_reposts: includeReposts,
        include_short_posts: includeShortPosts,
        fallback_google_news: fallbackGnews,
      };
      if (editingId !== null) {
        await api.updateChannel(editingId, payload);
      } else {
        const created = await api.createChannel(payload);
        // Immediately sync the new channel so content shows up fast
        api.triggerChannelSync(created.id).then(() => onRefreshAll()).catch(() => {});
      }
      await onRefreshAll();
      resetForm();
      setTab('list');
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const handleAddCategory = async () => {
    if (!newCatSlug.trim() || !newCatName.trim()) return;
    setError('');
    try {
      await api.createCategory({
        slug: newCatSlug.trim().toLowerCase(),
        name: newCatName.trim(),
        color: newCatColor,
        sort_order: 50,
      });
      setNewCatSlug('');
      setNewCatName('');
      await onRefreshAll();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const handleAddKeyword = async (kind: 'highlight' | 'mute') => {
    if (!settings) return;
    const raw = (kind === 'highlight' ? hlInput : muteInput).trim();
    if (!raw) return;
    const field = kind === 'highlight' ? 'highlight_keywords' : 'mute_keywords';
    const next = Array.from(new Set([...settings[field], raw]));
    const updated = await api.updateSettings({ [field]: next });
    onSettingsUpdated(updated);
    if (kind === 'highlight') setHlInput('');
    else setMuteInput('');
  };

  const handleRemoveKeyword = async (kind: 'highlight' | 'mute', kw: string) => {
    if (!settings) return;
    const field = kind === 'highlight' ? 'highlight_keywords' : 'mute_keywords';
    const next = settings[field].filter((x) => x !== kw);
    const updated = await api.updateSettings({ [field]: next });
    onSettingsUpdated(updated);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-sm p-3 sm:p-6">
      <div className="flex max-h-[90vh] w-full max-w-4xl flex-col rounded-2xl border border-line bg-surface shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
          <div>
            <h2 className="text-base font-bold text-ink">頻道、分類與過濾規則管理</h2>
            <p className="text-[11px] text-subtle">100% 免費可擴充外掛架構 · 支援單頻道多分類與降噪微調</p>
          </div>
          <button onClick={onClose} className="rounded-lg p-1.5 text-muted hover:bg-elevated hover:text-ink">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex gap-1 border-b border-line bg-elevated/40 px-5 pt-2">
          {(
            [
              ['list', `已追蹤頻道 (${channels.length})`],
              ['add', editingId !== null ? '編輯頻道' : '新增頻道 / 外掛'],
              ['rules', '分類與關鍵字規則'],
            ] as Array<[typeof tab, string]>
          ).map(([id, label]) => (
            <button
              key={id}
              onClick={() => {
                if (id !== 'add' && editingId !== null) resetForm();
                setTab(id);
                setError('');
              }}
              className={`rounded-t-lg border-x border-t px-3.5 py-2 text-xs font-medium transition ${
                tab === id
                  ? 'border-line bg-surface text-pulse'
                  : 'border-transparent text-muted hover:text-ink'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {error && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-400">
              {error}
            </div>
          )}

          {tab === 'list' && (
            <div className="space-y-2">
              {channels.map((ch) => {
                const badge = platformBadge(ch.platform);
                return (
                  <div
                    key={ch.id}
                    className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-elevated/35 p-3 ${
                      !ch.enabled ? 'opacity-60' : ''
                    }`}
                  >
                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className={`h-2 w-2 rounded-full ${statusDotClass(ch.last_status)}`} />
                        <span className={`rounded border px-1 py-0 text-[9px] font-bold leading-4 ${badge.className}`}>
                          {badge.label}
                        </span>
                        <span className="text-sm font-semibold text-ink">{ch.name}</span>
                        {ch.is_vip && (
                          <span className="rounded-full bg-vip/15 border border-vip/30 px-1.5 py-0.5 text-[10px] text-vip">
                            VIP
                          </span>
                        )}
                        {ch.categories.map((slug) => {
                          const cat = categories.find((c) => c.slug === slug);
                          return (
                            <span
                              key={slug}
                              className={`rounded-full border px-1.5 py-0.5 text-[10px] ${categoryColorClass(
                                cat?.color || 'slate'
                              )}`}
                            >
                              {cat?.name || slug}
                            </span>
                          );
                        })}
                      </div>
                      <div className="text-[11px] text-subtle truncate">
                        {ch.handle_or_url} · {statusLabel(ch.last_status)}
                        {ch.last_provider ? ` (${ch.last_provider})` : ''} · 上次同步：{formatRelativeTime(ch.last_sync_at)} · 共 {ch.post_count} 則
                      </div>
                      {ch.last_error && (
                        <div className="flex items-center gap-1 text-[11px] text-amber-400">
                          <AlertTriangle className="h-3 w-3 shrink-0" />
                          <span className="truncate">{ch.last_error}</span>
                        </div>
                      )}
                    </div>

                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={async () => {
                          await api.updateChannel(ch.id, { is_vip: !ch.is_vip });
                          await onRefreshAll();
                        }}
                        className={`rounded-lg border p-1.5 transition ${
                          ch.is_vip
                            ? 'border-vip/40 bg-vip/15 text-vip'
                            : 'border-line bg-surface text-subtle hover:text-ink'
                        }`}
                        title="切換 VIP"
                      >
                        <Crown className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={async () => {
                          await api.updateChannel(ch.id, { enabled: !ch.enabled });
                          await onRefreshAll();
                        }}
                        className="rounded-lg border border-line bg-surface p-1.5 text-muted hover:text-ink"
                        title={ch.enabled ? '暫停同步' : '啟用同步'}
                      >
                        {ch.enabled ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5 text-emerald-400" />}
                      </button>
                      <button
                        onClick={() => startEdit(ch)}
                        className="rounded-lg border border-line bg-surface px-2.5 py-1.5 text-[11px] text-ink hover:border-pulse/60"
                      >
                        編輯
                      </button>
                      <button
                        onClick={async () => {
                          if (confirm(`確定要刪除「${ch.name}」與其已收錄貼文嗎？`)) {
                            await api.deleteChannel(ch.id);
                            await onRefreshAll();
                          }
                        }}
                        className="rounded-lg border border-line bg-surface p-1.5 text-muted hover:border-rose-500/50 hover:text-rose-400"
                        title="刪除頻道"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {tab === 'add' && (
            <div className="space-y-4">
              {/* Platform picker */}
              <div className="space-y-2">
                <label className="text-xs font-semibold text-ink">1. 選擇來源平台</label>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                  {activePlatforms.map((p) => (
                    <button
                      key={p.platform}
                      type="button"
                      onClick={() => setPlatform(p.platform)}
                      className={`text-left rounded-xl border p-3 transition ${
                        platform === p.platform
                          ? 'border-pulse bg-pulse/10'
                          : 'border-line bg-elevated/40 hover:border-pulse/40'
                      }`}
                    >
                      <div className="text-xs font-bold text-ink">{p.display_name}</div>
                      <div className="mt-1 text-[11px] text-muted leading-snug">{p.description}</div>
                    </button>
                  ))}
                </div>
                {plannedPlatforms.length > 0 && (
                  <div className="pt-1">
                    <div className="text-[10px] text-subtle mb-1.5">後續可擴充外掛預留（不需重構核心）：</div>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                      {plannedPlatforms.map((p) => (
                        <div
                          key={p.platform}
                          className="rounded-lg border border-dashed border-line bg-elevated/20 px-2.5 py-2 opacity-65"
                        >
                          <div className="text-[11px] font-medium text-muted">{p.display_name}</div>
                          <div className="text-[10px] text-subtle">預留擴充</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-ink mb-1">頻道顯示名稱</label>
                  <input
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="例如：ESPN NFL、CPBL 中華職棒"
                    className="w-full rounded-lg border border-line bg-elevated px-3 py-2 text-xs text-ink focus:border-pulse focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-ink mb-1">
                    {selectedPlatformInfo?.input_label || 'Handle / URL'}
                  </label>
                  <input
                    value={handleOrUrl}
                    onChange={(e) => setHandleOrUrl(e.target.value)}
                    placeholder={selectedPlatformInfo?.input_placeholder || ''}
                    className="w-full rounded-lg border border-line bg-elevated px-3 py-2 text-xs text-ink focus:border-pulse focus:outline-none"
                  />
                  {selectedPlatformInfo?.input_help && (
                    <p className="mt-1 text-[10px] text-subtle">{selectedPlatformInfo.input_help}</p>
                  )}
                </div>
              </div>

              {selectedPlatformInfo?.supports_custom_feed && (
                <div>
                  <label className="block text-xs font-medium text-ink mb-1">
                    自訂免費 RSS Bridge 網址（選填）
                  </label>
                  <input
                    value={customFeedUrl}
                    onChange={(e) => setCustomFeedUrl(e.target.value)}
                    placeholder="例如你自架的 RSSHub / Nitter RSS 網址"
                    className="w-full rounded-lg border border-line bg-elevated px-3 py-2 text-xs text-ink focus:border-pulse focus:outline-none"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-ink mb-1.5">分類標籤（可多選）</label>
                <div className="flex flex-wrap gap-2">
                  {categories.map((cat) => {
                    const active = selectedCats.includes(cat.slug);
                    return (
                      <button
                        key={cat.slug}
                        type="button"
                        onClick={() => toggleCat(cat.slug)}
                        className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
                          active
                            ? `${categoryColorClass(cat.color)} ring-1 ring-current`
                            : 'border-line bg-elevated/40 text-muted hover:text-ink'
                        }`}
                      >
                        {cat.name}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 rounded-xl border border-line bg-elevated/30 p-3 text-xs">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={isVip} onChange={(e) => setIsVip(e.target.checked)} />
                  <span>設為 VIP 人物（高頻同步）</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={notifyOnNew} onChange={(e) => setNotifyOnNew(e.target.checked)} />
                  <span>允許桌面通知</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={fallbackGnews} onChange={(e) => setFallbackGnews(e.target.checked)} />
                  <span>受限時啟用 Google News 備援</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={includeReplies} onChange={(e) => setIncludeReplies(e.target.checked)} />
                  <span>顯示純 @回覆</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={includeReposts} onChange={(e) => setIncludeReposts(e.target.checked)} />
                  <span>顯示純轉推</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={includeShortPosts} onChange={(e) => setIncludeShortPosts(e.target.checked)} />
                  <span>顯示超短貼文</span>
                </label>
              </div>

              {/* Test fetch preview */}
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={handleTest}
                  disabled={testing}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-elevated px-3 py-2 text-xs font-medium text-ink hover:border-pulse/60 disabled:opacity-50"
                >
                  <FlaskConical className="h-3.5 w-3.5 text-pulse" />
                  {testing ? '測試抓取中…' : '測試抓取預覽'}
                </button>
                <button
                  type="button"
                  onClick={handleSaveChannel}
                  disabled={saving}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
                >
                  {saving ? '儲存中…' : editingId !== null ? '儲存變更' : '新增並立即同步'}
                </button>
                {editingId !== null && (
                  <button
                    type="button"
                    onClick={() => {
                      resetForm();
                      setTab('list');
                    }}
                    className="rounded-lg px-3 py-2 text-xs text-muted hover:text-ink"
                  >
                    取消編輯
                  </button>
                )}
              </div>

              {testResult && (
                <div
                  className={`rounded-xl border p-3 text-xs space-y-2 ${
                    testResult.ok
                      ? testResult.status === 'degraded'
                        ? 'border-amber-500/40 bg-amber-500/10'
                        : 'border-emerald-500/40 bg-emerald-500/10'
                      : 'border-rose-500/40 bg-rose-500/10'
                  }`}
                >
                  <div className="flex items-center gap-2 font-semibold">
                    {testResult.ok ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                    ) : (
                      <AlertTriangle className="h-4 w-4 text-rose-400" />
                    )}
                    <span>
                      狀態：{statusLabel(testResult.status)} · 來源：{testResult.provider_used} · 抓到 {testResult.total_found} 則
                    </span>
                  </div>
                  {testResult.error_message && (
                    <div className="text-amber-300">{testResult.error_message}</div>
                  )}
                  {testResult.previews.map((pv, i) => (
                    <div key={i} className="rounded-lg border border-line bg-surface/80 p-2 space-y-0.5">
                      <div className="font-semibold text-ink">{pv.title || pv.author_name}</div>
                      <div className="text-[11px] text-muted line-clamp-2">{pv.content_text}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {tab === 'rules' && (
            <div className="space-y-6">
              {/* Custom Categories */}
              <div className="space-y-2.5">
                <h3 className="text-sm font-semibold text-ink">分類管理</h3>
                <div className="flex flex-wrap gap-2">
                  {categories.map((cat) => (
                    <div
                      key={cat.slug}
                      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs ${categoryColorClass(
                        cat.color
                      )}`}
                    >
                      <span>{cat.name}</span>
                      <span className="opacity-65 text-[10px]">({cat.slug})</span>
                      {!cat.is_system && (
                        <button
                          onClick={async () => {
                            await api.deleteCategory(cat.slug);
                            await onRefreshAll();
                          }}
                          className="ml-1 hover:text-rose-400"
                          title="刪除自訂分類"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      )}
                    </div>
                  ))}
                </div>
                <div className="flex flex-wrap gap-2 pt-1">
                  <input
                    value={newCatSlug}
                    onChange={(e) => setNewCatSlug(e.target.value)}
                    placeholder="英文代號 (如 tech)"
                    className="w-40 rounded-lg border border-line bg-elevated px-2.5 py-1.5 text-xs text-ink"
                  />
                  <input
                    value={newCatName}
                    onChange={(e) => setNewCatName(e.target.value)}
                    placeholder="顯示名稱 (如 科技)"
                    className="w-40 rounded-lg border border-line bg-elevated px-2.5 py-1.5 text-xs text-ink"
                  />
                  <select
                    value={newCatColor}
                    onChange={(e) => setNewCatColor(e.target.value)}
                    className="rounded-lg border border-line bg-elevated px-2 py-1.5 text-xs text-ink"
                  >
                    {COLOR_OPTIONS.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                  <button
                    onClick={handleAddCategory}
                    className="inline-flex items-center gap-1 rounded-lg bg-elevated border border-line px-3 py-1.5 text-xs font-medium text-ink hover:border-pulse"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    新增分類
                  </button>
                </div>
              </div>

              {/* Highlight Keywords */}
              {settings && (
                <div className="space-y-2.5 pt-4 border-t border-line">
                  <h3 className="text-sm font-semibold text-vip">高亮關鍵字（命中時加標籤並可觸發桌面通知）</h3>
                  <div className="flex flex-wrap gap-1.5">
                    {settings.highlight_keywords.map((kw) => (
                      <span
                        key={kw}
                        className="inline-flex items-center gap-1 rounded-full border border-vip/30 bg-vip/15 px-2.5 py-1 text-xs text-vip"
                      >
                        {kw}
                        <button onClick={() => handleRemoveKeyword('highlight', kw)} className="hover:text-ink">
                          <X className="h-3 w-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    <input
                      value={hlInput}
                      onChange={(e) => setHlInput(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && handleAddKeyword('highlight')}
                      placeholder="新增高亮詞（如 NVDA、大谷翔平、CPI）"
                      className="flex-1 max-w-sm rounded-lg border border-line bg-elevated px-3 py-1.5 text-xs text-ink"
                    />
                    <button
                      onClick={() => handleAddKeyword('highlight')}
                      className="rounded-lg border border-vip/40 bg-vip/15 px-3 py-1.5 text-xs font-medium text-vip"
                    >
                      新增
                    </button>
                  </div>
                </div>
              )}

              {/* Mute Keywords */}
              {settings && (
                <div className="space-y-2.5 pt-4 border-t border-line">
                  <h3 className="text-sm font-semibold text-ink">靜音關鍵字（命中時自動歸入已過濾雜訊）</h3>
                  <div className="flex flex-wrap gap-1.5">
                    {settings.mute_keywords.length === 0 && (
                      <span className="text-xs text-subtle">尚未設定靜音關鍵字</span>
                    )}
                    {settings.mute_keywords.map((kw) => (
                      <span
                        key={kw}
                        className="inline-flex items-center gap-1 rounded-full border border-line bg-elevated px-2.5 py-1 text-xs text-muted"
                      >
                        {kw}
                        <button onClick={() => handleRemoveKeyword('mute', kw)} className="hover:text-rose-400">
                          <X className="h-3 w-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    <input
                      value={muteInput}
                      onChange={(e) => setMuteInput(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && handleAddKeyword('mute')}
                      placeholder="新增靜音詞（如 giveaway、promo）"
                      className="flex-1 max-w-sm rounded-lg border border-line bg-elevated px-3 py-1.5 text-xs text-ink"
                    />
                    <button
                      onClick={() => handleAddKeyword('mute')}
                      className="rounded-lg border border-line bg-elevated px-3 py-1.5 text-xs font-medium text-ink"
                    >
                      新增
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
