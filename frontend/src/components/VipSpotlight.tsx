import React from 'react';
import type { VipSpotlightItem } from '../types';
import { formatRelativeTime, statusDotClass } from '../utils';

interface VipSpotlightProps {
  items: VipSpotlightItem[];
  selectedChannelId: number | null;
  onSelectChannel: (channelId: number) => void;
}

export const VipSpotlight: React.FC<VipSpotlightProps> = ({
  items,
  selectedChannelId,
  onSelectChannel,
}) => {
  if (!items.length) return null;

  return (
    <section className="grid grid-cols-1 md:grid-cols-2 gap-x-8 gap-y-2 border-b border-line pb-3">
      {items.map((item) => {
        const p = item.latest_post;
        const active = selectedChannelId === item.channel_id;
        const snippet = p
          ? (p.content_zh || p.title || p.content_text || '').replace(/\s+/g, ' ').trim()
          : '';
        return (
          <button
            key={item.channel_id}
            onClick={() => onSelectChannel(item.channel_id)}
            className={`group flex items-baseline gap-2.5 text-left py-1 min-w-0 transition ${
              active ? 'text-vip' : 'text-ink'
            }`}
            title={snippet}
          >
            <span className="inline-flex shrink-0 items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-vip">
              <span className={`h-1.5 w-1.5 rounded-full ${statusDotClass(item.last_status)}`} />
              {item.channel_name}
            </span>
            <span className="flex-1 min-w-0 truncate font-editorial text-[13px] text-muted group-hover:text-ink transition">
              {snippet || '尚無最新電訊…'}
            </span>
            <span className="shrink-0 text-[10px] text-subtle">
              {p ? formatRelativeTime(p.published_at) : ''}
            </span>
          </button>
        );
      })}
    </section>
  );
};
