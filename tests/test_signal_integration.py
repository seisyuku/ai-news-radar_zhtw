"""Exercise D+ through the real generator and output writes."""
import hashlib
import json
import sys
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest

from scripts import update_news as u, signal_selection as selection
from tests.js_bridge import run_js
from tests.test_publisher_governance import article, NOW
from tests.test_review_official_material import AWS_HTML


@pytest.fixture
def generation(tmp_path, monkeypatch):
    output = tmp_path / "data"
    output.mkdir()
    stamp = u.iso(NOW)
    rows = [article("core", title="OpenAI releases GPT-6.1 Sol model for developers", summary="The AI model adds tool calling and supports enterprise customers using longer context windows."), article("supplement",
        title="Cedar AI secures $150 million funding for inference infrastructure",
        summary="Cedar AI now operates 2,000 additional inference GPUs for enterprise customers.",
        site_id="curated_media", source="The Decoder AI News", url="https://the-decoder.com/synthetic-workspace")]
    for row in rows:
        row.update(id=hashlib.sha1(row["id"].encode()).hexdigest(), site_name="Synthetic integration",
                   last_seen_at=stamp)
    (output / "archive.json").write_text(json.dumps({"generated_at":stamp, "items":rows}))
    calls = []

    class Session:
        def get(self, url, **kwargs):
            calls.append(url)
            pytest.fail(f"unexpected network request: {url}")

    for key in ("X_BEARER_TOKEN", "SOCIALDATA_API_KEY", "TIKHUB_API_KEY", "GEMINI_API_KEY",
                "GROQ_API_KEY", "GOOGLE_TRANSLATE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("TIKHUB_ENABLED", "0")
    monkeypatch.setattr(u, "utc_now", lambda: NOW)
    monkeypatch.setattr(u, "create_session", Session)
    monkeypatch.setattr(u, "collect_all", lambda *_: ([], [
        {"site_id":"official_ai", "site_name":"Synthetic official", "ok":True, "item_count":1},
        {"site_id":"curated_media", "site_name":"Synthetic media", "ok":True, "item_count":1}]))
    monkeypatch.setattr(sys, "argv", ["update_news.py", "--output-dir", str(output), "--translate-max-new", "0"])
    def deny(*args, **kwargs):
        raise AssertionError("external network forbidden")
    monkeypatch.setattr("requests.sessions.Session.request", deny)
    return output, calls


def read(output, name):
    return json.loads((output / name).read_text())


def browser_result(output):
    names = ["stories-merged.json", "daily-brief.json", "latest-24h.json", "latest-24h-all.json", "llm-radar.json"]
    payloads = [read(output, name) for name in names]
    return run_js("const G=require('./assets/publisher-governance.js');"
        + "const [parent,daily,latest,all,radar]=" + json.dumps(payloads) + ";"
        + "const now=Date.parse(latest.generated_at);Date.now=()=>now;"
        + "const state={storiesMerged:parent,dailyBrief:daily,latestGovernanceMeta:latest.publisher_governance_meta,"
        + "allGovernanceMeta:all.publisher_governance_meta,llmRadarGovernanceMeta:radar.publisher_governance_meta};"
        + "const r=G.resolve(state,now);console.log(JSON.stringify({ready:!!r.projection,"
        + "count:r.projection?.events.length||0,radar:G.radarEvents(radar.events,radar.publisher_governance_meta,state,now).length}));")


@pytest.mark.parametrize("mode", ["off", "on", "failed"])
def test_official_material_is_opt_in_and_keeps_public_event_bundle_valid(generation, monkeypatch, mode):
    output, *_ = generation
    archive = read(output, "archive.json")
    archive["items"].append(article(
        "c" * 40, title="Amazon releases its open-weight AI model Ergo",
        summary="AI providers with more than $20 million in revenue need a separate agreement with Amazon.",
        url="https://the-decoder.com/amazon-ergo/", source="The Decoder", site_id="curated_media",
        site_name="The Decoder", last_seen_at=u.iso(NOW),
    ))
    (output / "archive.json").write_text(json.dumps(archive))
    assert u.main() == 0  # Seed the event history before testing a normal refresh.
    refresh_at = NOW + timedelta(minutes=1)
    monkeypatch.setattr(u, "utc_now", lambda: refresh_at)
    project = u.review_official_material.reader_projection
    monkeypatch.setattr(u.review_official_material, "reader_projection",
                        lambda *args, **kwargs: project(*args, **kwargs, now=refresh_at))
    requests = []

    def load(_session, key, _deadline):
        requests.append(key)
        if mode == "failed":
            raise TimeoutError()
        return AWS_HTML.encode()

    monkeypatch.setattr(u.review_official_material, "fetch_page", load)
    if mode != "off":
        monkeypatch.setattr(sys, "argv", sys.argv + ["--official-material-reports"])

    assert u.main() == 0
    merged = read(output, "stories-merged.json")
    assert browser_result(output)["ready"]
    assert requests == ([] if mode == "off" else ["aws_license"])
    if mode == "on":
        entry, = merged["official_material"]["items"]
        assert entry["article_id"] == "c" * 40
        assert "20,000,000" in entry["detail"]
        assert "quote" not in entry
        assert merged["official_material"]["publisher_generation_id"] == merged["publisher_governance"]["generation_id"]
        checks = run_js("const G=require('./assets/publisher-governance.js');"
            + "const parent=" + json.dumps(merged) + ";"
            + "const now=Date.parse(parent.generated_at), g=parent.publisher_governance;"
            + "const state={storiesMerged:parent,generatedAt:g.generated_at,latestGovernanceMeta:g};"
            + "G.update(state,now);"
            + """const baseline = parent.official_material;
const entry = baseline.items[0];
const counts = {};
for (const [key,payload] of Object.entries({
  same: baseline,
  missing: undefined,
  wrong_generation: {...baseline, publisher_generation_id: "old"},
  wrong_state: {...baseline, brief_state_revision: "old"},
  wrong_registry: {...baseline, registry_revision: "old"},
  wrong_phase: {...baseline, items: [{...entry, phase_id: "old"}]},
  wrong_article: {...baseline, items: [{...entry, article_id: "9".repeat(40)}]},
  malicious_url: {...baseline, items: [{...entry, url: "javascript:alert(1)"}]},
  wrong_path: {...baseline, items: [{...entry, url: entry.url + "?next=elsewhere"}]},
  future_check: {...baseline, checked_at: new Date(now + 1000).toISOString()},
})) {
  parent.official_material = payload;
  counts[key] = G.readOfficialMaterial(state, now).size;
}
parent.official_material = baseline;
counts.expired = G.readOfficialMaterial(state, Date.parse(entry.expires_at)).size;
state.storiesMerged = null;
G.update(state, now);
counts.cached = G.readOfficialMaterial(state, now).size;
console.log(JSON.stringify(counts));""")
        assert checks == {"same": 1, "missing": 0, "wrong_generation": 0, "wrong_state": 0, "wrong_registry": 0,
                          "wrong_phase": 0, "wrong_article": 0, "malicious_url": 0, "wrong_path": 0, "future_check": 0,
                          "expired": 0, "cached": 0}
    else:
        assert "official_material" not in merged


@pytest.mark.parametrize("case", ["healthy", "degraded", "mixed-all"])
def test_app_governance_is_independent_of_auxiliary_arrival_order(generation, monkeypatch, case):
    output, *_ = generation
    if case == "degraded":
        write = u.atomic_write_text

        def fail_history(path, text):
            if path.name == "brief-event-state.json":
                raise OSError("event history unavailable")
            return write(path, text)

        monkeypatch.setattr(u, "atomic_write_text", fail_history)
    assert u.main() == 0
    subprocess.run(["node", str(Path(__file__).with_name("frontend_loader_scenarios.cjs")),
                    "governance-arrivals", str(output), "2" if case == "healthy" else "-1",
                    "1" if case == "healthy" else "0", case], check=True, timeout=30)


def test_main_writes_one_v2_bundle_without_market_sensors(generation):
    output, calls = generation
    assert u.main() == 0
    parent, daily = read(output,"stories-merged.json"), read(output,"daily-brief.json")
    g = parent["publisher_governance"]
    assert g["status"] == "ready" and g["schema_version"] == 2
    assert selection.validate(g, parent["brief_events"])
    for name in ("latest-24h.json", "latest-24h-all.json", "llm-radar.json"):
        assert read(output, name)["publisher_governance_meta"] == daily["publisher_governance_meta"]
    assert {x["selection_class"] for x in daily["items"]} == {"core","supplement"}
    assert browser_result(output) == {"ready":True,"count":2,"radar":1}
    assert calls == []
    for name in ("market-signals.json", "market-sensor-state.json", "openrouter-model-lifecycle.json"):
        assert not (output / name).exists()
    status = read(output,"source-status.json")
    assert status["brief_selection"] == daily["selection_diagnostics"]
    assert status["failed_sites"] == [] and status["successful_sites"] == 2
    assert status["translations"].get("request_count",0) == 0
    assert status["ai_summaries"]["enabled"] is False
    assert status['news_quality']['counts']['selected_events'] == len(daily['items'])
    assert len(list((output/"items").glob("*.json"))) == 2


@pytest.mark.parametrize("failure", ["build", "state_write"])
def test_main_event_failure_keeps_general_news_but_disables_governed_views(generation, monkeypatch, failure):
    output, _ = generation
    if failure == "build":
        def fail_build(*args, **kwargs):
            raise RuntimeError("synthetic event failure")
        monkeypatch.setattr(u,"build_brief_event_payloads",fail_build)
    else:
        write = u.atomic_write_text
        def fail_state(path, text):
            if path.name == "brief-event-state.json":
                raise OSError("synthetic state write failure")
            return write(path,text)
        monkeypatch.setattr(u,"atomic_write_text",fail_state)
    assert u.main() == 0
    assert read(output,"stories-merged.json")["publisher_governance"]["status"] == "unavailable"
    assert read(output,"daily-brief.json")["items"] == []
    quality = read(output,'source-status.json')['news_quality']
    assert quality['counts']['selected_events'] == 0
    assert quality['event_generation_status'] == 'unavailable'
    assert all('event_projection_unavailable' in r['reason_codes'] for r in quality['articles'])
    assert read(output,"latest-24h.json")["items_ai"]
    assert browser_result(output) == {"ready":False,"count":0,"radar":0}


@pytest.mark.parametrize("name", ["stories-merged.json", "daily-brief.json"])
def test_partial_write_cannot_serve_new_generation_with_old_qualified_views(generation, monkeypatch, name):
    output, _ = generation
    assert u.main() == 0
    before = read(output,name)
    # Give the second write a new generation, while retaining all item clocks.
    monkeypatch.setattr(u,"utc_now",lambda: NOW+timedelta(minutes=1))
    write = u.atomic_write_text
    def fail(path,text):
        if path.name == name:
            raise OSError("synthetic partial write")
        return write(path,text)
    monkeypatch.setattr(u,"atomic_write_text",fail)
    with pytest.raises(OSError):
        u.main()
    assert read(output,name) == before
    assert read(output,"latest-24h.json")["items_ai"]
    assert browser_result(output) == {"ready":False,"count":0,"radar":0}


def test_history_write_failure_hides_governed_views(generation, monkeypatch):
    output, *_ = generation
    write = u.atomic_write_text

    def fail_state(path, text):
        if path.name == "brief-event-state.json":
            raise OSError("synthetic event history failure")
        return write(path, text)

    with monkeypatch.context() as fault:
        fault.setattr(u, "atomic_write_text", fail_state)
        assert u.main() == 0
    assert browser_result(output) == {"ready": False, "count": 0, "radar": 0}
    assert read(output, "latest-24h.json")["items_ai"]
    assert u.main() == 0
    assert browser_result(output) == {"ready": True, "count": 2, "radar": 1}


def test_replay_drops_retired_files_and_health_from_historical_input(generation, tmp_path, monkeypatch):
    from scripts.replay_news_quality import replay

    baseline, calls = generation
    assert u.main() == 0
    retired = ("market-signals.json", "market-sensor-state.json", "openrouter-model-lifecycle.json")
    for name in retired:
        (baseline / name).write_text("{}")
    status = read(baseline, "source-status.json")
    status["sites"].extend({"site_id": key, "ok": False} for key in
                           ("market_price", "market_free_tier", "openrouter_models"))
    (baseline / "source-status.json").write_text(json.dumps(status))
    target = tmp_path / "replayed" / "data"
    monkeypatch.setattr(u, "claude_retry_at", lambda previous, now: now + timedelta(minutes=1))
    replay(baseline, target)
    assert not calls
    assert not any((target / name).exists() for name in retired)
    result = read(target, "source-status.json")
    assert {row["site_id"] for row in result["sites"]} == {"official_ai", "curated_media"}
    assert not result["failed_sites"]
    assert "sensors" not in result["metrics"]["phases"]
    assert browser_result(target) == {"ready": True, "count": 2, "radar": 1}
