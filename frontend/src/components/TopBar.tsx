import React from 'react';
import {
  Bookmark,
  Moon,
  RefreshCw,
  Search,
  Settings as SettingsIcon,
  SlidersHorizontal,
  Sun,
  X,
} from 'lucide-react';
import type { Category, ReadingMode, SyncStatus, ThemeMode } from '../types';

interface TopBarProps {
  categories: Category[];
  selectedCategory: string;
  unreadByCategory: Record<string, number>;
  onSelectCategory: (slug: string) => void;
  bookmarkedMode: boolean;
  totalBookmarked: number;
  onToggleBookmarkedMode: () => void;
  searchInputRef: React.RefObject<HTMLInputElement>;
  searchQuery: string;
  onSearchChange: (val: string) => void;
  readingMode: ReadingMode;
  onReadingModeChange: (mode: ReadingMode) => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  syncStatus: SyncStatus;
  onSyncAll: () => void;
  onOpenChannelManager: () => void;
  onOpenSettings: () => void;
}

function getEditorialDate(): string {
  return new Date().toLocaleDateString('zh-TW', {
    timeZone: 'Asia/Taipei',
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    weekday: 'long',
  });
}

export const TopBar: React.FC<TopBarProps> = ({
  categories,
  selectedCategory,
  unreadByCategory,
  onSelectCategory,
  bookmarkedMode,
  totalBookmarked,
  onToggleBookmarkedMode,
  searchInputRef,
  searchQuery,
  onSearchChange,
  readingMode,
  onReadingModeChange,
  theme,
  onToggleTheme,
  syncStatus,
  onSyncAll,
  onOpenChannelManager,
  onOpenSettings,
}) => {
  return (
    <header className="bg-canvas pt-3">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        {/* Top micro utility bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 pb-2 text-[11px] text-subtle">
          <div className="tracking-wide">{getEditorialDate()} · 台北版</div>

          <div className="flex items-center gap-3">
            {/* Compact search */}
            <div className="relative hidden sm:block w-40 md:w-48">
              <Search className="pointer-events-none absolute left-0 top-1/2 h-3 w-3 -translate-y-1/2 text-subtle" />
              <input
                ref={searchInputRef}
                type="text"
                value={searchQuery}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder="搜尋 (/)"
                className="w-full border-b border-line/80 bg-transparent py-0.5 pl-4 pr-4 text-[11px] text-ink placeholder:text-subtle focus:border-ink focus:outline-none"
              />
              {searchQuery && (
                <button
                  onClick={() => onSearchChange('')}
                  className="absolute right-0 top-1/2 -translate-y-1/2 text-subtle hover:text-ink"
                >
                  <X className="h-3 w-3" />
                </button>
              )}
            </div>

            {/* Reading mode minimal selector */}
            <div className="hidden md:flex items-center gap-2 border-r border-line pr-3">
              {(
                [
                  ['bilingual', '雙語'],
                  ['zh_first', '繁中'],
                  ['original_first', '原文'],
                ] as Array<[ReadingMode, string]>
              ).map(([mode, label]) => (
                <button
                  key={mode}
                  onClick={() => onReadingModeChange(mode)}
                  className={`transition ${
                    readingMode === mode
                      ? 'text-ink font-semibold underline underline-offset-4 decoration-vip'
                      : 'text-subtle hover:text-ink'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <button
              onClick={onToggleBookmarkedMode}
              className={`inline-flex items-center gap-1 transition ${
                bookmarkedMode ? 'text-vip font-semibold' : 'hover:text-ink'
              }`}
              title="收藏書籤"
            >
              <Bookmark className={`h-3.5 w-3.5 ${bookmarkedMode ? 'fill-current' : ''}`} />
              <span>書籤{totalBookmarked > 0 ? ` (${totalBookmarked})` : ''}</span>
            </button>

            <button
              onClick={onSyncAll}
              disabled={syncStatus.running}
              className="inline-flex items-center gap-1 hover:text-ink transition disabled:opacity-50"
              title="立即同步 (r)"
            >
              <RefreshCw className={`h-3 w-3 ${syncStatus.running ? 'animate-spin text-vip' : ''}`} />
              <span className="hidden sm:inline">{syncStatus.running ? '同步中' : '更新'}</span>
            </button>

            <button onClick={onOpenChannelManager} className="inline-flex items-center gap-1 hover:text-ink transition" title="管理頻道">
              <SlidersHorizontal className="h-3 w-3" />
              <span className="hidden sm:inline">頻道</span>
            </button>

            <button
              onClick={onToggleTheme}
              className="hover:text-ink transition"
              title={theme === 'light' ? '切換夜間深色閱讀' : '切換象牙米紙日間版'}
            >
              {theme === 'light' ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
            </button>

            <button onClick={onOpenSettings} className="hover:text-ink transition" title="設定">
              <SettingsIcon className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {/* Masthead */}
        <div className="border-t border-b border-ink/80 py-4 text-center">
          <button onClick={() => onSelectCategory('politics')} className="group inline-block">
            <h1 className="font-editorial text-3xl sm:text-5xl font-bold tracking-[0.2em] text-ink">
              MERIDIAN
            </h1>
            <div className="mt-1 text-[10px] uppercase tracking-[0.35em] text-subtle">
              Daily Review · 子午線日報
            </div>
          </button>
        </div>

        {/* Clean editorial tab navigation */}
        <nav className="flex items-center justify-center gap-6 sm:gap-10 border-b border-line py-2.5 overflow-x-auto">
          {categories.map((cat) => {
            const active = !bookmarkedMode && !searchQuery.trim() && selectedCategory === cat.slug;
            const u = unreadByCategory[cat.slug] || 0;
            return (
              <button
                key={cat.slug}
                onClick={() => onSelectCategory(cat.slug)}
                className={`relative shrink-0 pb-1 text-sm sm:text-[15px] tracking-wide transition ${
                  active
                    ? 'font-editorial font-bold text-ink'
                    : 'font-editorial font-medium text-muted hover:text-ink'
                }`}
              >
                {cat.name}
                {u > 0 && (
                  <span className="ml-1 align-super text-[9px] font-sans font-medium text-subtle">
                    {u}
                  </span>
                )}
                {active && (
                  <span className="absolute -bottom-2.5 left-0 right-0 h-[2px] bg-vip" />
                )}
              </button>
            );
          })}
        </nav>
      </div>
    </header>
  );
};
