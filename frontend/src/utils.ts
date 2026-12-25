export function formatRelativeTime(iso: string | null | undefined): string {
  if (!iso) return '尚未同步';
  const ts = Date.parse(iso);
  if (Number.isNaN(ts)) return iso;
  const diffSec = Math.floor((Date.now() - ts) / 1000);
  if (diffSec < 60) return '剛剛';
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)} 分鐘前`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)} 小時前`;
  if (diffSec < 86400 * 7) return `${Math.floor(diffSec / 86400)} 天前`;
  return new Date(ts).toLocaleDateString('zh-TW', {
    timeZone: 'Asia/Taipei',
    month: '2-digit',
    day: '2-digit',
  });
}

export function formatTaipeiExact(iso: string | null | undefined): string {
  if (!iso) return '';
  const ts = Date.parse(iso);
  if (Number.isNaN(ts)) return iso;
  return new Date(ts).toLocaleString('zh-TW', {
    timeZone: 'Asia/Taipei',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

export function platformBadge(platform: string): { label: string; className: string } {
  switch (platform) {
    case 'truth_social':
      return {
        label: 'TS',
        className: 'bg-indigo-500/20 text-indigo-300 border-indigo-400/30',
      };
    case 'x':
      return {
        label: '𝕏',
        className: 'bg-slate-500/20 text-ink border-slate-400/30',
      };
    case 'rss':
      return {
        label: 'RSS',
        className: 'bg-amber-500/20 text-amber-300 border-amber-400/30',
      };
    default:
      return {
        label: platform.toUpperCase().slice(0, 3),
        className: 'bg-slate-500/20 text-muted border-slate-400/30',
      };
  }
}

export function categoryColorClass(color: string): string {
  switch (color) {
    case 'rose':
      return 'bg-rose-500/15 text-rose-400 border-rose-500/30';
    case 'emerald':
      return 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30';
    case 'sky':
      return 'bg-sky-500/15 text-sky-400 border-sky-500/30';
    case 'violet':
      return 'bg-violet-500/15 text-violet-400 border-violet-500/30';
    case 'amber':
      return 'bg-amber-500/15 text-amber-400 border-amber-500/30';
    case 'cyan':
      return 'bg-cyan-500/15 text-cyan-400 border-cyan-500/30';
    default:
      return 'bg-slate-500/15 text-muted border-slate-500/30';
  }
}

export function statusDotClass(status: string): string {
  if (status === 'ok') return 'bg-emerald-400';
  if (status === 'degraded') return 'bg-amber-400';
  if (status === 'error') return 'bg-rose-500';
  return 'bg-slate-500';
}

export function statusLabel(status: string): string {
  if (status === 'ok') return '正常直連';
  if (status === 'degraded') return '備援降級';
  if (status === 'error') return '連線異常';
  return '尚未同步';
}
