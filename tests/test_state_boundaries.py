"""Characterize state transitions that cross calls and shared budgets."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import requests

from scripts import publisher_policy, reader_excerpts, source_health, update_news as news


NOW = datetime(2026, 12, 25, 16, tzinfo=timezone.utc)


def test_google_budget_orders_close_increment_wait_and_next_feed(monkeypatch):
    events = []
    replies = iter([503, 200, 503, 429, 503])
    adapter = news.GoogleNewsAdapter()

    def send(self, request, **kwargs):
        code = next(replies)
        events.append((request.url, code, self.retries_used, self.failures))
        return SimpleNamespace(
            status_code=code,
            headers={"Retry-After": "0"},
            close=lambda: events.append(("close", self.retries_used, self.failures)),
        )

    def sleep(seconds):
        events.append(("sleep", seconds, adapter.retries_used, adapter.failures))

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    monkeypatch.setattr(news.time, "sleep", sleep)
    monkeypatch.setattr(news.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(news.random, "uniform", lambda a, b: 0.25)
    results = [adapter.send(SimpleNamespace(method="GET", url=url)).status_code
               for url in ("a", "b", "c")]
    assert results == [200, 429, 503]
    assert events == [
        ("a", 503, 0, 0), ("close", 0, 1), ("sleep", 1.75, 1, 1), ("a", 200, 1, 1),
        ("sleep", 1.75, 1, 1), ("b", 503, 1, 1), ("close", 1, 2), ("sleep", 1.75, 2, 2), ("b", 429, 2, 2),
        ("sleep", 3, 2, 3), ("c", 503, 2, 3),
    ]
    assert adapter.failures == 4


def test_nested_policy_restores_exact_registry_after_exception(monkeypatch):
    outer, inner, following = object(), object(), object()
    revisions = iter([outer, inner, following])
    monkeypatch.setattr(publisher_policy, "load_registry", lambda: next(revisions))
    with publisher_policy.generation():
        with pytest.raises(RuntimeError, match="inner failure"):
            with publisher_policy.generation():
                assert publisher_policy.current_registry() is inner
                raise RuntimeError("inner failure")
        assert publisher_policy.current_registry() is outer
    assert publisher_policy.current_registry() is following


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_coverage_seconds_at_gap_and_alert_thresholds(delta):
    history = {"brief_coverage": {"samples": [[0, 1]]}}
    gap = 7200 + delta
    result = source_health.brief_coverage(history, gap, 0, True)
    assert result["empty_seconds"] == (gap if delta <= 0 else 0)

    history["brief_coverage"]["samples"] = [[hour * 3600, 1] for hour in range(12)]
    result = source_health.brief_coverage(history, 43200 + delta, 0, True)
    assert result["over_12h"] is (delta > 0)


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_reader_and_retention_boundaries_preserve_object_identity(delta):
    offset = timedelta(microseconds=delta)
    row = {
        "published_at": (NOW - timedelta(hours=24) + offset).isoformat(),
        "last_seen_at": (NOW - timedelta(days=21) + offset).isoformat(),
    }
    assert news.is_within_reader_window(row, NOW, 24) is (delta >= 0)
    kept = news.prune_archive_records({"row": row}, NOW, 21)
    assert (kept.get("row") is row) is (delta >= 0)
    row["published_at"] = (NOW + offset).isoformat()
    assert news.is_within_reader_window(row, NOW, 24) is (delta <= 0)


def test_revision_history_truncation_and_invalidation():
    previous = {"title": "0"}
    for revision in range(1, 18):
        current = {"title": str(revision), "reader_summary": "stale"}
        news.article_versions.retain_change(current, previous, NOW)
        history = current["article_history"]
        assert history is not previous.get("article_history")
        assert [r["title"] for r in history] == [
            str(i) for i in range(max(0, revision - 16), revision)
        ]
        assert current["article_history_truncated"] is (revision > 16)
        assert "reader_summary" not in current
        previous = current


def test_dedupe_consumes_random_choices_even_for_singletons(monkeypatch):
    draws = []

    def choose(rows):
        draws.append([row["id"] for row in rows])
        return rows[-1]

    monkeypatch.setattr(news.random, "choice", choose)
    rows = [{"id": key, "title": "Same", "url": "https://example.org/item"}
            for key in ("a", "b")]
    selected = news.dedupe_items_by_title_url(rows, random_pick=True)
    assert selected[0] is rows[1]
    assert draws == [["a", "b"], ["b"]]
    news.dedupe_items_by_title_url(rows, random_pick=False)
    assert draws == [["a", "b"], ["b"]]


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_title_retry_is_inclusive_and_only_once(delta):
    rejected = {"reason": "invalid_translation", "created_at": NOW.isoformat()}
    instant = NOW + timedelta(minutes=30, microseconds=delta)
    assert news._translation_title_retry_due(rejected, instant) is (delta >= 0)
    rejected["title_retry_attempted"] = True
    assert not news._translation_title_retry_due(rejected, instant)


def test_excerpt_lookup_survives_deadline_without_retrying_failed_url(monkeypatch):
    urls = [f"https://huggingface.co/blog/{name}" for name in ("bad", "late", "hit")]
    rows = [{"url": url} for url in [urls[0], *urls]]
    events = []
    ticks = iter([0, 19.999, 20])

    def clock():
        value = next(ticks)
        events.append(value)
        return value

    def fetch(url):
        events.append(url)
        raise TimeoutError("offline")

    monkeypatch.setattr(reader_excerpts, "time", SimpleNamespace(monotonic=clock))
    cache = {urls[2]: "x" * 80}
    ai, all_rows, texts, status = reader_excerpts.enrich(rows, rows, None, cache, fetcher=fetch)
    assert events == [0, 19.999, urls[0], 20]
    assert status == {"attempted": 1, "cache_hits": 1, "available": 1, "failed": 1}
    assert texts == cache
    assert ai[-1]["reader_summary"] == all_rows[-1]["reader_summary"] == cache[urls[2]]
    assert ai[-1] is not all_rows[-1]
    assert "reader_summary" not in rows[-1]
