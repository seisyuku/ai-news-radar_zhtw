"""Lulu queue safety, candidate recall and full refresh integration."""
import copy
import json

import pytest

from scripts import editorial_candidates as ed, update_news as news
from tests.test_signal_selection import article, bundle
from tests.test_signal_integration import generation, read, browser_result


def sample():
    row = article(title="OpenAI reportedly negotiates exclusive access deals",
                  summary="According to a report, OpenAI is in talks. It declined to comment.",
                  url="https://example.org/original", site_id="opmlrss", source="private-label",
                  business_events=[])
    parent, daily, _ = bundle([row])
    assert not daily["items"]
    parent["window_hours"] = 24
    event, = parent["brief_events"]["events"]
    source, = event["sources"]
    annotation, = parent["publisher_governance"]["articles"]
    return parent, event, source, annotation


def test_unknown_publisher_and_uncertainty_survive_without_private_metadata():
    parent, event, ref, annotation = sample()
    ref["ingress"]["feed_url"] = "https://example.org/private-feed"
    ref["summary_zh"] = "已證實成交"
    original = copy.deepcopy(parent)
    output = ed.build(parent)
    assert parent == original
    item, = output["items"]
    source, = item["sources"]
    assert item["verification"] == "unverified" and item["priority"] == "Full"
    assert source["title"] == ref["source_material"]["title"]
    assert set(source["signals"]) >= {"negotiation", "reported", "no_comment"}
    assert source["publisher_status"] == "unknown" and source["domain"] == "example.org"
    assert not annotation["source_policy"]["allow_featured"]
    for text in ("private-label", "private-feed", "已證實成交", "ingress", "corroboration_key"):
        assert text not in json.dumps(output, ensure_ascii=False)


@pytest.mark.parametrize("url", [
    "https://localhost/private", "https://127.0.0.1/test", "https://user:pass@example.org/path",
    "https://example.org/download.pdf", "https://example.org/story?token=private",
    "https://example.org/story?auth=x", "https://example.org/story?access%5Ftoken=test",
    "https://news.google.com/rss/articles/no-publisher",
])
def test_unsafe_references_are_not_propagated(url):
    parent, _, ref, _ = sample()
    ref["url"] = url
    assert ed.build(parent)["items"] == []


@pytest.mark.parametrize("field,value", [
    ("role", "past_phase"), ("phase_id", "wrong"), ("eligible", False),
    ("expires_at", "2025-01-01T00:00:00Z"), ("allow_general", False), ("scope", "out_of_scope"),
])
def test_candidate_gate_is_independent_of_featured_but_respects_scope(field, value):
    parent, event, ref, annotation = sample()
    target = next(x for x in [event, ref, annotation["source_policy"], annotation["qualification"]] if field in x)
    target[field] = value
    assert not ed.build(parent)["items"]


def test_repeated_urls_and_conflicts():
    parent, event, ref, annotation = sample()
    ref["source_material"]["summary"] = "Company denies the claim."
    event["sources"].append(copy.deepcopy(ref))
    item, = ed.build(parent)["items"]
    source, = item["sources"]
    assert "denial" in source["signals"]
    assert item["event_id"] == event["brief_event_id"]
    parent["publisher_governance"]["brief_generation_id"] = "stale"
    result = ed.build(parent)
    assert result["status"] == "unavailable" and result["items"] == []


def test_real_refresh_writes_independent_current_queue(generation):
    output, calls = generation
    assert news.main() == 0
    parent = read(output, "stories-merged.json")
    data = read(output, "editorial-candidates.json")
    assert data == ed.build(parent)
    assert data["status"] == "ready" and data["total_items"] > 0
    assert data["generation_id"] == parent["publisher_governance"]["generation_id"]
    assert not calls and browser_result(output)["ready"]
    assert news.main() == 0
    assert read(output, "editorial-candidates.json")["items"] == data["items"]


def test_google_bridge_requires_publisher_and_keeps_attribution():
    parent, _, ref, annotation = sample()
    ref["url"] = "https://news.google.com/rss/articles/abc"
    annotation["publisher"].update(domain="example.org", status="reported")
    source = ed.build(parent)["items"][0]["sources"][0]
    assert source["domain"] == "example.org" and source["retrieval"] == "bridge"
    assert source["publisher_status"] == "reported"


def test_weak_source_cannot_keep_private_text_or_borrow_generated_evidence():
    parent, _, ref, _ = sample()
    ref["source_material"]["summary"] = "private token=hidden"
    candidate = ed.build(parent)["items"][0]
    assert candidate["sources"][0]["summary"] == ""
    assert candidate["sources"][0]["material"] == "limited"
    ref["source_material"].update(title_original="A generic AI discussion", title="重大 AI 收購", summary="")
    ref["summary_zh"] = "兩家公司正在洽談"
    assert ed.build(parent)["items"] == []


def test_governance_failure_replaces_previous_queue(generation, monkeypatch):
    output, _ = generation
    assert news.main() == 0
    assert read(output, "editorial-candidates.json")["items"]

    def fail(*args, **kwargs):
        raise ValueError("private-test-text")

    monkeypatch.setattr(news, "build_brief_event_payloads", fail)
    assert news.main() == 0
    queue = read(output, "editorial-candidates.json")
    assert queue["status"] == "unavailable" and queue["items"] == []
    assert "private-test-text" not in json.dumps(queue)
