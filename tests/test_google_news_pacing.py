from datetime import datetime, timezone
from email.utils import format_datetime
from types import SimpleNamespace

import pytest
import requests

from scripts import corroboration, publisher_policy, update_news as u


@pytest.mark.parametrize("header", ["60", format_datetime(datetime.fromtimestamp(1060, timezone.utc), usegmt=True)])
def test_shared_deadline_defers_without_failure(monkeypatch, header):
    clock = [1000.0]
    sent = []
    def send(self, request, **kwargs):
        sent.append(clock[0])
        return SimpleNamespace(status_code=429 if len(sent) == 1 else 200, headers={"Retry-After": header})

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    monkeypatch.setattr(u.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(u.time, "time", lambda: clock[0])
    monkeypatch.setattr(u.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    adapter = u.GoogleNewsAdapter()
    request = SimpleNamespace(method="GET")
    assert adapter.send(request).status_code == 429
    _, status = u._group_subsource_status("meta_ai_news", lambda: adapter.send(request))
    assert status["skipped"] and status["ok"] is None and status["error"] is None
    clock[0] += 55
    assert adapter.send(request).status_code == 200
    assert adapter.send(request).status_code == 200
    assert sent == [1000, 1060, 1063]
    assert adapter.metrics() == {
        "google_news_retries": 0, "google_news_failed_attempts": 1,
        "google_news_initial_requests": 3, "google_news_429": 1, "google_news_503": 0,
        "google_news_wait_ms": 8000, "google_news_retry_after": 1,
        "google_news_deferred": 1, "google_news_retries_paused": False,
    }


def test_active_routes_and_archived_publisher_identity():
    active = [*u.OFFICIAL_AI_FEEDS, *u.CURATED_AI_MEDIA_FEEDS, *u.TW_MEDIA_FEEDS]
    assert {f["source_id"] for f in active if "news.google.com/rss" in f["xml_url"]} == {
        "reuters_ai_news", "meta_ai_news", "deepseek_news", "xai_grok_news", "bnext_news",
    }
    assert "news.google.com/rss" in u.KR36_AI_FALLBACK_FEED_URL
    for site, old in u.LEGACY_GOOGLE_FEEDS:
        feed = next(f for f in active if f["source_id"] == old["source_id"])
        label = feed["title"]
        item = dict(site_id=site, source=label, title="New AI model", url=f"https://{feed['allowed_host']}/blog/example")
        public = publisher_policy.annotate(item, feeds=u.publisher_feed_configs())
        assert public["ingress"]["kind"] == "public_feed"
        assert public["publisher"]["publisher_id"] == {
            "Epoch AI": "epoch", "The Information": "the_information", "Google Cloud Blog": "google"
        }[label]
        if label == "Epoch AI":
            assert corroboration.identity(public)[0] is None
        bridge = dict(item, source=old["title"], title="New AI model - " + label,
                      url="https://news.google.com/rss/articles/old")
        archived = publisher_policy.annotate(bridge, feeds=u.publisher_feed_configs())
        assert archived["ingress"]["kind"] == "google_news"
        assert u.dedupe_same_publisher_items([bridge, item]) == [item]


def test_slow_request_consumes_spacing_and_new_round_resets(monkeypatch):
    clock = [100.0]
    replies = iter([429, 200, 200])
    def send(self, request, **kwargs):
        clock[0] += 4
        return SimpleNamespace(status_code=next(replies), headers={})

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    monkeypatch.setattr(u.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(u.time, "sleep", lambda _: pytest.fail("unnecessary delay"))
    adapter = u.GoogleNewsAdapter()
    request = SimpleNamespace(method="GET")
    assert adapter.send(request).status_code == 429
    assert adapter.send(request).status_code == 200
    fresh = u.GoogleNewsAdapter()
    assert fresh.send(request).status_code == 200
    assert fresh.metrics()["google_news_429"] == 0


@pytest.mark.parametrize("name", ["The Information", "Epoch AI"])
def test_native_atom_filters_external_links_and_preserves_timestamp(name):
    feed = next(f for f in u.CURATED_AI_MEDIA_FEEDS if f["title"] == name)
    url = f"https://{feed['allowed_host']}/article/example"
    entries = "".join(
        f'<entry><title>AI investment</title><link href="{link}"/>'
        '<published>2026-12-31T07:00:00Z</published></entry>'
        for link in ["https://example.org/other", url]
    )
    data = f'<feed xmlns="http://www.w3.org/2005/Atom">{entries}</feed>'.encode()
    now = datetime(2026, 12, 31, 8, tzinfo=timezone.utc)
    rows = u.parse_curated_ai_media_feed_items(data, feed, now, validate_group_feed=True)
    assert [(row.url, row.published_at) for row in rows] == [(url, now.replace(hour=7))]
