from __future__ import annotations

from app.adapters.base import NormalizedPost
from app.services.filter_engine import evaluate_post


def _post(text: str, *, title: str = "", media: list[str] | None = None, is_reply: bool = False, is_repost: bool = False, is_fallback: bool = False) -> NormalizedPost:
    return NormalizedPost(
        external_id="1",
        url="https://x.com/elonmusk/status/1",
        author_name="Elon Musk",
        author_handle="@elonmusk",
        title=title,
        content_text=text,
        media_urls=media or [],
        published_at="2026-12-25T08:00:00Z",
        is_reply=is_reply,
        is_repost=is_repost,
        is_fallback_coverage=is_fallback,
    )


def test_filters_reply_repost_and_ultra_short():
    ch = {"include_replies": False, "include_reposts": False, "include_short_posts": False}

    assert evaluate_post(_post("@someone interesting point"), ch).noise_flag == "reply"
    assert evaluate_post(_post("RT @nasa Launching soon!"), ch).noise_flag == "repost"
    assert evaluate_post(_post("ReTruthed @realDonaldTrump: Hello"), ch).noise_flag == "repost"
    assert evaluate_post(_post("!"), ch).noise_flag == "ultra_short"
    assert evaluate_post(_post("True"), ch).noise_flag == "ultra_short"
    assert evaluate_post(_post("🔥🔥💯"), ch).noise_flag == "ultra_short"
    assert evaluate_post(_post("Short text"), ch).noise_flag == "ultra_short"

    # With media it should NOT be filtered as ultra_short
    assert evaluate_post(_post("Nice!", media=["https://img.example.com/a.jpg"]), ch).noise_flag == "none"

    # Substantive post passes
    dec = evaluate_post(_post("Starship flight 12 orbital test is scheduled for next Friday morning."), ch)
    assert dec.noise_flag == "none"


def test_channel_overrides_allow_filtered_types():
    ch = {"include_replies": True, "include_reposts": True, "include_short_posts": True}
    assert evaluate_post(_post("@someone hi"), ch).noise_flag == "none"
    assert evaluate_post(_post("RT @nasa Launch"), ch).noise_flag == "none"
    assert evaluate_post(_post("True"), ch).noise_flag == "none"


def test_highlight_word_boundary_and_cjk_and_mute():
    ch = {"include_replies": False, "include_reposts": False, "include_short_posts": False}
    highlights = ["AI", "F1", "Fed", "rate cut", "中華職棒"]
    mutes = ["giveaway", "免費抽獎"]

    # AI must NOT falsely match Taiwan or again
    d1 = evaluate_post(_post("Taiwan semiconductor exports rose again sharply this quarter."), ch, highlights, mutes)
    assert "AI" not in d1.matched_highlights

    # AI, Fed, rate cut, F1, 中華職棒 DO match
    d2 = evaluate_post(
        _post("Open AI model and Fed rate cut drive markets while F1 testing starts for 中華職棒 fans."),
        ch,
        highlights,
        mutes,
    )
    assert set(d2.matched_highlights) == {"AI", "Fed", "rate cut", "F1", "中華職棒"}

    # Mute overrides everything
    d3 = evaluate_post(_post("Massive AI giveaway! Click link now!"), ch, highlights, mutes)
    assert d3.noise_flag == "muted"
    assert "giveaway" in d3.noise_reason
