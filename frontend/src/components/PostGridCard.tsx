import React from 'react';
import { Bookmark } from 'lucide-react';
import type { Post, ReadingMode } from '../types';
import { formatRelativeTime } from '../utils';
import { HeatIndicator } from './HeatIndicator';

interface PostGridCardProps {
  post: Post;
  readingMode: ReadingMode;
  onOpen: (post: Post) => void;
  onToggleBookmark: (e: React.MouseEvent, post: Post) => void;
}

export function getEditorialHeadline(post: Post, readingMode: ReadingMode): {
  headline: string;
  excerpt: string;
} {
  const hasZh = Boolean(post.content_zh && post.content_zh.trim());
  const zhLines = hasZh
    ? post.content_zh.trim().split('\n').map((s) => s.trim()).filter(Boolean)
    : [];
  const origHeadline = (post.title || post.content_text || '').trim().split('\n')[0].trim();
  const origExcerpt = (post.content_text || '').replace(/\s+/g, ' ').trim();

  if (readingMode === 'original_first') {
    return {
      headline: origHeadline || zhLines[0] || '（無標題）',
      excerpt: origExcerpt !== origHeadline ? origExcerpt : zhLines[0] || '',
    };
  }
  const headline = zhLines[0] || origHeadline || '（無標題）';
  const excerpt =
    zhLines.length > 1
      ? zhLines.slice(1).join(' ')
      : origHeadline && origHeadline !== headline
      ? origHeadline
      : origExcerpt !== headline
      ? origExcerpt
      : '';
  return { headline, excerpt };
}

export const PostGridCard: React.FC<PostGridCardProps> = ({
  post,
  readingMode,
  onOpen,
  onToggleBookmark,
}) => {
  const { headline } = getEditorialHeadline(post, readingMode);
  const isNoise = post.noise_flag !== 'none';

  return (
    <article
      onClick={() => onOpen(post)}
      className={`group flex h-full cursor-pointer flex-col justify-between border-b border-line py-4 transition ${
        isNoise ? 'opacity-60 hover:opacity-100' : ''
      }`}
    >
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-2 text-[10px] uppercase tracking-[0.14em] text-subtle">
          <span className={`truncate font-medium ${post.channel_is_vip ? 'text-vip' : ''}`}>
            {post.author_handle?.startsWith('延伸追蹤') ? post.author_handle : post.channel_name}
            {post.is_fallback_coverage ? ' · 備援' : ''}
          </span>
          <span className="shrink-0 normal-case tracking-normal">
            {formatRelativeTime(post.published_at)}
          </span>
        </div>

        <h3
          className={`font-editorial text-[16px] leading-[1.45] line-clamp-3 transition ${
            post.is_read
              ? 'font-medium text-muted group-hover:text-ink'
              : 'font-semibold text-ink group-hover:text-vip'
          }`}
        >
          {headline}
        </h3>
      </div>

      <div className="mt-2.5 flex items-center justify-between gap-2 text-[10px] text-subtle">
        <div className="flex items-center gap-2 min-w-0 truncate">
          <HeatIndicator post={post} />
          {isNoise && <span className="truncate">· 已過濾：{post.noise_flag}</span>}
        </div>
        <button
          onClick={(e) => onToggleBookmark(e, post)}
          className={`shrink-0 p-0.5 transition ${
            post.is_bookmarked ? 'text-vip' : 'opacity-0 group-hover:opacity-70 hover:!opacity-100 hover:text-ink'
          }`}
          title={post.is_bookmarked ? '取消收藏' : '收藏'}
        >
          <Bookmark className={`h-3.5 w-3.5 ${post.is_bookmarked ? 'fill-current' : ''}`} />
        </button>
      </div>
    </article>
  );
};
