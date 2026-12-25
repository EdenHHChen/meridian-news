from __future__ import annotations

import json
import logging
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import TAIPEI_TZ
from app.db import get_db, utc_now_iso

logger = logging.getLogger(__name__)

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "will",
    "have", "has", "had", "not", "but", "you", "your", "our", "their", "they", "them",
    "his", "her", "its", "about", "into", "over", "after", "before", "more", "than",
    "says", "said", "new", "now", "just", "out", "all", "can", "may", "would", "could",
    "should", "what", "when", "where", "who", "how", "why", "news", "report", "reports",
    "today", "week", "year", "years", "first", "last", "next", "back", "live", "video",
    "update", "updates", "breaking", "latest", "watch", "read", "heres", "here", "via",
    "http", "https", "com", "www", "google", "truth", "social", "twitter", "reuters",
    "fox", "bbc", "cnbc", "espn", "variety", "ign", "wsj", "hollywood", "reporter",
    "motorsport", "times", "post", "daily", "monday", "tuesday", "wednesday", "thursday",
    "friday", "saturday", "sunday", "time", "season", "return", "being", "make", "makes",
    "made", "take", "takes", "going", "still", "also", "even", "down", "most", "some",
    "much", "very", "like", "many", "other", "only", "such", "there", "well", "good",
    "best", "long", "high", "part", "show", "world", "against", "during", "since",
    "while", "between", "through", "including", "around", "another", "because", "former",
    "three", "four", "five", "second", "third", "both", "been", "does", "done", "each",
    "every", "find", "four", "give", "great", "help", "home", "know", "look", "need",
    "off", "once", "open", "play", "real", "right", "same", "seen", "tell", "then",
    "think", "want", "ways", "will", "work", "used", "using", "view", "come", "comes",
    "coming", "call", "called", "deal", "early", "end", "even", "face", "gets", "getting",
    "half", "keep", "left", "line", "list", "move", "near", "needs", "night", "north",
    "notes", "official", "ones", "past", "plan", "plans", "point", "public", "really",
    "recent", "says", "self", "says", "side", "south", "start", "state", "still", "story",
    "sure", "talk", "talks", "team", "teams", "thing", "things", "told", "turn", "under",
    "until", "week", "weeks", "went", "west", "east", "word", "words", "years", "full",
    "month", "months", "days", "hour", "hours", "million", "billion", "percent", "december",
    "november", "january", "february", "march", "april", "june", "july", "august", "september",
    "october", "https", "html", "href", "amp", "quot", "nbsp", "font", "color", "blank",
}

_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9]{1,20}")
_CJK_SEQ_RE = re.compile(r"[\u4e00-\u9fff]{2,8}")
_CATEGORY_LABEL_MAP = {
    "politics": "政治",
    "economy": "經濟",
    "sports": "體育",
    "entertainment": "娛樂",
}


def _parse_window_hours(time_window: str) -> int:
    return {"24h": 24, "3d": 72, "7d": 168}.get(time_window, 24)


def _extract_topic_tokens(post: dict[str, Any]) -> set[str]:
    text = f"{post.get('title') or ''} {post.get('content_text') or ''}"
    tokens: set[str] = set()
    for m in _TOKEN_RE.findall(text):
        low = m.lower()
        if low in _STOPWORDS:
            continue
        # Keep acronyms >=2 chars (AI, F1, Fed, NFL, TSMC, NBA, CPBL, NPB) or capitalized proper nouns >=4 chars
        if (m.isupper() and len(m) >= 2) or (m[0].isupper() and len(m) >= 4) or len(m) >= 6:
            tokens.add(low)
    for m in _CJK_SEQ_RE.findall(text):
        if len(m) <= 4:
            tokens.add(m)
        else:
            for i in range(0, min(len(m) - 1, 6)):
                tokens.add(m[i : i + 2])
    return tokens


def _best_display_label(token: str, posts: list[dict[str, Any]]) -> str:
    if any("\u4e00" <= c <= "\u9fff" for c in token):
        return token
    pat = re.compile(rf"(?<![A-Za-z0-9]){re.escape(token)}(?![A-Za-z0-9])", re.I)
    for p in posts:
        hay = f"{p.get('title') or ''} {p.get('content_text') or ''}"
        m = pat.search(hay)
        if m:
            return m.group(0)
    return token.upper() if len(token) <= 4 else token.title()


