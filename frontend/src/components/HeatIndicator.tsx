import React from 'react';
import type { Post } from '../types';

interface HeatIndicatorProps {
  post: Post;
}

export const HeatIndicator: React.FC<HeatIndicatorProps> = ({ post }) => {
  const level = Math.max(1, Math.min(4, post.heat_level || 1));
  const label =
    post.heat_label ||
    (level === 4 ? '全球焦點' : level === 3 ? '高度關注' : level === 2 ? '熱門話題' : '一般動態');
  const title = `關注熱度 ${level}/4 (${post.heat_score ?? 0} 分)${
    post.heat_reason ? `\n依據：${post.heat_reason}` : ''
  }`;

  const colorClass =
    level === 4
      ? 'text-vip font-medium'
      : level === 3
      ? 'text-amber-700 dark:text-amber-400/90 font-medium'
      : level === 2
      ? 'text-pulse'
      : 'text-subtle';

  return (
    <span
      className={`inline-flex items-center gap-1.5 text-[10px] tracking-wide ${colorClass}`}
      title={title}
    >
      <span className="inline-flex items-center gap-[2px]" aria-label={`熱度等級 ${level} / 4`}>
        {[1, 2, 3, 4].map((dot) => (
          <span
            key={dot}
            className={`h-[5px] w-[5px] rounded-full ${
              dot <= level ? 'bg-current' : 'bg-line opacity-70'
            }`}
          />
        ))}
      </span>
      <span>{label}</span>
    </span>
  );
};
