"""Offline regressions for source outages and bounded summary repairs."""
import json
import sys
from datetime import timedelta

import pytest
import requests

from scripts import news_summaries as n, update_news as u
from scripts.summary_facts import money_supported, numbers_supported
from tests.test_news_summaries import NOW, story
from tests.test_review_source_boundaries import GOOD, EMPTY
from tests.test_signal_integration import generation, read
from tests.test_claude_code_releases import official_session


def test_opml_history_survives_peer_success_and_recovers(monkeypatch, tmp_path):
    feeds = [{"title": "Duplicate label", "xml_url": "https://example.test/" + name}
             for name in ("good", "broken")]
    monkeypatch.setattr(u, "parse_opml_subscriptions", lambda _: feeds)

    def get(url, **kwargs):
        if url.endswith("broken") and attempt < 3:
            raise requests.TooManyRedirects("private-test-message")
        response = requests.Response()
        response.status_code = 200
        response._content = GOOD
        return response

    monkeypatch.setattr(u.requests, "get", get)
    prior = {}
    for attempt in range(4):
        now = NOW + timedelta(minutes=30 * attempt)
        items, group, details = u.fetch_opml_rss(now, tmp_path / "offline.opml")
        assert group["ok"] and items
        alerts = u.apply_source_health_history([group], prior, now)
        assert "private-test-message" not in json.dumps([group, details, alerts])
        assert len(group["subsources"]) == 2
        if attempt < 3:
            assert group["degraded"]
            failed, = [x for x in group["subsources"] if not x["ok"]]
            assert failed["failure_kind"] == "redirect_loop"
            assert failed["consecutive_failures"] == attempt + 1
            if attempt == 2:
                assert alerts[0]["source_id"] == failed["source_id"]
                assert "https:" not in json.dumps(alerts)
            else:
                assert not alerts
        else:
            assert not alerts and not group["degraded"]
            assert all(x["consecutive_failures"] == 0 for x in group["subsources"])
            assert any(x.get("recovered_at") == u.iso(now) for x in group["subsources"])
        prior = {"sites": [group]}


@pytest.mark.parametrize("native,display", [
    ("5,000 yuan", "人民幣 5,000 元"),
    ("5,000 Chinese yuan", "5,000 元人民幣"),
    ("5,000 CNY", "人民幣 5000 元"),
    ("5 million yuan", "人民幣 500 萬元"),
    ("RMB 5000", "人民币5000元"),
    ("5,000 yuan", "5,000 人民幣"),
])
def test_yuan_equivalence(native, display):
    assert money_supported(display, native)
    assert numbers_supported(display, native)


@pytest.mark.parametrize("native,display", [
    ("5000 yuan", "5000 美元"), ("5000 yuan", "人民幣50000元"),
    ("5000 yuan", "5000元"), ("5000 yuan", "5000日圓"),
    ("5000 yuan", "人民幣5000美元"), ("5000 yuan", "新臺幣5000元"),
    ("5000 Yuanlong", "人民幣5000元"), ("5000 yuan", "5000%"),
    ("5000 dollars", "人民幣5000元"),
])
def test_wrong_yuan_fact_is_not_supported(native, display):
    assert not numbers_supported(display, native)
    if "%" not in display:
        assert not money_supported(display, native)


def test_google_retries_shared_across_paths(monkeypatch):
    calls = []

    def send(self, request, **kwargs):
        calls.append(request.url)
        response = requests.Response()
        response.status_code = 200 if request.url.endswith("ok") else 503
        response._content = b""
        response._content_consumed = True
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    monkeypatch.setattr(u.time, "sleep", lambda _: None)
    with u.create_session() as session:
        for i in range(9):
            response = session.get(f"https://news.google.com/rss/search?q={i}")
            assert response.status_code == 503
        assert len(calls) == 10  # two consecutive 503s pause further retries
        assert session.get_adapter(calls[0]).metrics()["google_news_retries_paused"]
        assert session.get("https://news.google.com/rss/ok").status_code == 200
        assert session.get_adapter("https://example.test/feed").max_retries.total == 3