def build_rule_briefing(
    posts: list[dict[str, Any]],
    *,
    scope_category: str,
    time_window: str,
) -> dict[str, Any]:
    """100% free zero-API-key rule-based briefing & cross-channel story clustering."""
    total = len(posts)
    if total == 0:
        return {
            "mode": "rule",
            "provider": "rule_engine",
            "summary_markdown": f"近 {time_window} 內尚無符合條件的非雜訊動態，可嘗試點擊「立即同步」或切換較長的時間範圍。",
            "clusters": [],
            "vip_watch": [],
        }

    # Category stats
    cat_counts: Counter[str] = Counter()
    for p in posts:
        for slug in p.get("categories") or []:
            cat_counts[slug] += 1

    # VIP watch
    vip_watch: list[dict[str, Any]] = []
    seen_vip_ch: set[int] = set()
    for p in posts:
        if p.get("channel_is_vip") and p["channel_id"] not in seen_vip_ch:
            seen_vip_ch.add(p["channel_id"])
            snippet = (p.get("content_zh") or p.get("title") or p.get("content_text") or "").strip()
            vip_watch.append(
                {
                    "channel_name": p.get("channel_name", ""),
                    "post_id": p["id"],
                    "snippet": snippet[:120] + ("…" if len(snippet) > 120 else ""),
                    "published_at": p.get("published_at", ""),
                    "is_fallback_coverage": bool(p.get("is_fallback_coverage")),
                }
            )

    # Highlight stats
    hl_counter: Counter[str] = Counter()
    for p in posts:
        for kw in p.get("matched_highlights") or []:
            hl_counter[kw] += 1

    # Cross-channel topic clustering using shared informative tokens
    token_to_posts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in posts[:120]:
        for tok in _extract_topic_tokens(p):
            token_to_posts[tok].append(p)

    # Rank candidate topic keys by cross-channel spread, preferring focused themes (<= 40% of corpus)
    max_df = max(4, int(total * 0.45))
    candidates: list[tuple[float, str, list[dict[str, Any]]]] = []
    for tok, plist in token_to_posts.items():
        if len(plist) < 2 or len(plist) > max_df:
            continue
        distinct_channels = {p["channel_id"] for p in plist}
        if len(distinct_channels) < 2:
            continue
        # Higher score for more distinct channels and concise focused topics
        score = len(distinct_channels) * 2.5 + min(len(plist), 8) * 0.5
        if len(tok) >= 5:
            score += 0.4
        candidates.append((score, tok, plist))

    candidates.sort(key=lambda x: x[0], reverse=True)
    clusters: list[dict[str, Any]] = []
    used_post_ids: set[int] = set()
    for _, tok, plist in candidates:
        fresh = [p for p in plist if p["id"] not in used_post_ids]
        distinct_fresh = {p["channel_id"] for p in fresh}
        if len(fresh) < 2 or len(distinct_fresh) < 2:
            continue
        label = _best_display_label(tok, fresh)
        cats: list[str] = []
        ch_names: list[str] = []
        for p in fresh[:8]:
            for c in p.get("categories") or []:
                if c not in cats:
                    cats.append(c)
            cn = p.get("channel_name") or ""
            if cn and cn not in ch_names:
                ch_names.append(cn)
        lead = fresh[0]
        lead_text = (lead.get("content_zh") or lead.get("title") or lead.get("content_text") or "").strip()
        summary = f"共有 {len(distinct_fresh)} 個頻道、{len(fresh)} 則動態提及「{label}」。最新焦點：{lead_text[:95]}"
        if len(lead_text) > 95:
            summary += "…"
        clusters.append(
            {
                "title": f"話題聚合：{label}",
                "summary": summary,
                "topic_key": label,
                "categories": cats[:3],
                "channel_names": ch_names[:5],
                "post_ids": [p["id"] for p in fresh[:8]],
            }
        )
        for p in fresh[:8]:
            used_post_ids.add(p["id"])
        if len(clusters) >= 5:
            break

    # Compose clean Markdown briefing
    now_tw = datetime.now(TAIPEI_TZ).strftime("%m/%d %H:%M")
    cat_summary_parts = [
        f"{_CATEGORY_LABEL_MAP.get(slug, slug)} {cnt} 則"
        for slug, cnt in cat_counts.most_common(6)
    ]
    lines: list[str] = [
        f"### 全球情報脈動（{time_window}・更新於 {now_tw}）",
        f"- **收錄量**：共 **{total}** 則非雜訊更新" + (f"（{'、'.join(cat_summary_parts)}）" if cat_summary_parts else ""),
    ]
    if hl_counter:
        top_hl = "、".join(f"`{k}` ({v})" for k, v in hl_counter.most_common(6))
        lines.append(f"- **高亮關鍵字命中**：{top_hl}")
    if vip_watch:
        lines.append("- **VIP 最新動向**：")
        for vw in vip_watch[:4]:
            fb = "（間接報導備援）" if vw["is_fallback_coverage"] else ""
            lines.append(f"  - **{vw['channel_name']}**{fb}：{vw['snippet']}")
    if clusters:
        lines.append(f"- **跨頻道熱門話題**：偵測到 **{len(clusters)}** 組多來源聚合事件（見下方卡片，點擊可展開關聯貼文）。")

    return {
        "mode": "rule",
        "provider": "rule_engine",
        "summary_markdown": "\n".join(lines),
        "clusters": clusters,
        "vip_watch": vip_watch,
    }


