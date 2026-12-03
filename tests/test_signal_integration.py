"""Exercise D+ through the real generator, sensor parsers and output writes."""
import hashlib
import json
import shutil
import sys
import subprocess
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

import pytest

from scripts import update_news as u, market_sensors as sensors, signal_selection as selection
from tests.js_bridge import run_js
from tests.test_market_sensors import price_payload
from tests.test_openrouter_models import Session as OpenRouterSession, catalog as model_catalog, model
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
    previous = {"schema_version":1, "price":sensors.build_price_snapshot(price_payload()),
        "canary":{"usage4claude":["old"]},
        "free_tier":{"retired_baseline":"preserve"}}
    (output / "market-sensor-state.json").write_text(json.dumps(previous))
    calls = []
    failures = set()

    class Response:
        def __init__(self, url):
            self.url = url
        def raise_for_status(self):
            if self.url in failures:
                raise RuntimeError("synthetic_source_failure")
        def json(self):
            assert self.url == sensors.PRICE_URL
            return price_payload(input_per_1m_usd=1.0)

    class Session:
        def get(self, url, **kwargs):
            calls.append(url)
            return Response(url)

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
    return output, calls, failures, previous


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


def test_main_writes_one_v2_bundle_and_preserves_price_sensor(generation):
    output, calls, _, previous = generation
    assert u.main() == 0
    parent, daily = read(output,"stories-merged.json"), read(output,"daily-brief.json")
    g = parent["publisher_governance"]
    assert g["status"] == "ready" and g["schema_version"] == 2
    assert selection.validate(g, parent["brief_events"])
    for name in ("latest-24h.json", "latest-24h-all.json", "llm-radar.json"):
        assert read(output, name)["publisher_governance_meta"] == daily["publisher_governance_meta"]
    assert {x["selection_class"] for x in daily["items"]} == {"core","supplement"}
    assert browser_result(output) == {"ready":True,"count":2,"radar":1}
    signals = read(output,"market-signals.json")["signals"]
    assert [x["event_type"] for x in signals].count("API_PRICE_CHANGE") == 1
    assert all(x["category"] == "price" for x in signals)
    assert all(x["verification_status"] != "official" for x in signals)
    assert read(output,"market-sensor-state.json")["free_tier"] == previous["free_tier"]
    assert "canary" not in read(output,"market-sensor-state.json")
    assert calls == [sensors.PRICE_URL]
    status = read(output,"source-status.json")
    assert status["brief_selection"] == daily["selection_diagnostics"]
    assert status["failed_sites"] == [] and status["successful_sites"] == 3
    assert status["translations"].get("request_count",0) == 0
    assert status["ai_summaries"]["enabled"] is False
    assert status['news_quality']['counts']['selected_events'] == len(daily['items'])
    assert len(list((output/"items").glob("*.json"))) == 2


def test_openrouter_experiment_is_opt_in_and_isolated_from_public_lanes(generation, monkeypatch):
    output, *_ = generation
    candidate = output.parent / "candidate" / "data"
    failed = output.parent / "failed" / "data"
    shutil.copytree(output, candidate)
    shutil.copytree(output, failed)
    original = u.create_session
    first_model = model("one", expiration_date=None)
    catalog = OpenRouterSession(model_catalog(first_model, model("two", expiration_date=None)), NOW)

    class Session(original):
        def get(self, url, **kwargs):
            if url in (u.openrouter_models.MODELS_URL, u.openrouter_models.COUNT_URL):
                return catalog.get(url, **kwargs)
            return super().get(url, **kwargs)

    monkeypatch.setattr(u, "create_session", Session)
    assert u.main() == 0
    state_path = output / u.openrouter_models.STATE_FILE
    assert catalog.calls == [] and not state_path.exists()
    files = ("market-sensor-state.json", "latest-24h.json", "daily-brief.json", "llm-radar.json")
    baseline = {name: (output / name).read_bytes() for name in files}
    price_baseline = read(output, "market-signals.json")
    assert "model_lifecycle_signals" not in price_baseline

    def run_openrouter(target):
        monkeypatch.setattr(sys, "argv", ["update_news.py", "--output-dir", str(target),
                                         "--translate-max-new", "0", "--openrouter-model-lifecycle"])
        assert u.main() == 0

    state_path = candidate / u.openrouter_models.STATE_FILE
    earlier = NOW - timedelta(minutes=30)
    seed = OpenRouterSession(model_catalog(first_model), earlier)
    assert u.openrouter_models.refresh(seed, earlier, state_path)["ok"]
    run_openrouter(candidate)
    health = read(candidate, "source-status.json")
    assert next(s for s in health["sites"] if s["site_id"] == u.openrouter_models.SOURCE_ID)["ok"]
    market = read(candidate, "market-signals.json")
    lifecycle = market.pop("model_lifecycle_signals")
    assert [(row["event_type"], row["model_id"]) for row in lifecycle] == [("MODEL_ADDED", "example/two")]
    assert market == price_baseline
    previous = state_path.read_bytes()
    assert catalog.calls == [u.openrouter_models.MODELS_URL]
    assert {name: (candidate / name).read_bytes() for name in files} == baseline

    catalog.code = 429
    shutil.copy2(state_path, failed / state_path.name)
    run_openrouter(failed)
    assert (failed / state_path.name).read_bytes() == previous
    assert u.openrouter_models.SOURCE_ID in read(failed, "source-status.json")["failed_sites"]
    assert read(failed, "market-signals.json") == {**price_baseline, "model_lifecycle_signals": lifecycle}
    assert {name: (failed / name).read_bytes() for name in files} == baseline


