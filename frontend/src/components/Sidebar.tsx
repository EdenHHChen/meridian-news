import React from 'react';
import {
  Bookmark,
  Crown,
  Inbox,
  Newspaper,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import type { Category, Channel } from '../types';
import { platformBadge, statusDotClass, statusLabel } from '../utils';

export type QuickView = 'all' | 'unread' | 'bookmarked' | 'highlighted';

interface SidebarProps {
  open: boolean;
  quickView: QuickView;
  onSelectQuickView: (view: QuickView) => void;
  selectedChannelId: number | null;
  onSelectChannel: (channelId: number | null) => void;
  categories: Category[];
  channels: Channel[];
  totalUnread: number;
  totalBookmarked: number;
  totalHighlighted: number;
  syncingChannelId: number | null;
  onSyncChannel: (channelId: number) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  open,
  quickView,
  onSelectQuickView,
  selectedChannelId,
  onSelectChannel,
  categories,
  channels,
  totalUnread,
  totalBookmarked,
  totalHighlighted,
  syncingChannelId,
  onSyncChannel,
}) => {
  if (!open) return null;

  const vipChannels = channels.filter((c) => c.is_vip);

  const renderChannelRow = (ch: Channel) => {
    const active = selectedChannelId === ch.id;
    const badge = platformBadge(ch.platform);
    const tip = `${statusLabel(ch.last_status)}${ch.last_provider ? ` (${ch.last_provider})` : ''}${
      ch.last_error ? `\n${ch.last_error}` : ''
    }`;
    return (
      <div
        key={ch.id}
        className={`group flex items-center gap-2 rounded-lg px-2 py-1.5 text-xs transition cursor-pointer ${
          active ? 'bg-pulse/15 text-ink border border-pulse/30' : 'text-muted hover:bg-elevated hover:text-ink border border-transparent'
        } ${!ch.enabled ? 'opacity-50' : ''}`}
        onClick={() => onSelectChannel(active ? null : ch.id)}
        title={tip}
      >
        <span className={`h-2 w-2 shrink-0 rounded-full ${statusDotClass(ch.last_status)}`} />
        <span
          className={`shrink-0 rounded border px-1 py-0 text-[9px] font-bold leading-4 ${badge.className}`}
        >
          {badge.label}
        </span>
        <span className="truncate flex-1 font-medium">{ch.name}</span>
        {ch.unread_count > 0 && (
          <span className="rounded-full bg-elevated px-1.5 py-0.5 text-[10px] font-semibold text-pulse">
            {ch.unread_count}
          </span>
        )}
        <button
          onClick={(e) => {
            e.stopPropagation();
            onSyncChannel(ch.id);
          }}
          className="hidden shrink-0 rounded p-0.5 text-subtle hover:bg-surface hover:text-pulse group-hover:block"
          title={`立即同步 ${ch.name}`}
        >
          <RefreshCw className={`h-3 w-3 ${syncingChannelId === ch.id ? 'animate-spin text-pulse' : ''}`} />
        </button>
      </div>
    );
  };

  return (
    <aside className="w-64 shrink-0 border-r border-line bg-surface/60 overflow-y-auto h-[calc(100vh-3.5rem)] sticky top-14 p-3 space-y-5">
      {/* Quick Views */}
      <div className="space-y-1">
        <div className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-subtle">
          快速視圖
        </div>
        {(
          [
            ['all', '全部動態', Newspaper, null],
            ['unread', '未讀訊息', Inbox, totalUnread],
            ['highlighted', '高亮命中', Sparkles, totalHighlighted],
            ['bookmarked', '收藏書籤', Bookmark, totalBookmarked],
          ] as Array<[QuickView, string, React.ComponentType<{ className?: string }>, number | null]>
        ).map(([view, label, Icon, count]) => {
          const active = selectedChannelId === null && quickView === view;
          return (
            <button
              key={view}
              onClick={() => {
                onSelectChannel(null);
                onSelectQuickView(view);
              }}
              className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                active ? 'bg-elevated text-ink border border-line' : 'text-muted hover:bg-elevated/60 hover:text-ink border border-transparent'
              }`}
            >
              <Icon className={`h-3.5 w-3.5 ${active ? 'text-pulse' : 'text-subtle'}`} />
              <span className="flex-1 text-left">{label}</span>
              {count !== null && count > 0 && (
                <span className="rounded-full bg-surface px-1.5 py-0.5 text-[10px] text-muted border border-line">
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* VIP Channels */}
      {vipChannels.length > 0 && (
        <div className="space-y-1">
          <div className="flex items-center gap-1.5 px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-vip">
            <Crown className="h-3 w-3" />
            VIP 追蹤人物
          </div>
          {vipChannels.map(renderChannelRow)}
        </div>
      )}

      {/* Categories */}
      {categories.map((cat) => {
        const catChannels = channels.filter((c) => c.categories.includes(cat.slug) && !c.is_vip);
        if (catChannels.length === 0) return null;
        return (
          <div key={cat.slug} className="space-y-1">
            <div className="flex items-center justify-between px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-subtle">
              <span>{cat.name}</span>
              {cat.unread_count > 0 && <span className="text-[10px] text-muted">{cat.unread_count}</span>}
            </div>
            {catChannels.map(renderChannelRow)}
          </div>
        );
      })}
    </aside>
  );
};