async def _call_gemini_json(api_key: str, model: str, prompt: str) -> dict[str, Any] | None:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.25,
            "responseMimeType": "application/json",
        },
    }
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            if not text:
                return None
            return json.loads(text)
    except Exception as exc:
        logger.warning("Gemini API call failed: %s", exc)
        return None


async def generate_briefing_from_db(
    *,
    scope_category: str = "all",
    time_window: str = "24h",
    settings: dict[str, Any],
) -> dict[str, Any]:
    hours = _parse_window_hours(time_window)
    since_iso = (
        (datetime.now(timezone.utc) - timedelta(hours=hours))
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    conn = await get_db()
    try:
        params: list[Any] = [since_iso]
        cat_filter = ""
        if scope_category and scope_category != "all":
            cat_filter = """
              AND EXISTS (
                  SELECT 1 FROM post_categories pc
                  WHERE pc.post_id = p.id AND pc.category_slug = ?
              )
            """
            params.append(scope_category)
        cur = await conn.execute(
            f"""
            SELECT p.*, c.name AS channel_name, c.platform AS channel_platform, c.is_vip AS channel_is_vip
            FROM posts p
            JOIN channels c ON c.id = p.channel_id
            WHERE p.noise_flag = 'none'
              AND p.published_at >= ?
              {cat_filter}
            ORDER BY p.published_at DESC
            LIMIT 120
            """,
            params,
        )
        rows = await cur.fetchall()
        posts: list[dict[str, Any]] = []
        if rows:
            pids = [int(r["id"]) for r in rows]
            placeholders = ",".join("?" for _ in pids)
            ccur = await conn.execute(
                f"SELECT post_id, category_slug FROM post_categories WHERE post_id IN ({placeholders})",
                pids,
            )
            cat_map: dict[int, list[str]] = defaultdict(list)
            for cr in await ccur.fetchall():
                cat_map[int(cr["post_id"])].append(cr["category_slug"])
            for r in rows:
                d = dict(r)
                d["categories"] = cat_map.get(int(r["id"]), [])
                try:
                    d["matched_highlights"] = json.loads(d.get("matched_highlights_json") or "[]")
                except Exception:
                    d["matched_highlights"] = []
                posts.append(d)
    finally:
        await conn.close()

    # Optional Gemini Free-Tier upgrade
    ai_provider = str(settings.get("ai_provider") or "none")
    gemini_key = str(settings.get("gemini_api_key") or "").strip()
    gemini_model = str(settings.get("gemini_model") or "gemini-2.5-flash").strip()

    result: dict[str, Any] | None = None
    if ai_provider == "gemini" and gemini_key and posts:
        compact_lines = []
        for p in posts[:50]:
            vip_tag = "[VIP]" if p.get("channel_is_vip") else ""
            text = (p.get("content_zh") or p.get("title") or p.get("content_text") or "")[:180].replace("\n", " ")
            compact_lines.append(f"ID={p['id']} | {vip_tag}{p['channel_name']} | {','.join(p['categories'])} | {text}")
        prompt = (
            "你是一位專業的全球新聞情報分析師。請根據以下貼文清單，產出繁體中文 JSON 簡報：\n"
            "{\n"
            '  "summary_markdown": "3-5 點精煉繁體中文核心重點（Markdown 清單）",\n'
            '  "clusters": [{"title": "事件標題", "summary": "一句話脈絡與影響", "topic_key": "關鍵詞", "post_ids": [1,2]}],\n'
            '  "vip_watch": [{"channel_name": "名稱", "post_id": 1, "snippet": "重點"}]\n'
            "}\n"
            "只回傳合法 JSON，post_ids 必須來自上方清單。\n\n"
            + "\n".join(compact_lines)
        )
        ai_json = await _call_gemini_json(gemini_key, gemini_model, prompt)
        if ai_json and isinstance(ai_json.get("summary_markdown"), str):
            post_lookup = {int(p["id"]): p for p in posts}
            clusters: list[dict[str, Any]] = []
            for cl in (ai_json.get("clusters") or [])[:6]:
                pids = [int(x) for x in (cl.get("post_ids") or []) if str(x).isdigit() and int(x) in post_lookup]
                if not pids:
                    continue
                cats = list({c for pid in pids for c in post_lookup[pid].get("categories", [])})
                ch_names = list({post_lookup[pid].get("channel_name", "") for pid in pids if post_lookup[pid].get("channel_name")})
                clusters.append(
                    {
                        "title": str(cl.get("title") or "焦點事件"),
                        "summary": str(cl.get("summary") or ""),
                        "topic_key": str(cl.get("topic_key") or ""),
                        "categories": cats[:3],
                        "channel_names": ch_names[:5],
                        "post_ids": pids[:8],
                    }
                )
            result = {
                "mode": "ai",
                "provider": f"gemini:{gemini_model}",
                "summary_markdown": ai_json["summary_markdown"].strip(),
                "clusters": clusters,
                "vip_watch": ai_json.get("vip_watch") or [],
            }

    if result is None:
        result = build_rule_briefing(posts, scope_category=scope_category, time_window=time_window)

    created_at = utc_now_iso()
    conn = await get_db()
    try:
        cur = await conn.execute(
            """
            INSERT INTO briefings (scope_category, time_window, mode, summary_markdown, clusters_json, vip_watch_json, provider, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                scope_category,
                time_window,
                result["mode"],
                result["summary_markdown"],
                json.dumps(result["clusters"], ensure_ascii=False),
                json.dumps(result["vip_watch"], ensure_ascii=False),
                result["provider"],
                created_at,
            ),
        )
        bid = cur.lastrowid
        await conn.commit()
    finally:
        await conn.close()

    return {
        "id": bid,
        "scope_category": scope_category,
        "time_window": time_window,
        "mode": result["mode"],
        "provider": result["provider"],
        "summary_markdown": result["summary_markdown"],
        "clusters": result["clusters"],
        "vip_watch": result["vip_watch"],
        "created_at": created_at,
    }


async def explain_post_with_gemini(post: dict[str, Any], settings: dict[str, Any]) -> str | None:
    api_key = str(settings.get("gemini_api_key") or "").strip()
    if str(settings.get("ai_provider")) != "gemini" or not api_key:
        return None
    model = str(settings.get("gemini_model") or "gemini-2.5-flash").strip()
    prompt = (
        "請用繁體中文簡潔說明以下這則國際新聞/社群貼文的「背景脈絡」與「可能影響」，限 3 點、180 字內。\n"
        f"來源：{post.get('channel_name')} ({post.get('author_handle')})\n"
        f"標題：{post.get('title')}\n"
        f"內文：{post.get('content_text')}\n"
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.25},
    }
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            return text.strip() or None
    except Exception as exc:
        logger.warning("Gemini post explain failed: %s", exc)
        return None