@pytest.mark.parametrize("observation", ["fresh", "duplicate", "fetch_failure"])
def test_openrouter_publication_survives_another_writer_after_unlock(generation, monkeypatch, observation):
    output, *_ = generation
    sensor = u.openrouter_models
    path = output / sensor.STATE_FILE
    a, b, c = model("a"), model("b"), model("c")
    seed_at = NOW - timedelta(minutes=1)
    assert sensor.refresh(OpenRouterSession(model_catalog(a), seed_at), seed_at, path)["ok"]
    current = OpenRouterSession(model_catalog(a, b), NOW)
    if observation != "fresh":
        previous_at = NOW - timedelta(seconds=15)
        assert sensor.refresh(OpenRouterSession(model_catalog(a, b), previous_at), previous_at, path)["ok"]
        if observation == "duplicate":
            current.response_at = previous_at
        else:
            current.code = 429

    original_session = u.create_session

    class Session(original_session):
        def get(self, url, **kwargs):
            if url in (sensor.MODELS_URL, sensor.COUNT_URL):
                return current.get(url, **kwargs)
            return super().get(url, **kwargs)

    original_lock = sensor.state_lock

    @contextmanager
    def interleave(target):
        try:
            with original_lock(target):
                yield
        finally:
            # A second refresh commits after the first unlocks, before main publishes.
            monkeypatch.setattr(sensor, "state_lock", original_lock)
            later = NOW + timedelta(seconds=1)
            second = sensor.refresh(OpenRouterSession(model_catalog(a, b, c), later), later, target)
            assert second["signal_count"] == 1

    monkeypatch.setattr(sensor, "state_lock", interleave)
    monkeypatch.setattr(u, "create_session", Session)
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--openrouter-model-lifecycle"])
    assert u.main() == 0
    assert [s["model_id"] for s in sensor.load_state(path)["signals"]] == [b["id"], c["id"]]
    status = next(s for s in read(output, "source-status.json")["sites"] if s["site_id"] == sensor.SOURCE_ID)
    assert status["ok"] == (observation != "fetch_failure")
    assert status["signal_count"] == int(observation == "fresh")
    signals = read(output, "market-signals.json")["model_lifecycle_signals"]
    assert [s["model_id"] for s in signals] == [b["id"]]


@pytest.mark.parametrize("failure", ["build", "state_write"])
def test_main_event_failure_keeps_general_price_but_disables_governed_views(generation, monkeypatch, failure):
    output, _, _, _ = generation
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
    assert len(read(output,"market-signals.json")["signals"]) == 1
    assert browser_result(output) == {"ready":False,"count":0,"radar":0}


@pytest.mark.parametrize("name", ["stories-merged.json", "daily-brief.json"])
def test_partial_write_cannot_serve_new_generation_with_old_qualified_views(generation, monkeypatch, name):
    output, _, _, _ = generation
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


def test_history_write_failure_hides_governed_views_and_keeps_price_signal(generation, monkeypatch):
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
    assert read(output, "market-signals.json")["signals"]
    assert read(output, "latest-24h.json")["items_ai"]
    assert u.main() == 0
    assert browser_result(output) == {"ready": True, "count": 2, "radar": 1}


def test_price_sensor_failure_isolated_from_dplus(generation):
    output, _, failures, _ = generation
    baseline = (output / "market-sensor-state.json").read_bytes()
    failures.add(sensors.PRICE_URL)
    assert u.main() == 0
    assert browser_result(output) == {"ready":True,"count":2,"radar":1}
    status = read(output,"source-status.json")
    assert len(status["failed_sites"]) == 1
    types = [x["event_type"] for x in read(output,"market-signals.json")["signals"]]
    assert types == []
    assert (output / "market-sensor-state.json").read_bytes() == baseline


@pytest.mark.parametrize("broken", [b"{", b"\xff", b'{"price":{"models":[]}}', b'{"schema_version":2}', None],
                         ids=["json", "encoding", "shape", "version", "read-error"])
