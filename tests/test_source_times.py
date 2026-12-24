"""B09 clock repair must precede reader filtering and stay stable across refreshes."""
from datetime import timedelta
from types import SimpleNamespace

import pytest

from scripts import update_news as u
from tests.test_editorial_candidates import sample


NOW = u.parse_iso("2026-12-24T09:43:20Z")


def ithome(**changes):
    return dict({"site_id": "tw_media", "source": "iThome", "url": "https://www.ithome.com.tw/news/1",
                 "first_seen_at": "2026-12-24T04:35:52Z", "published_at": "2026-12-24T12:12:55Z"}, **changes)


@pytest.mark.parametrize("raw,seen", [
    ("12:12:55", "04:35:52"), ("01:12:50", "05:05:52"), ("10:12:30", "04:05:38"),
    ("08:12:00", "00:35:40"), ("12:12:00", "04:00:00")])
def test_malformed_feed_uses_stable_first_observation(raw, seen):
    stamp = "2026-12-24T" + raw + "Z"
    row = ithome(published_at=stamp, first_seen_at="2026-12-24T" + seen + "Z")
    u.normalize_source_times({"a": row}, NOW)
    assert row["published_at"] == row["first_seen_at"]
    assert row["source_published_at"] == stamp
    parent, event, ref, _ = sample()
    ref.update({k: row[k] for k in ("published_at", "source_published_at", "publication_time_basis")})
    source = u.editorial_candidates.build(parent)["items"][0]["sources"][0]
    assert source["publication_time_basis"] == "ithome_first_seen"
    assert source["source_published_at"] == stamp
    assert source["published_at"] == row["first_seen_at"]


@pytest.mark.parametrize("changes", [
    {"site_id": "official_ai"}, {"source": "another"}, {"url": "https://ithome.com.tw.example.com"},
    {"published_at": "2026-12-24T12:13:00Z"}, {"ithome_naive_clock": False},
    {"first_seen_at": None}, {"first_seen_at": "2026-12-24T11:30:00Z"}])
def test_do_not_guess_unrelated_times(changes):
    row = ithome(**changes)
    stats = u.normalize_source_times({"a": row}, NOW)
    assert row == ithome(**changes)
    assert stats["future_before"] == stats["future_after"] == 1


def test_old_import_does_not_restart_window():
    row = ithome(published_at="2026-12-22T10:12:30Z")
    u.normalize_source_times({"a": row}, NOW)
    assert row["publication_time_basis"] == "ithome_hour_estimate"
    assert not u.is_within_reader_window(row, NOW, 24)


@pytest.mark.parametrize("hours,correct", [(0, False), (5, False), (6, True), (7.9, True), (8, True), (9, False)])
def test_infoq_only_for_local_clock_signature(hours, correct):
    raw = NOW + timedelta(hours=hours)
    row = dict(site_id="opmlrss", url="https://www.infoq.cn/article/123",
               first_seen_at=u.iso(NOW), published_at=u.iso(raw))
    stats = u.normalize_source_times({"a": row}, NOW)
    assert stats["corrected"] == ({"infoq_utc8": 1} if correct else {})
    assert row["published_at"] == u.iso(raw - timedelta(hours=8) if correct else raw)
    assert u.normalize_source_times({"a": row}, NOW) == stats
    if correct:
        assert u.is_within_reader_window(row, NOW, 24)


def test_actual_rss_refresh_and_repaired_feed(monkeypatch):
    feed = next(f for f in u.TW_MEDIA_FEEDS if f["source_id"] == "ithome")
    monkeypatch.setattr(u, "TW_MEDIA_FEEDS", [feed])
    archive = {}
    for minute, suffix in enumerate(["", "", " GMT"]):
        now = NOW - timedelta(hours=5) + timedelta(minutes=minute)
        body = f"""<rss version="2.0"><channel><item><title>OpenAI 發布全新 AI 模型</title>
            <link>https://www.ithome.com.tw/news/1</link>
            <pubDate>2026-12-24  12:12:55{suffix}</pubDate></item></channel></rss>"""
        response = SimpleNamespace(content=body.encode(), raise_for_status=lambda: None)
        raw, = u.fetch_tw_media(SimpleNamespace(get=lambda *a, **kw: response), now)
        u.merge_raw_items_into_archive(archive, [raw], now)
        u.normalize_source_times(archive, now)
        row, = archive.values()
        assert not row.get("article_history")
        assert row["published_at"] == ("2026-12-24T12:12:55Z" if suffix else u.iso(NOW - timedelta(hours=5)))
        assert ("publication_time_basis" in row) == (not suffix)
