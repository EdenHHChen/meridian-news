from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from dateutil import parser as date_parser

from app.services.ai_service import _extract_topic_tokens

_AUTHORITY_NAMES = (
    "reuters",
    "bbc",
    "google news 全球頭條",
    "google news 國際頭條",
    "semianalysis",
    "the information",
    "wsj",
    "cnbc",
    "fox news world",
    "jensen huang",
    "gavin baker",
    "mark minervini",
    "the guardian",
    "marketwatch",
)


def _tier_info(score: int) -> tuple[int, str]:
    if score >= 62:
        return 4, "全球焦點"
    if score >= 45:
        return 3, "高度關注"
    if score >= 30:
        return 2, "熱門話題"
    return 1, "一般動態"


def _format_compact(n: int) -> str:
    if n >= 1_000_000:
        val = n / 1_000_000.0
        return f"{val:.1f}M" if val < 10 else f"{int(round(val))}M"
    if n >= 1_000:
        val = n / 1_000.0
        return f"{val:.1f}K" if val < 10 else f"{int(round(val))}K"
    return str(n)


def compute_heat_annotations(
    target_posts: list[dict[str, Any]],
    corpus_posts: list[dict[str, Any]] | None = None,
) -> dict[int, dict[str, Any]]:
    """Compute honest, 100% free 4-tier public attention proxy scores.

    Signals used (no fake pageview numbers):
      1. Cross-channel distinct media coverage of the same topic tokens (0-48 pts)
      2. Direct X engagement when available from syndication (likes/reposts/replies, 0-28 pts)
      3. VIP / major breaking source authority (4-20 pts)
      4. Matched user highlight keywords (0-14 pts)
      5. Recency decay (0-18 pts)
    """
    corpus = corpus_posts if corpus_posts is not None else target_posts
    total_corpus = max(1, len(corpus))
    # Tighten df cutoff so generic terms like "AI", "Trump", "US" don't inflate every single story
    max_df = max(5, int(total_corpus * 0.12))

    # Build token -> set of distinct channel_ids across the recent corpus
    token_channels: dict[str, set[int]] = defaultdict(set)
    token_post_freq: dict[str, int] = defaultdict(int)
    for p in corpus:
        cid = int(p["channel_id"])
        for tok in _extract_topic_tokens(p):
            token_channels[tok].add(cid)
            token_post_freq[tok] += 1

    now_utc = datetime.now(timezone.utc)
    raw_items: list[tuple[int, int, str]] = []

    for p in target_posts:
        pid = int(p["id"])
        reasons: list[str] = []

        # 1. Cross-channel coverage using specific tokens (<= 12% of corpus)
        best_ch_count = 1
        for tok in _extract_topic_tokens(p):
            if token_post_freq[tok] > max_df:
                continue
            ch_cnt = len(token_channels.get(tok, ()))
            if ch_cnt > best_ch_count:
                best_ch_count = ch_cnt

        if best_ch_count >= 5:
            cov_pts = 48
            reasons.append(f"跨 {best_ch_count} 個頻道報導")
        elif best_ch_count == 4:
            cov_pts = 40
            reasons.append("跨 4 個頻道報導")
        elif best_ch_count == 3:
            cov_pts = 30
            reasons.append("跨 3 個頻道報導")
        elif best_ch_count == 2:
            cov_pts = 18
            reasons.append("跨 2 個頻道報導")
        else:
            cov_pts = 4

        # 2. Source authority / VIP
        ch_name_low = str(p.get("channel_name") or "").lower()
        if p.get("channel_is_vip"):
            auth_pts = 20
            reasons.append("VIP 焦點人物")
        elif any(k in ch_name_low for k in _AUTHORITY_NAMES):
            auth_pts = 12
            reasons.append("重點頭條來源")
        else:
            auth_pts = 4

        # 2b. Direct X engagement bonus (when available from free syndication)
        eng_pts = 0
        like_cnt = p.get("like_count")
        repost_cnt = p.get("repost_count")
        reply_cnt = p.get("reply_count")
        if like_cnt is not None or repost_cnt is not None or reply_cnt is not None:
            l_val = int(like_cnt or 0)
            r_val = int(repost_cnt or 0)
            rp_val = int(reply_cnt or 0)
            weighted_eng = l_val + 3 * r_val + 2 * rp_val
            if weighted_eng >= 100_000:
                eng_pts = 28
            elif weighted_eng >= 30_000:
                eng_pts = 22
            elif weighted_eng >= 10_000:
                eng_pts = 16
            elif weighted_eng >= 2_000:
                eng_pts = 10
            elif weighted_eng >= 500:
                eng_pts = 5
            parts = []
            if like_cnt is not None:
                parts.append(f"讚 {_format_compact(l_val)}")
            if repost_cnt is not None:
                parts.append(f"轉推 {_format_compact(r_val)}")
            if parts:
                reasons.append(" · ".join(parts))
        elif p.get("is_fallback_coverage"):
            reasons.append("媒體報導 X 發文")

        # 3. Highlight keyword matches
        hl = p.get("matched_highlights") or []
        if hl:
            hl_pts = min(14, 6 + 3 * len(hl))
            reasons.append(f"命中關注詞：{', '.join(hl[:2])}")
        else:
            hl_pts = 0

        # 4. Recency
        rec_pts = 0
        pub = str(p.get("published_at") or "")
        if pub:
            try:
                dt = date_parser.parse(pub)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                age_h = (now_utc - dt.astimezone(timezone.utc)).total_seconds() / 3600.0
                if age_h <= 2:
                    rec_pts = 18
                    reasons.append("近 2 小時內")
                elif age_h <= 6:
                    rec_pts = 14
                    reasons.append("近 6 小時內")
                elif age_h <= 16:
                    rec_pts = 9
                elif age_h <= 36:
                    rec_pts = 4
            except Exception:
                pass

        score = max(0, min(100, cov_pts + eng_pts + auth_pts + hl_pts + rec_pts))
        raw_items.append((pid, score, " · ".join(reasons) if reasons else "單一來源一般動態"))

    # Use quantile thresholds when we have enough posts so all 4 tiers stay crisp and meaningful
    out: dict[int, dict[str, Any]] = {}
    if len(raw_items) >= 8:
        sorted_scores = sorted(s for _, s, _ in raw_items)
        n = len(sorted_scores)
        q85 = sorted_scores[int(n * 0.85)]
        q60 = sorted_scores[int(n * 0.60)]
        q30 = sorted_scores[int(n * 0.30)]
        for pid, score, reason in raw_items:
            if score >= q85 and score >= 45:
                tier, label = 4, "全球焦點"
            elif score >= q60 and score >= 32:
                tier, label = 3, "高度關注"
            elif score >= q30 and score >= 18:
                tier, label = 2, "熱門話題"
            else:
                tier, label = 1, "一般動態"
            out[pid] = {
                "heat_level": tier,
                "heat_label": label,
                "heat_score": score,
                "heat_reason": reason,
            }
    else:
        for pid, score, reason in raw_items:
            tier, label = _tier_info(score)
            out[pid] = {
                "heat_level": tier,
                "heat_label": label,
                "heat_score": score,
                "heat_reason": reason,
            }
    return out
