# WorldPulse Hub · 個人全球情報入口

100% 免費、本機 Mac 常駐的個人專屬全球新聞與特定人物動態入口（埠號 `8030`）。不追蹤雜亂新聞台，只追蹤你精選的**政治、經濟、體育、娛樂**高訊號頻道。

## 核心特色

1. **100% 免費資源架構**
   - 零付費訂閱、零強制 API Key。
   - **Donald Trump (Truth Social)** 直連公開免費歸檔 RSS（`trumpstruth.org/feed`）。
   - **X (Twitter)** 採免費四層備援：自訂免費 RSS Bridge → 公開鏡像池輪詢 → 公開嵌入探測 → Google News 間接報導備援（備援時卡片明確標示黃色 `間接報導備援` 與頻道黃燈，不靜默留白）。
   - **RSS / Substack / Google News**：預載 Fox News Politics、BBC World、Reuters、CNBC、WSJ Markets、ESPN NFL、Motorsport.com F1、CPBL 中華職棒、NPB 日本職棒、ESPN Top、Variety、The Hollywood Reporter、IGN。
   - 內建免 Key 自動繁體中文翻譯（英文與日文自動翻成繁中並永久快取於本機 SQLite；繁中內容自動跳過）。
   - 內建免 Key 規則式「今日情報簡報」與「跨頻道話題聚合」，亦可選配免費額度的 Google Gemini API Key 升級。

2. **智慧降噪與多分類管理**
   - 單一頻道可掛多個分類（例如 Trump、Elon Musk 同時歸入「政治＋經濟」）。
   - 預設過濾純 `@reply`、純轉推、無實質內容的超短回覆與靜音關鍵字（保留於資料庫，主畫面一鍵展開檢視）。
   - 自訂高亮關鍵字（支援英文單字邊界，例如 `AI` 不會誤判 `Taiwan`）。

3. **日常情報工作流**
   - 分級背景自動同步（VIP 預設 15 分鐘、一般頻道 45 分鐘）。
   - 已讀／未讀管理、收藏書籤與個人筆記、SQLite FTS5 毫秒級全文搜尋（支援 `/` 聚焦、`r` 同步）。
   - VIP 發文與命中高亮關鍵字時發送 **macOS 原生桌面通知**（內建夜間靜音時段，預設 `23:00`–`08:00` 台北時間）。
   - 預設深邃石墨暗色戰情室主題，支援一鍵切換暖紙淺色長文閱讀模式。

## 啟動與常駐服務

```bash
cd "world-pulse-hub"
chmod +x start.sh
./start.sh
```

啟動後開啟：`http://127.0.0.1:8030`（與既有 `tw-stock-scanner` 8000、`tw-ir-hub` 8010、`tw-dividend-hub` 8020 互不衝突）。

### macOS `launchd` 常駐服務

- 設定檔：`deploy/com.edenchen.world-pulse-hub.plist`（安裝於 `~/Library/LaunchAgents/`）
- 日誌：`~/Library/Logs/world-pulse-hub.log`
- 重啟：`launchctl kickstart -k gui/$(id -u)/com.edenchen.world-pulse-hub`
- 停用：`launchctl bootout gui/$(id -u)/com.edenchen.world-pulse-hub`
- 啟用：`launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.edenchen.world-pulse-hub.plist`

## 如何擴充新平台（Pluggable Source Adapter）

未來若想加入 YouTube、Reddit、Telegram 或 Podcast：
1. 在 `backend/app/adapters/` 新增檔案（例如 `youtube_adapter.py`）。
2. 繼承 `BaseSourceAdapter` 並加上 `@register_adapter` 裝飾器，實作 `async def fetch(channel, settings) -> FetchResult`。
3. 在 `backend/app/adapters/__init__.py` 匯入該模組，即可自動出現在前端「新增頻道」介面中，無需修改資料庫與同步引擎。
