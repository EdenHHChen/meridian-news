import React, { useState } from 'react';
import { ChevronDown, ChevronUp, RefreshCw } from 'lucide-react';
import type { Briefing, StoryCluster, TimeWindow } from '../types';
import { formatRelativeTime } from '../utils';

interface BriefingPanelProps {
  briefing: Briefing | null;
  loading: boolean;
  timeWindow: TimeWindow;
  onTimeWindowChange: (w: TimeWindow) => void;
  onGenerate: () => void;
  aiEnabled: boolean;
  onOpenSettings: () => void;
  onJumpToPostIds: (cluster: StoryCluster) => void;
}

export const BriefingPanel: React.FC<BriefingPanelProps> = ({
  briefing,
  loading,
  timeWindow,
  onTimeWindowChange,
  onGenerate,
  onJumpToPostIds,
}) => {
  const [expanded, setExpanded] = useState(false);

  return (
    <section className="border-b border-line py-2">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <button
          onClick={() => setExpanded((v) => !v)}
          className="inline-flex items-center gap-2 text-[11px] font-medium uppercase tracking-[0.16em] text-muted hover:text-ink transition"
        >
          <span>編輯室簡報</span>
          {briefing?.created_at && (
            <span className="normal-case tracking-normal text-[10px] text-subtle">
              更新於 {formatRelativeTime(briefing.created_at)}
            </span>
          )}
          {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>

        <div className="flex items-center gap-3 text-[11px] text-subtle">
          {(['24h', '3d', '7d'] as TimeWindow[]).map((w) => (
            <button
              key={w}
              onClick={() => onTimeWindowChange(w)}
              className={`transition ${
                timeWindow === w ? 'text-ink font-semibold underline underline-offset-4 decoration-vip' : 'hover:text-ink'
              }`}
            >
              {w === '24h' ? '24h' : w === '3d' ? '3天' : '7天'}
            </button>
          ))}
          <button
            onClick={onGenerate}
            disabled={loading}
            className="inline-flex items-center gap-1 border-l border-line pl-3 text-muted hover:text-ink transition disabled:opacity-50"
          >
            <RefreshCw className={`h-3 w-3 ${loading ? 'animate-spin' : ''}`} />
            <span>{loading ? '整理中' : '重新整理'}</span>
          </button>
        </div>
      </div>

      {expanded && (
        <div className="mt-3 pb-2 space-y-3">
          {briefing ? (
            <>
              <div className="font-editorial text-sm leading-relaxed text-ink/90 whitespace-pre-line max-w-4xl">
                {briefing.summary_markdown.replace(/^###\s*/gm, '').replace(/\*\*/g, '')}
              </div>
              {briefing.clusters && briefing.clusters.length > 0 && (
                <div className="flex flex-wrap gap-x-5 gap-y-1.5 pt-2 border-t border-line/60 text-xs">
                  {briefing.clusters.map((cl, idx) => (
                    <button
                      key={idx}
                      onClick={() => onJumpToPostIds(cl)}
                      className="text-muted hover:text-vip underline underline-offset-4 decoration-line hover:decoration-vip transition"
                    >
                      {cl.title} ({cl.post_ids.length})
                    </button>
                  ))}
                </div>
              )}
            </>
          ) : (
            <p className="text-xs text-subtle">點擊右側「重新整理」即可產生本期分類脈動與熱門話題摘要。</p>
          )}
        </div>
      )}
    </section>
  );
};
