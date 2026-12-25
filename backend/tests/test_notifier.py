from __future__ import annotations

from datetime import datetime

from app.config import TAIPEI_TZ
from app.services.notifier import build_osascript_args, is_quiet_hours, summarize_notification_batch


def test_quiet_hours_midnight_wrap():
    assert is_quiet_hours(datetime(2026, 12, 25, 23, 30, tzinfo=TAIPEI_TZ), True, "23:00", "08:00") is True
    assert is_quiet_hours(datetime(2026, 12, 26, 2, 0, tzinfo=TAIPEI_TZ), True, "23:00", "08:00") is True
    assert is_quiet_hours(datetime(2026, 12, 26, 7, 59, tzinfo=TAIPEI_TZ), True, "23:00", "08:00") is True
    assert is_quiet_hours(datetime(2026, 12, 26, 8, 0, tzinfo=TAIPEI_TZ), True, "23:00", "08:00") is False
    assert is_quiet_hours(datetime(2026, 12, 25, 22, 59, tzinfo=TAIPEI_TZ), True, "23:00", "08:00") is False
    assert is_quiet_hours(datetime(2026, 12, 25, 23, 30, tzinfo=TAIPEI_TZ), False, "23:00", "08:00") is False


def test_quiet_hours_same_day():
    assert is_quiet_hours(datetime(2026, 12, 25, 13, 30, tzinfo=TAIPEI_TZ), True, "13:00", "15:00") is True
    assert is_quiet_hours(datetime(2026, 12, 25, 15, 0, tzinfo=TAIPEI_TZ), True, "13:00", "15:00") is False


def test_osascript_argv_safety():
    args = build_osascript_args('Title "with" quotes', "Sub\\slash", "Line 1\nLine 2 \"quoted\" 'single'")
    assert args[0] == "osascript"
    assert "--" in args
    tail = args[args.index("--") + 1 :]
    assert "\n" not in tail[0]
    assert 'Line 1 Line 2 "quoted" \'single\'' == tail[0]


def test_summarize_notification_batch():
    single = summarize_notification_batch(
        [{"channel_name": "Donald Trump", "channel_is_vip": True, "content_zh": "關稅新聲明"}]
    )
    assert single == ("WorldPulse · VIP 更新", "Donald Trump", "關稅新聲明")

    multi = summarize_notification_batch(
        [
            {"channel_name": "Donald Trump", "channel_is_vip": True, "content_zh": "貼文1"},
            {"channel_name": "Elon Musk", "channel_is_vip": True, "content_zh": "貼文2"},
            {"channel_name": "Fox News", "channel_is_vip": False, "content_zh": "貼文3"},
        ]
    )
    assert multi is not None
    assert "VIP" in multi[0]
    assert "共 3 則" in multi[1]
