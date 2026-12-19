"""Public diagnostics and bounded recovery. No network or provider credentials."""
import json
from datetime import timedelta

import pytest
import requests

from scripts import news_summaries as n, update_news as u
from tests.test_news_summaries import NOW, story


def http_error(code, retry=None):
    response = requests.Response()
    response.status_code = code
    response.headers["X-Private"] = "do-not-export"
    response.url = "https://example.invalid/do-not-export"
    if retry is not None:
        response.headers["Retry-After"] = str(retry)
    return requests.HTTPError("do-not-export", response=response)


@pytest.mark.parametrize("error,kind", [
    (requests.ConnectTimeout(), "timeout"),
    (requests.exceptions.SSLError(), "tls"),
    (requests.ConnectionError(), "connection"),
    (ValueError(), "invalid_source"),
    (RuntimeError(), "other"),
    (http_error(503), "http"),
])
def test_safe_subsource_error(error, kind):
    def fail():
        raise error

    items, status = u._group_subsource_status("child", fail)
    assert not items and status["failure_kind"] == kind
    assert status["error"] == ("invalid_source" if kind == "invalid_source" else "fetch_failed")
    assert "do-not-export" not in json.dumps(status)
    assert status.get("http_status") == (503 if kind == "http" else None)


@pytest.mark.parametrize("code,remaining,limited", [(403, "0", True), (403, "4", False), (429, None, True)])
def test_rate_limit_requires_evidence(code, remaining, limited):
    def fail():
        error = http_error(code)
        if remaining:
            error.response.headers["X-RateLimit-Remaining"] = remaining
        raise error

    _, status = u._group_subsource_status("child", fail)
    assert status.get("rate_limit_exhausted", False) is limited
    assert status["http_status"] == code


@pytest.mark.parametrize("retry,waits,count", [(None, [2], 2), (4, [4], 2), (12, [], 1)])
def test_503_defers_unsent_batches_without_rejecting_them(monkeypatch, retry, waits, count):
    delays = []
    monkeypatch.setattr(u.time, "sleep", delays.append)
    monkeypatch.setattr(u, "TRANSLATION_BATCH_MAX_ITEMS", 1)

    def fail(*args):
        raise http_error(503, retry)

    monkeypatch.setattr(u, "_translate_gemini_batch", fail)
    state = u.empty_translation_state()
    candidates = [dict(cache_key=str(i), text="English title", kind="title") for i in range(4)]
    _, status = u.translate_candidate_batches(None, candidates, gemini_api_key="test", state=state, now=NOW)
    assert delays == waits
    assert status["request_count"] == status["failed_count"] == count
    assert status["deferred_503"] == 4 - count
    assert set(state["rejections"]) == {str(i) for i in range(count)}


def test_title_priority_and_outage_recovery(monkeypatch):
    rows = [dict(title="Local software update", summary="Release details follow", ai_score=0.2),
            dict(title="Research model update", ai_score=0.9, first_seen_at=u.iso(NOW))]
    calls = []
    state = u.empty_translation_state()

    def translate(session, texts, *args):
        calls.append(texts)
        if len(calls) == 1:
            raise http_error(503)
        return ["研究模型更新"]

    monkeypatch.setattr(u, "_translate_gemini_batch", translate)
    for minutes in (0, 20, 25):
        status = {}
        out, _, _ = u.add_bilingual_fields(rows, rows, None, {}, 1, translation_state=state,
                                             translation_status=status, gemini_api_key="test",
                                             now=NOW + timedelta(minutes=minutes))
        assert [r["title"] for r in out] == [r["title"] for r in rows]
        if minutes == 0:
            assert status["pending_titles"] == 2
        if minutes == 20:
            assert status["oldest_pending_title_age_seconds"] == 1200
            assert status["previous_outage_titles"] == 1
    assert calls[0] == calls[-1] == [rows[1]["title"]]
    assert status["previous_outage_titles"] == status["recovered_titles"] == 1
    assert out[1]["title_zh"] == "研究模型更新"


@pytest.mark.parametrize("repair,success", [(False, True), (True, True), (True, False)])
def test_summary_outcomes(repair, success):
    valid = "Qwen3.8-27B 支援128K context，公告未提供其他可核對的效能數字。"
    replies = iter((["太短"] if repair else []) + [valid if success else "太短"])
    _, status, cache = n.summarize_stories([story()], generate_fn=lambda *_: next(replies), now=NOW)
    assert status["first_pass_failed"] == status["repair_attempts"] == int(repair)
    assert status["repair_success"] == int(repair and success)
    assert status["first_pass_success"] == int(not repair)
    assert status["failed"] == int(repair) + int(not success)
    assert status["final_failed"] == status["eligible_without_ai_summary"] == int(not success)
    _, cached, _ = n.summarize_stories([story()], cache=cache, api_key="", now=NOW)
    assert cached["eligible_without_ai_summary"] == int(not success)
    assert cached["final_failed"] == 0


def test_503_cooldown_is_title_only_and_bounded(monkeypatch):
    def fail(*args):
        raise http_error(503)

    monkeypatch.setattr(u, "_translate_gemini_batch", fail)
    state = u.empty_translation_state()
    batch = [dict(cache_key=k, kind=k, text="Some input") for k in ("title", "summary")]
    u.translate_candidate_batches(None, batch, gemini_api_key="test", state=state, now=NOW)
    title, summary = (state["rejections"][k] for k in ("title", "summary"))
    assert u._translation_rejection_is_fresh(title, NOW + timedelta(seconds=1499))
    assert not u._translation_rejection_is_fresh(title, NOW + timedelta(seconds=1500))
    assert u._translation_rejection_is_fresh(summary, NOW + timedelta(seconds=1500))
    assert not u._translation_rejection_is_fresh(summary, NOW + timedelta(seconds=1800))


def test_503_does_not_wait_past_budget(monkeypatch):
    def fail(*args):
        raise http_error(503, 5)

    monkeypatch.setattr(u, "_translate_gemini_batch", fail)
    monkeypatch.setattr(u, "TRANSLATION_TOTAL_BUDGET_SECONDS", 5)
    monkeypatch.setattr(u.time, "sleep", lambda *_: pytest.fail("unexpected sleep"))
    monkeypatch.setattr(u, "TRANSLATION_BATCH_MAX_ITEMS", 1)
    batch = [dict(cache_key=k, kind=k, text="Some input") for k in ("title", "summary")]
    _, status = u.translate_candidate_batches(None, batch, gemini_api_key="test", state={}, now=NOW)
    assert status["request_count"] == status["deferred_503"] == 1
