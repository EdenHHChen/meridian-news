from __future__ import annotations

from app.services.ai_service import build_rule_briefing
from app.services.translator import needs_translation


def test_needs_translation_languages():
    assert needs_translation("Federal Reserve announces rate decision today amid strong labor data.") is True
    assert needs_translation("中華職棒總冠軍賽今日在台北大巨蛋開打，吸引四萬名球迷進場。") is False
    # Japanese NPB headline with kanji + hiragana/katakana MUST be translated
    assert needs_translation("プロ野球の日本シリーズ開幕、大谷翔平選手が古巣にエールを送る。") is True
    assert needs_translation("阪神タイガースが巨人に勝利して首位をキープ。") is True
    assert needs_translation("ok") is False


def test_rule_briefing_clusters_cross_channel_stories():
    posts = [
        {
            "id": 1,
            "channel_id": 1,
            "channel_name": "Donald Trump",
            "channel_is_vip": True,
            "categories": ["politics", "economy"],
            "title": "",
            "content_text": "Major tariff announcement affecting global semiconductors and markets.",
            "content_zh": "宣布影響全球半導體與市場的重大關稅措施。",
            "published_at": "2026-12-25T08:00:00Z",
            "matched_highlights": ["tariff"],
            "is_fallback_coverage": False,
        },
        {
            "id": 2,
            "channel_id": 2,
            "channel_name": "CNBC Economy",
            "channel_is_vip": False,
            "categories": ["economy"],
            "title": "Markets react to new tariff policy announcement",
            "content_text": "Investors weigh semiconductor supply chain impacts after tariff update.",
            "content_zh": "投資人評估新關稅政策對半導體供應鏈的影響。",
            "published_at": "2026-12-25T07:45:00Z",
            "matched_highlights": ["tariff"],
            "is_fallback_coverage": False,
        },
        {
            "id": 3,
            "channel_id": 3,
            "channel_name": "ESPN NFL",
            "channel_is_vip": False,
            "categories": ["sports"],
            "title": "NFL Week 16 playoff picture breakdown",
            "content_text": "Chiefs and Bills battle for top seed.",
            "content_zh": "酋長隊與比爾隊爭奪頭號種子。",
            "published_at": "2026-12-25T06:00:00Z",
            "matched_highlights": ["NFL"],
            "is_fallback_coverage": False,
        },
    ]
    res = build_rule_briefing(posts, scope_category="all", time_window="24h")
    assert res["mode"] == "rule"
    assert "Donald Trump" in res["summary_markdown"]
    assert len(res["vip_watch"]) == 1
    assert len(res["clusters"]) >= 1
    assert {1, 2}.issubset(set(res["clusters"][0]["post_ids"]))
