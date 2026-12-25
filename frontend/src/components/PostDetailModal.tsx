import React, { useEffect } from 'react';
import { X } from 'lucide-react';
import type { Category, Post, ReadingMode } from '../types';
import { PostCard } from './PostCard';

interface PostDetailModalProps {
  post: Post | null;
  readingMode: ReadingMode;
  categoriesMap: Record<string, Category>;
  aiEnabled: boolean;
  onClose: () => void;
  onPatch: (id: number, payload: { is_read?: boolean; is_bookmarked?: boolean; bookmark_note?: string }) => Promise<void>;
  onRetryTranslate: (id: number) => Promise<void>;
  onAiExplain: (id: number) => Promise<void>;
  onSelectChannel: (channelId: number) => void;
}

export const PostDetailModal: React.FC<PostDetailModalProps> = ({
  post,
  readingMode,
  categoriesMap,
  aiEnabled,
  onClose,
  onPatch,
  onRetryTranslate,
  onAiExplain,
  onSelectChannel,
}) => {
  useEffect(() => {
    if (!post) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [post, onClose]);

  if (!post) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-sm p-3 sm:p-6"
      onClick={onClose}
    >
      <div
        className="relative max-h-[88vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-line bg-canvas p-2 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          onClick={onClose}
          className="absolute right-3 top-3 z-10 rounded-full border border-line bg-surface p-1.5 text-muted hover:text-ink shadow"
          title="關閉 (Esc)"
        >
          <X className="h-4 w-4" />
        </button>
        <PostCard
          post={post}
          readingMode={readingMode}
          categoriesMap={categoriesMap}
          aiEnabled={aiEnabled}
          onPatch={onPatch}
          onRetryTranslate={onRetryTranslate}
          onAiExplain={onAiExplain}
          onSelectChannel={(id) => {
            onSelectChannel(id);
            onClose();
          }}
        />
      </div>
    </div>
  );
};
