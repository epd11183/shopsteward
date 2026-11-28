"""CHANNEL RESULTS brief section: pure per-channel sums over observed Buffer posts."""

from datetime import date

from shopsteward.pipeline.ops.brief import channel_results, render_text
from shopsteward.pipeline.ops.models import Brief

AS_OF = date(2026, 11, 28)


def _post(pid, channel="pinterest", *, day="2026-11-20", action_id=None, status="sent", **metrics):
    return pid, {
        "post_id": pid,
        "channel": channel,
        "status": status,
        "sent_at": f"{day}T14:00:00+00:00",
        "metrics": metrics,
        "action_id": action_id,
    }


def _by(posts, channel):
    r = {x.channel: x for x in channel_results(dict(posts), AS_OF)}
    return r[channel]


def test_sums_across_posts_and_counts_reporters():
    r = _by(
        [
            _post("a", action_id="x", impressions=100, pin_clicks=5, saves=2),
            _post("b", action_id="y", impressions=50, pin_clicks=7, saves=1),
        ],
        "pinterest",
    )
    assert (r.impressions.total, r.clicks.total, r.saves.total) == (150, 12, 3)
    assert r.clicks.reported == 2


def test_absent_is_not_zero():
    r = _by(
        [_post("a", pin_clicks=4, impressions=10), _post("b", impressions=5)],
        "pinterest",
    )
    assert (r.clicks.total, r.clicks.reported) == (4, 1)
    assert r.saves.total is None and r.saves.reported == 0  # never reported -> not 0
    assert r.impressions.reported == 2


def test_explicit_zero_counts_as_reported():
    r = _by([_post("a", pin_clicks=0)], "pinterest")
    assert (r.clicks.total, r.clicks.reported) == (0, 1)


def test_window_and_status_exclusion():
    r = _by(
        [
            _post("in", day="2026-10-29", pin_clicks=1),  # exactly 30 days
            _post("old", day="2026-10-28", pin_clicks=100),
            _post("sched", status="scheduled", pin_clicks=100),
        ],
        "pinterest",
    )
    assert r.posts_ours + r.posts_other == 1
    assert r.clicks.total == 1


def test_ours_vs_other_split():
    r = _by([_post("a", action_id="x"), _post("b"), _post("c")], "pinterest")
    assert (r.posts_ours, r.posts_other) == (1, 2)


def test_facebook_uses_clicks_key_not_pin_clicks():
    r = _by([_post("a", "facebook", clicks=3, pin_clicks=99)], "facebook")
    assert r.clicks.total == 3


def test_instagram_has_no_clicks_and_says_so():
    ig = _by([_post("a", "instagram", views=10, clicks=9, saves=1)], "instagram")
    assert ig.clicks is None
    text = render_text(Brief(generated_at=AS_OF, window_days=30, channel_results=[ig]))
    assert "CHANNEL RESULTS" in text
    assert "clicks not reported by Instagram" in text
    assert "saves 1 (1 of 1 posts reported)" in text


def test_render_shows_reporter_counts():
    r = _by([_post("a", pin_clicks=4), _post("b", action_id="x")], "pinterest")
    text = render_text(Brief(generated_at=AS_OF, window_days=30, channel_results=[r]))
    assert "clicks 4 (1 of 2 posts reported)" in text
    assert "impressions not reported" in text
    assert "1 ours, 1 other" in text


def test_instagram_views_count_as_its_reach_metric_and_totals_print_whole():
    ig = _by([_post("a", "instagram", views=1234567, saves=1)], "instagram")
    assert ig.impressions.total == 1234567
    text = render_text(Brief(generated_at=AS_OF, window_days=30, channel_results=[ig]))
    assert "views 1,234,567 (1 of 1 posts reported)" in text