def test_release_cooldown_and_resume(monkeypatch):
    monkeypatch.setattr(u, "OFFICIAL_AI_FEEDS", ())
    session = official_session()
    original = session.get
    calls = []

    def get(url, **kwargs):
        if url != u.claude_code_source.API_URL:
            return original(url, **kwargs)
        calls.append(url)
        response = requests.Response()
        response.status_code = 403
        response._content_consumed = True
        response.headers.update({"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(int(NOW.timestamp()) + 2700)})
        return response

    session.get = get
    prior = {}
    for minute in (0, 30, 45):
        now = NOW + timedelta(minutes=minute)
        until = u.claude_retry_at(prior, now)
        _, group = u.fetch_official_ai_updates_with_status(session, now, retry_at=until)
        group["site_id"] = "official_ai"
        alerts = u.apply_source_health_history([group], prior, now)
        child = next(s for s in group["subsources"] if s["source_id"] == "claude_code_releases")
        assert child["attempted"] == (minute != 30)
        assert child["consecutive_failures"] == (2 if minute == 45 else 1)
        assert not alerts and group["ok"] and group["degraded"]
        prior = {"sites": [group]}
    assert len(calls) == 2


def test_summary_repair_uses_reason_and_outcome_counts():
    calls = []
    def generate(prompt, _):
        calls.append(prompt)
        if len(calls) == 1:
            return "Qwen3.8-27B 支援999K context，公告未提供其他可核對的效能數字。"
        return "Qwen3.8-27B 支援128K context，公告未提供其他可核對的效能數字。"
    _, status, _ = n.summarize_stories([story()], generate_fn=generate, now=NOW)
    assert len(calls) == 2 and "999K" not in calls[1]
    assert status["repair_outcomes"]["validation_numeric_grounding"] == {"success": 1, "failed": 0}
    assert status["final_failure_reasons"] == {}


def test_release_deadline_requires_bounded_evidence():
    for code, headers, seconds in [
        (403, {}, None),
        (403, {"X-RateLimit-Reset": str(int(NOW.timestamp()) + 30)}, None),
        (403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "invalid"}, None),
        (429, {"Retry-After": "120"}, 120),
        (429, {"Retry-After": "7200"}, 3600),
        (503, {"Retry-After": "300"}, None),
    ]:
        response = requests.Response()
        response.status_code = code
        response.headers.update(headers)
        until = u._release_cooldown(requests.HTTPError(response=response), NOW)
        assert until == (NOW + timedelta(seconds=seconds) if seconds else None)
    assert u.claude_retry_at({"sites": 1}, NOW) is None
    assert u.claude_retry_at({"sites": [{"site_id": "official_ai", "subsources": 1}]}, NOW) is None


@pytest.mark.parametrize("code,delay", [(429, "1"), (503, "60"), (403, "0")])
def test_google_no_retry_on_long_wait_or_throttle(monkeypatch, code, delay):
    def send(self, request, **kwargs):
        response = requests.Response()
        response.status_code = code
        response.headers["Retry-After"] = delay
        response._content = b""
        response._content_consumed = True
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    monkeypatch.setattr(u.time, "sleep", lambda *_: pytest.fail("unexpected retry"))
    with u.create_session() as session:
        url = "https://news.google.com/rss/search?q=query"
        assert session.get(url).status_code == code
        assert session.get_adapter(url).max_retries.total == 0
        assert session.get_adapter(url).retries_used == 0


def test_calendar_ordinal_is_not_a_required_model_name():
    text = "本週消息整理多家企業的人工智慧工具更新，內容涵蓋模型發布與開發工具的使用變化。"
    title = "RuntimeWire's top stories of the week: Dec 13th-19th, 2026"
    assert n.validate_generated_summary(text, source_text=title) == text
    with pytest.raises(ValueError, match="versioned name"):
        n.validate_generated_summary(text, source_text="Qwen3.8-27B " + title)


def test_repeated_identical_repairs_stop_but_new_material_gets_full_budget():
    cache = {}
    attempts = []

    def bad(*args):
        attempts.append(True)
        return "短"

    for hour in (0, 6, 12):
        _, status, cache = n.summarize_stories(
            [story()], cache=cache, generate_fn=bad, now=NOW + timedelta(hours=hour))
        assert status["final_failure_reasons"] == {"validation_length": 1}
        assert status["repeated_repair_skips"] == int(hour == 12)
        assert status["repair_attempts"] == int(hour != 12)
    assert len(attempts) == 5
    changed = story(summary="Qwen3.8-27B 的新公告列出128K context與工具使用支援。")
    _, status, _ = n.summarize_stories([changed], cache=cache, generate_fn=bad, now=NOW + timedelta(hours=13))
    assert status["repair_attempts"] == 1 and len(attempts) == 7


def test_yuan_translation_and_summary_share_validation():
    title = "Shanghai launches automatic monthly AI-token subsidies of up to 5,000 yuan for microbusinesses"
    translated = "上海推出微型企業人工智慧代幣補貼，每家每月最多可獲得人民幣 5,000 元。"
    assert money_supported(translated, title)
    assert n.validate_generated_summary(translated, source_text=title) == translated
    assert not money_supported(translated.replace("5,000", "50,000"), title)
    assert not money_supported("人民幣 2026 元", "Yuan 2026")
    assert money_supported("5,000 元 人民幣", title)


def test_opml_persistent_failure_in_generated_status(generation, monkeypatch):
    output, _ = generation
    opml = output.parent / "offline.opml"
    opml.write_text(
        '<opml version="2.0"><body>'
        '<outline text="Down" xmlUrl="https://example.test/broken"/>'
        '<outline text="Empty" xmlUrl="https://example.test/empty"/>'
        '</body></opml>', encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--rss-opml", str(opml)])

    def get(url, **kwargs):
        if url.endswith("broken") and round_number < 4:
            raise requests.TooManyRedirects("private-test-message")
        response = requests.Response()
        response.status_code = 200
        response._content = EMPTY
        return response

    monkeypatch.setattr(u.requests, "get", get)
    for round_number in range(1, 5):
        assert u.main() == 0
        status = read(output, "source-status.json")
        assert "private-test-message" not in json.dumps(status)
        site = next(row for row in status["sites"] if row["site_id"] == "opmlrss")
        assert len(site["subsources"]) == 2
        assert len(status["persistent_failures"]) == int(round_number == 3)
        if round_number == 4:
            assert any(row.get("recovered_at") for row in site["subsources"])