def test_main_protects_unreadable_price_baseline_and_resumes_from_verified_copy(
    generation, monkeypatch, broken,
):
    output, calls, _, _ = generation
    state_path = output / "market-sensor-state.json"
    saved = state_path.read_bytes()
    if broken is not None:
        state_path.write_bytes(broken)
    before = state_path.read_bytes()
    (output / "market-signals.json").write_text(json.dumps({"signals": [
        {"id": "recent", "category": "price", "detected_at": u.iso(NOW - timedelta(hours=1))},
        {"id": "boundary", "category": "price", "detected_at": u.iso(NOW - timedelta(hours=24))},
        {"id": "expired", "category": "price", "detected_at": u.iso(NOW - timedelta(hours=24, seconds=1))},
    ]}))
    original_read = Path.read_text

    def fail_baseline_read(path, *args, **kwargs):
        if path == state_path:
            raise PermissionError("simulated read failure")
        return original_read(path, *args, **kwargs)

    with monkeypatch.context() as failed:
        if broken is None:
            failed.setattr(Path, "read_text", fail_baseline_read)
        assert u.main() == 0

    assert state_path.read_bytes() == before
    assert calls == []
    status = read(output, "source-status.json")
    assert status["failed_sites"] == ["market_price"]
    assert status["degraded_sites"] == ["market_price"]
    price = next(row for row in status["sites"] if row["site_id"] == "market_price")
    assert price["error"] == "price_baseline_unavailable"
    assert read(output, "latest-24h.json")["items_ai"]
    assert {row["id"] for row in read(output, "market-signals.json")["signals"]} == {"recent", "boundary"}

    if broken is not None:
        state_path.write_bytes(saved)
    monkeypatch.setattr(u, "utc_now", lambda: NOW + timedelta(minutes=1))
    assert u.main() == 0
    assert calls == [sensors.PRICE_URL]
    recovered = read(output, "market-signals.json")["signals"]
    assert len(recovered) == 2
    assert any(row["id"] == "recent" for row in recovered)
    assert not any(row["id"] == "boundary" for row in recovered)
    change = next(row for row in recovered if row.get("event_type") == "API_PRICE_CHANGE")
    assert (change["old_value"], change["new_value"]) == (1.5, 1.0)
    status = read(output, "source-status.json")
    price = next(row for row in status["sites"] if row["site_id"] == "market_price")
    assert price["ok"] and price["consecutive_failures"] == 0
    assert status["degraded_sites"] == []


def test_main_establishes_missing_price_baseline_only_after_success(generation, monkeypatch):
    output, _, _, _ = generation
    state_path = output / "market-sensor-state.json"
    state_path.unlink()
    with monkeypatch.context() as failed:
        failed.setattr(sensors, "_fetch_json", lambda *_: {"models": []})
        assert u.main() == 0
    assert not state_path.exists()
    assert read(output, "market-signals.json")["signals"] == []
    assert read(output, "latest-24h.json")["items_ai"]

    assert u.main() == 0
    state = read(output, state_path.name)
    assert state["price"] == sensors.build_price_snapshot(price_payload(input_per_1m_usd=1.0))
    assert read(output, "market-signals.json")["signals"] == []


def test_main_keeps_price_baseline_when_catalog_shrinks(generation, monkeypatch):
    output, _, _, previous = generation
    state_path = output / "market-sensor-state.json"
    catalog = price_payload()
    first = catalog["models"][0]
    catalog["models"].extend({**first, "model_id": f"example-{n}"} for n in range(2, 6))
    state_path.write_text(json.dumps({**previous, "price": sensors.build_price_snapshot(catalog)}))
    baseline = state_path.read_bytes()

    smaller = {**catalog, "models": catalog["models"][:3]}
    with monkeypatch.context() as failed:
        failed.setattr(sensors, "_fetch_json", lambda *_: smaller)
        assert u.main() == 0
    assert state_path.read_bytes() == baseline
    assert read(output, "market-signals.json")["signals"] == []
    assert read(output, "source-status.json")["failed_sites"] == ["market_price"]
    assert read(output, "latest-24h.json")["items_ai"]

    valid = {**catalog, "models": [{**first, "input_per_1m_usd": 1.0}, *catalog["models"][1:4]]}
    monkeypatch.setattr(sensors, "_fetch_json", lambda *_: valid)
    assert u.main() == 0
    signals = read(output, "market-signals.json")["signals"]
    assert {row["event_type"] for row in signals} == {"API_PRICE_CHANGE", "MODEL_PRICE_REMOVED"}
    change = next(row for row in signals if row["event_type"] == "API_PRICE_CHANGE")
    assert (change["old_value"], change["new_value"]) == (1.5, 1.0)
    assert read(output, state_path.name)["price"] == sensors.build_price_snapshot(valid)
