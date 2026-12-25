import React, { useEffect, useState } from 'react';
import { BellRing, Check, X } from 'lucide-react';
import { api } from '../api';
import type { ReadingMode, Settings } from '../types';

interface SettingsModalProps {
  open: boolean;
  onClose: () => void;
  settings: Settings | null;
  onSaved: (s: Settings) => void;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({ open, onClose, settings, onSaved }) => {
  const [tab, setTab] = useState<'sources' | 'ai' | 'sync'>('sources');
  const [mirrorsText, setMirrorsText] = useState('');
  const [xFallback, setXFallback] = useState(true);
  const [autoTranslate, setAutoTranslate] = useState(true);
  const [readingMode, setReadingMode] = useState<ReadingMode>('bilingual');
  const [aiProvider, setAiProvider] = useState<'none' | 'gemini'>('none');
  const [geminiKey, setGeminiKey] = useState('');
  const [geminiModel, setGeminiModel] = useState('gemini-2.5-flash');
  const [autoSync, setAutoSync] = useState(true);
  const [vipInterval, setVipInterval] = useState(15);
  const [normalInterval, setNormalInterval] = useState(45);
  const [notifEnabled, setNotifEnabled] = useState(true);
  const [notifyVip, setNotifyVip] = useState(true);
  const [notifyHighlights, setNotifyHighlights] = useState(true);
  const [quietEnabled, setQuietEnabled] = useState(true);
  const [quietStart, setQuietStart] = useState('23:00');
  const [quietEnd, setQuietEnd] = useState('08:00');
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');

  useEffect(() => {
    if (open && settings) {
      setMirrorsText(settings.free_x_mirrors.join('\n'));
      setXFallback(settings.x_google_news_fallback);
      setAutoTranslate(settings.auto_translate_enabled);
      setReadingMode(settings.reading_mode);
      setAiProvider(settings.ai_provider);
      setGeminiKey(settings.gemini_api_key_masked || '');
      setGeminiModel(settings.gemini_model || 'gemini-2.5-flash');
      setAutoSync(settings.auto_sync_enabled);
      setVipInterval(settings.vip_sync_interval_minutes);
      setNormalInterval(settings.normal_sync_interval_minutes);
      setNotifEnabled(settings.notifications_enabled);
      setNotifyVip(settings.notify_vip);
      setNotifyHighlights(settings.notify_highlights);
      setQuietEnabled(settings.quiet_hours_enabled);
      setQuietStart(settings.quiet_start);
      setQuietEnd(settings.quiet_end);
      setMessage('');
    }
  }, [open, settings]);

  if (!open || !settings) return null;

  const handleSave = async () => {
    setSaving(true);
    setMessage('');
    try {
      const mirrors = mirrorsText
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean);
      const updated = await api.updateSettings({
        free_x_mirrors: mirrors,
        x_google_news_fallback: xFallback,
        auto_translate_enabled: autoTranslate,
        reading_mode: readingMode,
        ai_provider: aiProvider,
        gemini_api_key: geminiKey.trim(),
        gemini_model: geminiModel.trim() || 'gemini-2.5-flash',
        auto_sync_enabled: autoSync,
        vip_sync_interval_minutes: Number(vipInterval) || 15,
        normal_sync_interval_minutes: Number(normalInterval) || 45,
        notifications_enabled: notifEnabled,
        notify_vip: notifyVip,
        notify_highlights: notifyHighlights,
        quiet_hours_enabled: quietEnabled,
        quiet_start: quietStart,
        quiet_end: quietEnd,
      });
      onSaved(updated);
      setMessage('設定已儲存');
    } catch (e) {
      setMessage(`儲存失敗：${(e as Error).message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleTestNotify = async () => {
    setMessage('');
    try {
      const res = await api.testNotification();
      setMessage(res.ok ? '已發送 macOS 測試通知，請看螢幕右上角！' : '通知發送未成功，請確認 macOS 通知權限。');
    } catch (e) {
      setMessage(`通知測試失敗：${(e as Error).message}`);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-sm p-3 sm:p-6">
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-2xl border border-line bg-surface shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
          <div>
            <h2 className="text-base font-bold text-ink">系統設定（100% 免費架構）</h2>
            <p className="text-[11px] text-subtle">所有核心功能免月費即可完整使用，選配欄位僅限免費額度資源</p>
          </div>
          <button onClick={onClose} className="rounded-lg p-1.5 text-muted hover:bg-elevated hover:text-ink">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex gap-1 border-b border-line bg-elevated/40 px-5 pt-2">
          {(
            [
              ['sources', '免費來源與鏡像'],
              ['ai', '翻譯與選配 AI'],
              ['sync', '同步與桌面通知'],
            ] as Array<[typeof tab, string]>
          ).map(([id, label]) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`rounded-t-lg border-x border-t px-3.5 py-2 text-xs font-medium transition ${
                tab === id ? 'border-line bg-surface text-pulse' : 'border-transparent text-muted hover:text-ink'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4 text-xs">
          {tab === 'sources' && (
            <div className="space-y-4">
              <div>
                <label className="block font-semibold text-ink mb-1">
                  免費 X（Twitter）公開鏡像池（每行一個網址範本，使用 {'{handle}'} 佔位符）
                </label>
                <textarea
                  rows={5}
                  value={mirrorsText}
                  onChange={(e) => setMirrorsText(e.target.value)}
                  className="w-full rounded-lg border border-line bg-elevated px-3 py-2 font-mono text-[11px] text-ink focus:border-pulse focus:outline-none"
                />
                <p className="mt-1 text-[10px] text-subtle">
                  系統會依序以短超時輪詢上述免費鏡像，失效即快速切換，絕不卡住同步。你也可以自行填入新找到的免費 RSSHub / Nitter 實例。
                </p>
              </div>
              <label className="flex items-start gap-2.5 rounded-xl border border-line bg-elevated/40 p-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={xFallback}
                  onChange={(e) => setXFallback(e.target.checked)}
                  className="mt-0.5"
                />
                <div>
                  <div className="font-semibold text-ink">當免費 X 鏡像全數限流時，自動啟用 Google News 間接報導備援</div>
                  <div className="text-[11px] text-muted mt-0.5">
                    備援貼文會明確標註黃色「間接報導備援」標籤與頻道黃燈提示，確保畫面不留白。
                  </div>
                </div>
              </label>
            </div>
          )}

          {tab === 'ai' && (
            <div className="space-y-4">
              <label className="flex items-center justify-between rounded-xl border border-line bg-elevated/40 p-3 cursor-pointer">
                <div>
                  <div className="font-semibold text-ink">免 Key 自動繁體中文翻譯</div>
                  <div className="text-[11px] text-muted">
                    英文與日文（如 NPB 日職新聞）自動翻成繁中並永久快取於本機 SQLite；中職等繁中內容自動跳過。
                  </div>
                </div>
                <input
                  type="checkbox"
                  checked={autoTranslate}
                  onChange={(e) => setAutoTranslate(e.target.checked)}
                />
              </label>

              <div>
                <label className="block font-semibold text-ink mb-1">預設閱讀模式</label>
                <select
                  value={readingMode}
                  onChange={(e) => setReadingMode(e.target.value as ReadingMode)}
                  className="w-full rounded-lg border border-line bg-elevated px-3 py-2 text-xs text-ink"
                >
                  <option value="bilingual">雙語對照（繁中翻譯＋原文）</option>
                  <option value="zh_first">繁中優先（需要時點展開原文）</option>
                  <option value="original_first">原文優先（附繁中對照）</option>
                </select>
              </div>

              <div className="rounded-xl border border-line bg-elevated/30 p-3.5 space-y-3">
                <div>
                  <div className="font-semibold text-ink">選配：Gemini 免費額度 Key（不填即可完整使用）</div>
                  <div className="text-[11px] text-muted mt-0.5">
                    預設使用免 Key 規則式簡報與話題聚合；填入 Google AI Studio 免費額度 Gemini Key 後，可升級為 AI 摘要與單篇脈絡解讀。
                  </div>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] text-muted mb-1">簡報引擎模式</label>
                    <select
                      value={aiProvider}
                      onChange={(e) => setAiProvider(e.target.value as 'none' | 'gemini')}
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                    >
                      <option value="none">免 Key 智慧統計模式（預設）</option>
                      <option value="gemini">Google Gemini（免費額度 Key）</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] text-muted mb-1">模型名稱</label>
                    <input
                      value={geminiModel}
                      onChange={(e) => setGeminiModel(e.target.value)}
                      placeholder="gemini-2.5-flash"
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                    />
                  </div>
                </div>
                {aiProvider === 'gemini' && (
                  <div>
                    <label className="block text-[11px] text-muted mb-1">Gemini API Key（本機儲存並遮罩顯示）</label>
                    <input
                      type="password"
                      value={geminiKey}
                      onChange={(e) => setGeminiKey(e.target.value)}
                      placeholder="AIza..."
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                    />
                  </div>
                )}
              </div>
            </div>
          )}

          {tab === 'sync' && (
            <div className="space-y-4">
              <div className="rounded-xl border border-line bg-elevated/30 p-3.5 space-y-3">
                <label className="flex items-center justify-between cursor-pointer">
                  <span className="font-semibold text-ink">啟用分級背景自動同步</span>
                  <input type="checkbox" checked={autoSync} onChange={(e) => setAutoSync(e.target.checked)} />
                </label>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] text-muted mb-1">VIP 頻道間隔（分鐘）</label>
                    <input
                      type="number"
                      min={5}
                      max={1440}
                      value={vipInterval}
                      onChange={(e) => setVipInterval(Number(e.target.value))}
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-muted mb-1">一般頻道間隔（分鐘）</label>
                    <input
                      type="number"
                      min={5}
                      max={1440}
                      value={normalInterval}
                      onChange={(e) => setNormalInterval(Number(e.target.value))}
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                    />
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-line bg-elevated/30 p-3.5 space-y-3">
                <label className="flex items-center justify-between cursor-pointer">
                  <span className="font-semibold text-ink">macOS 原生桌面通知</span>
                  <input
                    type="checkbox"
                    checked={notifEnabled}
                    onChange={(e) => setNotifEnabled(e.target.checked)}
                  />
                </label>
                <div className="flex flex-wrap gap-4">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={notifyVip}
                      onChange={(e) => setNotifyVip(e.target.checked)}
                    />
                    <span>VIP 新發文通知</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={notifyHighlights}
                      onChange={(e) => setNotifyHighlights(e.target.checked)}
                    />
                    <span>命中高亮關鍵字通知</span>
                  </label>
                </div>

                <div className="pt-2 border-t border-line/60 space-y-2">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={quietEnabled}
                      onChange={(e) => setQuietEnabled(e.target.checked)}
                    />
                    <span className="font-medium text-ink">啟用夜間靜音時段（台北時間，支援跨午夜）</span>
                  </label>
                  <div className="flex items-center gap-2">
                    <input
                      type="time"
                      value={quietStart}
                      onChange={(e) => setQuietStart(e.target.value)}
                      className="rounded-lg border border-line bg-surface px-2.5 py-1 text-xs text-ink"
                    />
                    <span className="text-subtle">至</span>
                    <input
                      type="time"
                      value={quietEnd}
                      onChange={(e) => setQuietEnd(e.target.value)}
                      className="rounded-lg border border-line bg-surface px-2.5 py-1 text-xs text-ink"
                    />
                  </div>
                </div>

                <button
                  type="button"
                  onClick={handleTestNotify}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:border-pulse"
                >
                  <BellRing className="h-3.5 w-3.5 text-pulse" />
                  發送測試桌面通知
                </button>
              </div>
            </div>
          )}
        </div>

        <div className="flex items-center justify-between border-t border-line px-5 py-3 bg-elevated/30">
          <div className="text-xs text-emerald-400 flex items-center gap-1.5">
            {message && (
              <>
                <Check className="h-3.5 w-3.5" />
                <span>{message}</span>
              </>
            )}
          </div>
          <div className="flex gap-2">
            <button onClick={onClose} className="rounded-lg px-3 py-1.5 text-xs text-muted hover:text-ink">
              關閉
            </button>
            <button
              onClick={handleSave}
              disabled={saving}
              className="rounded-lg bg-cyan-500 px-4 py-1.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
            >
              {saving ? '儲存中…' : '儲存設定'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
