import React, { useState } from 'react';
import {
  AlertTriangle,
  Bookmark,
  CheckCircle2,
  Circle,
  ExternalLink,
  Filter,
  Languages,
  MessageSquare,
  Sparkles,
} from 'lucide-react';
import type { Category, Post, ReadingMode } from '../types';
import {
  categoryColorClass,
  formatRelativeTime,
  formatTaipeiExact,
  platformBadge,
} from '../utils';

interface PostCardProps {
  post: Post;
  readingMode: ReadingMode;
  categoriesMap: Record<string, Category>;
  aiEnabled: boolean;
  onPatch: (id: number, payload: { is_read?: boolean; is_bookmarked?: boolean; bookmark_note?: string }) => Promise<void>;
  onRetryTranslate: (id: number) => Promise<void>;
  onAiExplain: (id: number) => Promise<void>;
  onSelectChannel: (channelId: number) => void;
}

export const PostCard: React.FC<PostCardProps> = ({
  post,
  readingMode,
  categoriesMap,
  aiEnabled,
  onPatch,
  onRetryTranslate,
  onAiExplain,
  onSelectChannel,
}) => {
  const [showNoteEditor, setShowNoteEditor] = useState(Boolean(post.bookmark_note));
  const [noteDraft, setNoteDraft] = useState(post.bookmark_note);
  const [savingNote, setSavingNote] = useState(false);
  const [translating, setTranslating] = useState(false);
  const [explaining, setExplaining] = useState(false);
  const [showOriginalExpanded, setShowOriginalExpanded] = useState(false);

  const badge = platformBadge(post.channel_platform);
  const isNoise = post.noise_flag !== 'none';
  const hasZh = Boolean(post.content_zh && post.content_zh.trim());

  const originalBlock = (
    <div className="space-y-1">
      {post.title && (
        <h3 className="text-[15px] font-semibold leading-snug text-ink">
          <a href={post.url} target="_blank" rel="noreferrer" className="hover:text-pulse transition">
            {post.title}
          </a>
        </h3>
      )}
      {post.content_text && post.content_text !== post.title && (
        <p className="text-xs leading-relaxed text-muted whitespace-pre-line break-words">
          {post.content_text.length > 520 ? `${post.content_text.slice(0, 520)}…` : post.content_text}
        </p>
      )}
    </div>
  );

  const zhBlock = hasZh ? (
    <div className="rounded-lg border border-pulse/20 bg-pulse/5 px-3 py-2 text-sm leading-relaxed text-ink whitespace-pre-line break-words">
      {post.content_zh}
    </div>
  ) : null;

  const handleSaveNote = async () => {
    setSavingNote(true);
    try {
      await onPatch(post.id, { bookmark_note: noteDraft, is_bookmarked: true });
    } finally {
      setSavingNote(false);
    }
  };

  const handleTranslate = async () => {
    setTranslating(true);
    try {
      await onRetryTranslate(post.id);
    } finally {
      setTranslating(false);
    }
  };

  const handleExplain = async () => {
    setExplaining(true);
    try {
      await onAiExplain(post.id);
    } finally {
      setExplaining(false);
    }
  };

  return (
    <article
      className={`rounded-xl border p-4 transition ${
        isNoise
          ? 'border-line/60 bg-surface/50 opacity-75'
          : post.is_read
          ? 'border-line/70 bg-surface/80'
          : 'border-line bg-surface shadow-sm hover:border-pulse/40'
      }`}
    >
      {/* Header */}
      <div className="flex flex-wrap items-center gap-2 mb-2.5">
        <span className={`rounded border px-1.5 py-0.5 text-[10px] font-bold leading-none ${badge.className}`}>
          {badge.label}
        </span>

        <button
          onClick={() => onSelectChannel(post.channel_id)}
          className="text-xs font-semibold text-ink hover:text-pulse transition"
        >
          {post.channel_name}
        </button>

        {post.author_handle && post.author_handle !== post.channel_name && (
          <span className="text-[11px] text-subtle truncate max-w-[160px]">{post.author_handle}</span>
        )}

        {post.channel_is_vip && (
          <span className="rounded-full bg-vip/15 border border-vip/30 px-1.5 py-0.5 text-[10px] font-semibold text-vip">
            VIP
          </span>
        )}

        {post.categories.map((slug) => {
          const cat = categoriesMap[slug];
          return (
            <span
              key={slug}
              className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${categoryColorClass(
                cat?.color || 'slate'
              )}`}
            >
              {cat?.name || slug}
            </span>
          );
        })}

        {post.is_fallback_coverage && (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 border border-amber-500/30 px-2 py-0.5 text-[10px] font-medium text-amber-400">
            <AlertTriangle className="h-3 w-3" />
            間接報導備援
          </span>
        )}

        {isNoise && (
          <span className="inline-flex items-center gap-1 rounded-full bg-elevated border border-line px-2 py-0.5 text-[10px] text-muted">
            <Filter className="h-2.5 w-2.5" />
            已過濾：{post.noise_reason || post.noise_flag}
          </span>
        )}

        <span
          className="ml-auto text-[11px] text-subtle shrink-0"
          title={`台北時間：${formatTaipeiExact(post.published_at)}`}
        >
          {formatRelativeTime(post.published_at)}
        </span>
      </div>

      {/* Matched Highlights */}
      {post.matched_highlights.length > 0 && (
        <div className="flex flex-wrap gap-1.5 mb-2.5">
          {post.matched_highlights.map((kw) => (
            <span
              key={kw}
              className="inline-flex items-center gap-1 rounded bg-vip/15 border border-vip/30 px-1.5 py-0.5 text-[10px] font-semibold text-vip"
            >
              <Sparkles className="h-2.5 w-2.5" />
              {kw}
            </span>
          ))}
        </div>
      )}

      {/* Content respecting readingMode */}
      <div className="space-y-2.5">
        {readingMode === 'bilingual' && (
          <>
            {zhBlock}
            {originalBlock}
          </>
        )}
        {readingMode === 'zh_first' && (
          <>
            {hasZh ? (
              <>
                {zhBlock}
                <button
                  onClick={() => setShowOriginalExpanded((v) => !v)}
                  className="text-[11px] text-subtle hover:text-ink"
                >
                  {showOriginalExpanded ? '收合原文' : '展開原文'}
                </button>
                {showOriginalExpanded && originalBlock}
              </>
            ) : (
              originalBlock
            )}
          </>
        )}
        {readingMode === 'original_first' && (
          <>
            {originalBlock}
            {zhBlock}
          </>
        )}
      </div>

      {/* Media Thumbnails */}
      {post.media_urls.length > 0 && (
        <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
          {post.media_urls.slice(0, 3).map((u, i) => (
            <a key={i} href={post.url} target="_blank" rel="noreferrer" className="shrink-0">
              <img
                src={u}
                alt=""
                loading="lazy"
                referrerPolicy="no-referrer"
                className="h-32 w-auto max-w-[260px] rounded-lg border border-line object-cover bg-elevated"
                onLoad={(e) => {
                  const img = e.currentTarget as HTMLImageElement;
                  if (img.naturalWidth === 0) img.style.display = 'none';
                }}
                onError={(e) => {
                  (e.currentTarget as HTMLImageElement).style.display = 'none';
                }}
              />
            </a>
          ))}
        </div>
      )}

      {/* AI Insight */}
      {post.ai_insight_zh && (
        <div className="mt-3 rounded-lg border border-cyan-500/30 bg-cyan-500/5 p-3 text-xs leading-relaxed text-ink whitespace-pre-line">
          <div className="flex items-center gap-1 text-[10px] font-semibold text-pulse mb-1">
            <Sparkles className="h-3 w-3" />
            Gemini 脈絡解讀
          </div>
          {post.ai_insight_zh}
        </div>
      )}

      {/* Bookmark note editor */}
      {showNoteEditor && (
        <div className="mt-3 rounded-lg border border-line bg-elevated/60 p-2.5 space-y-2">
          <textarea
            rows={2}
            value={noteDraft}
            onChange={(e) => setNoteDraft(e.target.value)}
            placeholder="寫下這則動態的個人觀察或筆記…"
            className="w-full rounded bg-surface border border-line px-2.5 py-1.5 text-xs text-ink placeholder:text-subtle focus:border-pulse focus:outline-none"
          />
          <div className="flex justify-end gap-2">
            <button
              onClick={() => setShowNoteEditor(false)}
              className="rounded px-2 py-1 text-[11px] text-muted hover:text-ink"
            >
              收合
            </button>
            <button
              onClick={handleSaveNote}
              disabled={savingNote}
              className="rounded bg-pulse/20 border border-pulse/40 px-2.5 py-1 text-[11px] font-medium text-pulse hover:bg-pulse/30 disabled:opacity-50"
            >
              {savingNote ? '儲存中…' : '儲存筆記'}
            </button>
          </div>
        </div>
      )}

      {/* Action Footer */}
      <div className="mt-3 pt-2.5 border-t border-line/60 flex flex-wrap items-center gap-3 text-[11px] text-muted">
        <button
          onClick={() => onPatch(post.id, { is_read: !post.is_read })}
          className="inline-flex items-center gap-1 hover:text-ink transition"
        >
          {post.is_read ? (
            <>
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
              已讀
            </>
          ) : (
            <>
              <Circle className="h-3.5 w-3.5" />
              標為已讀
            </>
          )}
        </button>

        <button
          onClick={() => {
            const next = !post.is_bookmarked;
            onPatch(post.id, { is_bookmarked: next });
            if (next) setShowNoteEditor(true);
          }}
          className={`inline-flex items-center gap-1 transition ${
            post.is_bookmarked ? 'text-vip font-medium' : 'hover:text-ink'
          }`}
        >
          <Bookmark className={`h-3.5 w-3.5 ${post.is_bookmarked ? 'fill-current' : ''}`} />
          {post.is_bookmarked ? '已收藏' : '收藏'}
        </button>

        <button
          onClick={() => setShowNoteEditor((v) => !v)}
          className="inline-flex items-center gap-1 hover:text-ink transition"
        >
          <MessageSquare className="h-3.5 w-3.5" />
          {post.bookmark_note ? '編輯筆記' : '筆記'}
        </button>

        {post.translation_status !== 'skipped' && (
          <button
            onClick={handleTranslate}
            disabled={translating}
            className="inline-flex items-center gap-1 hover:text-pulse transition disabled:opacity-50"
          >
            <Languages className="h-3.5 w-3.5" />
            {translating ? '翻譯中…' : hasZh ? '重譯' : '翻成繁中'}
          </button>
        )}

        {aiEnabled && (
          <button
            onClick={handleExplain}
            disabled={explaining}
            className="inline-flex items-center gap-1 hover:text-pulse transition disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {explaining ? '解讀中…' : 'AI 解讀'}
          </button>
        )}

        <a
          href={post.url}
          target="_blank"
          rel="noreferrer"
          className="ml-auto inline-flex items-center gap-1 hover:text-pulse transition"
        >
          原文連結
          <ExternalLink className="h-3 w-3" />
        </a>
      </div>
    </article>
  );
};
