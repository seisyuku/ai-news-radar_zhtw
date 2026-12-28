"""Faults must preserve each previous file and defer resolver retention cleanup."""

import json
import os
import stat
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from scripts import news_summaries, update_news as u


NOW = datetime(2026, 9, 28, tzinfo=timezone.utc)
ACTIVE_ID = "a" * 40
EXPIRED_ID = "b" * 40


def record(item_id=ACTIVE_ID, last_seen="2026-09-28T00:00:00Z"):
    return {
        "id": item_id, "site_id": "official_ai", "site_name": "Official AI",
        "source": "Example", "title": "OpenAI releases an AI model",
        "url": "https://example.com/news", "published_at": last_seen,
        "first_seen_at": last_seen, "last_seen_at": last_seen,
    }


def inject_partial_write(monkeypatch):
    """Simulate disk failure after bytes reached either old or new writer."""
    original_write_text = Path.write_text
    original_fdopen = os.fdopen

    def partial_text(path, text, *args, **kwargs):
        original_write_text(path, text[:8], *args, **kwargs)
        raise OSError("injected partial write")

    class PartialStream:
        def __init__(self, stream):
            self.stream = stream

        def __enter__(self):
            self.stream.__enter__()
            return self

        def __exit__(self, *args):
            return self.stream.__exit__(*args)

        def __getattr__(self, name):
            return getattr(self.stream, name)

        def write(self, text):
            self.stream.write(text[:8])
            self.stream.flush()
            raise OSError("injected partial write")

    monkeypatch.setattr(Path, "write_text", partial_text)
    monkeypatch.setattr(os, "fdopen", lambda *a, **k: PartialStream(original_fdopen(*a, **k)))


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("failure", ["write", "replace"])
def test_atomic_failure_preserves_target_and_cleans_only_own_temp(tmp_path, monkeypatch, existing, failure):
    target = tmp_path / "snapshot.json"
    if existing:
        target.write_text("previous complete snapshot")
    unrelated = tmp_path / ".snapshot.json.unrelated.tmp"
    unrelated.write_text("another invocation's temporary file")

    if failure == "write":
        inject_partial_write(monkeypatch)
    else:
        def fail_replace(source, destination):
            source = Path(source)
            assert source.parent == target.parent
            assert source.name.startswith(".snapshot.json.") and source.suffix == ".tmp"
            assert source.read_text() == "新的完整快照\n"
            assert Path(destination) == target
            raise OSError("injected replace failure")
        monkeypatch.setattr(os, "replace", fail_replace)

    with pytest.raises(OSError, match="injected"):
        u.atomic_write_text(target, "新的完整快照\n")

    if existing:
        assert target.read_text() == "previous complete snapshot"
    else:
        assert not target.exists()
    assert unrelated.read_text() == "another invocation's temporary file"
    assert set(tmp_path.iterdir()) == ({target, unrelated} if existing else {unrelated})


@pytest.mark.parametrize("mode", [None, 0o644, 0o600])
def test_atomic_success_preserves_text_and_permissions(tmp_path, mode):
    target = tmp_path / "snapshot.json"
    if mode is not None:
        target.write_text("old")
        target.chmod(mode)

    u.atomic_write_text(target, '{"title":"台灣 AI"}\n')

    assert target.read_bytes() == '{"title":"台灣 AI"}\n'.encode("utf-8")
    assert stat.S_IMODE(target.stat().st_mode) == (0o644 if mode is None else mode)
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize("writer,relative", [
    (u.write_item_resolvers, f"data/items/{ACTIVE_ID}.json"),
    (u.write_item_html_adapters, f"item/{ACTIVE_ID}/index.html"),
])
def test_resolver_partial_write_keeps_old_file_and_expired_link(tmp_path, monkeypatch, writer, relative):
    output_dir = tmp_path / "data"
    archive = {ACTIVE_ID: record(), EXPIRED_ID: record(EXPIRED_ID)}
    writer(output_dir, archive)
    old_files = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    inject_partial_write(monkeypatch)

    with pytest.raises(OSError, match="injected partial write"):
        writer(output_dir, {ACTIVE_ID: record()})

    assert (tmp_path / relative).read_bytes() == old_files[tmp_path / relative]
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == old_files


@pytest.fixture
def offline_generation(tmp_path, monkeypatch):
    output_dir = tmp_path / "data"
    output_dir.mkdir()
    archive = {ACTIVE_ID: record(), EXPIRED_ID: record(EXPIRED_ID, "2026-08-01T00:00:00Z")}
    (output_dir / "archive.json").write_text(json.dumps({"items": list(archive.values())}))
    # Existing optional caches ensure their writes are exercised without API keys.
    for name in (
        "latest-24h.json", "latest-24h-all.json", "daily-brief.json", "stories-merged.json",
        "source-status.json", "llm-radar.json",
        "title-zh-cache.json", "reader-excerpt-cache.json", "translation-state.json", "ai-summary-cache.json",
    ):
        (output_dir / name).write_text("{}")
    u.write_item_resolvers(output_dir, archive)
    u.write_item_html_adapters(output_dir, archive)
    monkeypatch.setattr(u, "utc_now", lambda: NOW)
    monkeypatch.setattr(u, "create_session", lambda: object())
    monkeypatch.setattr(u, "collect_all", lambda *_: ([], []))
    for name in ("X_BEARER_TOKEN", "SOCIALDATA_API_KEY", "TIKHUB_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "GOOGLE_TRANSLATE_API_KEY"):
        monkeypatch.delenv(name, raising=False)

    def no_network(*args, **kwargs):
        raise AssertionError("unexpected external network access")

    monkeypatch.setattr("requests.sessions.Session.request", no_network)
    monkeypatch.setattr(sys, "argv", ["update_news.py", "--output-dir", str(output_dir), "--translate-max-new", "0"])
    return output_dir


def test_main_uses_same_archive_read_for_event_recovery(offline_generation, monkeypatch):
    archive = offline_generation / "archive.json"
    saved = json.loads(archive.read_text())
    saved["generated_at"] = u.iso(NOW)
    archive.write_text(json.dumps(saved))
    read = Path.read_text
    reads = []

    def read_once(path, *args, **kwargs):
        if path == archive:
            reads.append(path)
            assert len(reads) == 1
        return read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_once)
    assert u.main() == 0
    status = json.loads((offline_generation / "source-status.json").read_text())
    assert status["brief_events"]["recovery_mode"] == "archive"
    assert reads == [archive]


def test_empty_archive_cannot_supply_history_for_newly_fetched_items(offline_generation, monkeypatch):
    archive = offline_generation / "archive.json"
    archive.write_text(json.dumps({"generated_at": u.iso(NOW), "items": []}))
    raw = u.RawItem(site_id="test", site_name="test", source="test", title="AI launch",
                    url="https://example.com/new", published_at=NOW, meta={})
    monkeypatch.setattr(u, "collect_all", lambda *_: ([raw], []))
    assert u.main() == 0
    assert json.loads(archive.read_text())["total_items"] == 1
    status = json.loads((offline_generation / "source-status.json").read_text())
    assert status["brief_events"]["errors"] == ["insufficient_history"]


@pytest.mark.parametrize("filename,bad_state", [
    ("translation-state.json", {"version": "bad", "rejections": {}}),
    ("ai-summary-cache.json", {"version": "bad", "entries": {}}),
    ("source-status.json", {"sites": [
        {"site_id": "broken", "ok": False, "consecutive_failures": "bad"},
        {"site_id": "peer", "ok": False, "consecutive_failures": "2"},
    ]}),
    ("source-status.json", {"sites": None}),
])
def test_main_isolates_bad_optional_state(offline_generation, monkeypatch, filename, bad_state):
    (offline_generation / filename).write_text(json.dumps(bad_state))
    monkeypatch.setattr(u, "collect_all", lambda *_: ([], [
        {"site_id": "broken", "ok": True, "item_count": 0},
        {"site_id": "peer", "ok": False, "item_count": 0, "error": "fixture"},
    ]))

    assert u.main() == 0
    assert json.loads((offline_generation / "latest-24h.json").read_text())["items_ai"]
    result = json.loads((offline_generation / filename).read_text())
    if filename == "source-status.json":
        sites = {row["site_id"]: row for row in result["sites"]}
        assert sites["broken"]["consecutive_failures"] == 0
        assert sites["peer"]["consecutive_failures"] == (3 if bad_state["sites"] else 1)
    else:
        version = (u.TRANSLATION_STATE_VERSION if filename == "translation-state.json"
                   else news_summaries.SUMMARY_CACHE_VERSION)
        assert result["version"] == version
        assert result["rejections"] == {}


def test_main_isolates_bad_child_history_on_skipped_group(offline_generation, monkeypatch):
    output = offline_generation / "source-status.json"
    output.write_text(json.dumps({"sites": [
        {"site_id": "group", "subsources": [
            None,
            {"source_id": "broken", "ok": False, "consecutive_failures": {"bad": True}},
            {"source_id": "shared", "ok": False, "consecutive_failures": 2},
        ]},
        {"site_id": "other", "subsources": [
            {"source_id": "shared", "ok": False, "consecutive_failures": 1},
        ]},
    ]}))
    monkeypatch.setattr(u, "collect_all", lambda *_: ([], [
        {"site_id": name, "ok": None, "skipped": True, "subsources": []}
        for name in ("group", "other")
    ]))

    assert u.main() == 0
    result = json.loads(output.read_text())
    streaks = {(site["site_id"], row["source_id"]): row["consecutive_failures"]
               for site in result["sites"] for row in site["subsources"]}
    assert streaks == {("group", "broken"): 1, ("group", "shared"): 2, ("other", "shared"): 1}
    assert result["persistent_failures"] == []


def test_main_retains_valid_rows_in_partly_corrupt_caches(offline_generation):
    rejected = {"reason": "invalid_translation", "created_at": u.iso(NOW)}
    groq_rejected = {**rejected, "reason": "insufficient_context"}
    summary = {"summary": "有效摘要"}
    caches = {
        "title-zh-cache.json": {"valid": "有效翻譯", "broken": {"value": "無效"}},
        "translation-state.json": {
            "version": str(u.TRANSLATION_STATE_VERSION),
            "rejections": {"valid": rejected, "broken": {**rejected, "title_retry_attempted": []}},
        },
        "ai-summary-cache.json": {
            "version": str(news_summaries.SUMMARY_CACHE_VERSION),
            "entries": {"valid": summary, "broken": {"summary": ["無效"]}},
            "rejections": {"valid": groq_rejected, "broken": {"reason": "insufficient_context"}},
        },
    }
    for name, payload in caches.items():
        (offline_generation / name).write_text(json.dumps(payload))

    assert u.main() == 0

    def read(name):
        return json.loads((offline_generation / name).read_text())

    assert read("title-zh-cache.json") == {"valid": "有效翻譯"}
    assert read("translation-state.json")["rejections"] == {"valid": rejected}
    result = read("ai-summary-cache.json")
    assert result["entries"] == {"valid": summary}
    assert result["rejections"] == {"valid": groq_rejected}


@pytest.mark.parametrize("payload", [b"\xff", b'{"version": []}', b'{"version": true}'])
def test_unreadable_or_invalid_cache_version_is_discarded(tmp_path, payload):
    path = tmp_path / "cache.json"
    path.write_bytes(payload)
    assert u.load_translation_state(path) == u.empty_translation_state()
    assert news_summaries.load_summary_cache(path) == news_summaries.empty_summary_cache()


def test_main_stops_before_replacing_outputs_when_archive_is_bad(offline_generation):
    (offline_generation / "archive.json").write_text('{"items": null}')
    paths = [path for path in offline_generation.parent.rglob("*") if path.is_file()]
    before = {path: path.read_bytes() for path in paths}

    with pytest.raises(ValueError, match="Invalid archive"):
        u.main()

    assert {path: path.read_bytes() for path in paths} == before


@pytest.mark.parametrize("relative", [
    "data/latest-24h.json", "data/latest-24h-all.json", "data/daily-brief.json",
    "data/stories-merged.json", "data/archive.json", f"data/items/{ACTIVE_ID}.json",
    f"item/{ACTIVE_ID}/index.html", "data/source-status.json",
    "data/llm-radar.json",
    "data/title-zh-cache.json", "data/reader-excerpt-cache.json", "data/translation-state.json", "data/ai-summary-cache.json",
])
def test_main_replace_failure_preserves_failed_target_and_both_expired_links(offline_generation, monkeypatch, relative):
    root = offline_generation.parent
    target = root / relative
    old_text = target.read_bytes()
    expired_json = offline_generation / "items" / f"{EXPIRED_ID}.json"
    expired_html = root / "item" / EXPIRED_ID / "index.html"
    old_json, old_html = expired_json.read_bytes(), expired_html.read_bytes()
    original_replace = os.replace

    def fail_selected_replace(source, destination):
        if Path(destination) == target:
            raise OSError("injected selected replace failure")
        return original_replace(source, destination)

    monkeypatch.setattr(os, "replace", fail_selected_replace)
    with pytest.raises(OSError, match="injected selected replace failure"):
        u.main()

    assert target.read_bytes() == old_text
    assert expired_json.read_bytes() == old_json
    assert expired_html.read_bytes() == old_html
    assert not list(root.rglob("*.tmp"))


def test_successful_main_prunes_both_expired_links_after_all_writes(offline_generation):
    assert u.main() == 0
    latest = json.loads((offline_generation / "latest-24h.json").read_text())
    assert latest["items_ai"]
    assert all("corroboration_key" in item for item in latest["items_ai"])
    historical = json.loads((offline_generation / "archive.json").read_text())
    assert all("corroboration_key" not in item for item in historical["items"])
    root = offline_generation.parent
    assert not (offline_generation / "items" / f"{EXPIRED_ID}.json").exists()
    assert not (root / "item" / EXPIRED_ID).exists()
    assert (offline_generation / "items" / f"{ACTIVE_ID}.json").exists()
    assert (root / "item" / ACTIVE_ID / "index.html").exists()
    assert not list(root.rglob("*.tmp"))
    assert json.loads((offline_generation / "archive.json").read_text())["total_items"] == 1
    brief = json.loads((offline_generation / "daily-brief.json").read_text())
    status = json.loads((offline_generation / "source-status.json").read_text())
    assert status["brief_selection"] == brief["selection_diagnostics"]
    assert brief["selection_diagnostics"]["selected_count"] == brief["total_items"]
    assert brief["selection_diagnostics"]["eligible_count"] >= brief["total_items"]


def test_brief_state_write_failure_defers_cleanup_until_next_success(offline_generation, monkeypatch):
    output = offline_generation
    archive_path = output / "archive.json"
    archive = json.loads(archive_path.read_text())
    archive["generated_at"] = u.iso(NOW)
    archive_path.write_text(json.dumps(archive))
    expired_json = output / "items" / f"{EXPIRED_ID}.json"
    expired_html = output.parent / "item" / EXPIRED_ID / "index.html"
    old_json, old_html = expired_json.read_bytes(), expired_html.read_bytes()
    replace = os.replace

    def fail_event_state(source, destination):
        if Path(destination) == output / "brief-event-state.json":
            raise OSError("injected event history failure")
        return replace(source, destination)

    with monkeypatch.context() as failure:
        failure.setattr(os, "replace", fail_event_state)
        assert u.main() == 0

    status = json.loads((output / "source-status.json").read_text())
    daily = json.loads((output / "daily-brief.json").read_text())
    def check_governance(expected):
        merged = json.loads((output / "stories-merged.json").read_text())
        meta = u.signal_selection.metadata(merged["publisher_governance"])
        assert meta["status"] == expected
        assert meta["brief_generation_id"] == merged["brief_events"]["generation_id"]
        for name in ("latest-24h", "latest-24h-all", "daily-brief", "llm-radar"):
            payload = json.loads((output / f"{name}.json").read_text())
            assert payload["publisher_governance_meta"] == meta, name
            assert payload["generated_at"] == meta["generated_at"]

    check_governance("unavailable")
    assert daily["items"] == []
    assert daily["selection_diagnostics"]["empty_reason"] == "governance_unavailable"
    assert status["brief_events"]["errors"] == ["state_write_failed"]
    assert expired_json.read_bytes() == old_json
    assert expired_html.read_bytes() == old_html
    assert status["brief_selection"] == daily["selection_diagnostics"]
    assert json.loads((output / "latest-24h.json").read_text())["items_ai"]

    assert u.main() == 0
    check_governance("ready")
    assert not expired_json.exists()
    assert not expired_html.exists()
    assert (output / "brief-event-state.json").is_file()


def test_main_redacts_persistent_non_group_failure_in_all_public_outputs(offline_generation, monkeypatch, capsys):
    summary = offline_generation.parent / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    first_failure = "2026-09-26T00:00:00Z"
    (offline_generation / "source-status.json").write_text(json.dumps({"sites": [
        {"site_id": "legacy", "ok": False, "consecutive_failures": 2,
         "first_failure_at": first_failure}]}))
    current = [{"site_id": "legacy", "ok": False, "item_count": 0,
                "error": "secret=synthetic-only-marker user@example.invalid"}]
    monkeypatch.setattr(u, "collect_all", lambda *_: ([], current))

    assert u.main() == 0

    public_json = (offline_generation / "source-status.json").read_text()
    warning, table = capsys.readouterr().out, summary.read_text()
    for output in (public_json, warning, table):
        assert "synthetic-only-marker" not in output and "user@example.invalid" not in output
        assert "[redacted-secret]" in output and "[redacted-email]" in output
    payload = json.loads(public_json)
    failure = next(row for row in payload["persistent_failures"] if row["site_id"] == "legacy")
    assert failure["consecutive_failures"] == 3
    assert failure["first_failure_at"] == first_failure
    assert current[0]["error"] == "secret=synthetic-only-marker user@example.invalid"


def test_generation_phase_records_elapsed_and_failure_without_exception_text(monkeypatch):
    clock = [10.0]
    monkeypatch.setattr(u.time, "perf_counter", lambda: clock[0])
    metrics = {}
    with u.record_generation_phase(metrics, "quiet"):
        clock[0] += 0.25
    assert metrics["quiet"] == {"state": "completed", "duration_ms": 250}
    with pytest.raises(ValueError):
        with u.record_generation_phase(metrics, "failed"):
            clock[0] += 0.5
            raise ValueError("secret=never-export")
    assert metrics["failed"] == {"state": "failed", "duration_ms": 500}
    assert "never-export" not in str(metrics)


@pytest.mark.parametrize("fails", [False, True])
def test_generator_subsource_duration_retains_safe_health_result(monkeypatch, fails):
    clock = [0.0]
    monkeypatch.setattr(u.time, "perf_counter", lambda: clock[0])
    def fetch():
        clock[0] += 0.375
        if fails:
            raise RuntimeError("secret=do-not-export")
        return [object()]
    items, status = u._group_subsource_status("stable_id", fetch)
    assert status["duration_ms"] == 375
    assert status["ok"] is not fails
    assert len(items) == (0 if fails else 1)
    assert "do-not-export" not in str(status)


def test_main_phase_metrics_separate_opml_wall_skips_and_output(offline_generation, monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(u.time, "perf_counter", lambda: clock[0])
    def collect(*args):
        clock[0] += 0.5
        return [], []
    monkeypatch.setattr(u, "collect_all", collect)
    opml = offline_generation.parent / "public.opml"
    opml.write_text("<opml/>")
    def rss(*args, **kwargs):
        clock[0] += 0.25
        return [], {"site_id": "opmlrss", "ok": True, "item_count": 0,
                    "duration_ms": 700}, []
    monkeypatch.setattr(u, "fetch_opml_rss", rss)
    monkeypatch.setattr(sys, "argv", ["update_news.py", "--output-dir", str(offline_generation),
                                    "--rss-opml", str(opml), "--translate-max-new", "0"])
    original_write = u.atomic_write_text
    def slow_write(*args, **kwargs):
        clock[0] += 0.005
        return original_write(*args, **kwargs)
    monkeypatch.setattr(u, "atomic_write_text", slow_write)
    assert u.main() == 0
    payload = json.loads((offline_generation / "source-status.json").read_text())
    phases = payload["metrics"]["phases"]
    assert phases["collect"]["duration_ms"] == 500
    assert phases["opml"]["duration_ms"] == 250
    assert next(s for s in payload["sites"] if s["site_id"] == "opmlrss")["duration_ms"] == 700
    assert not {"socialdata", "x_api", "tikhub"} & phases.keys()
    assert phases["translations"]["provider_request_count"] == 0
    assert phases["summaries"]["provider_enabled"] is False
    assert phases["output"]["duration_ms"] >= 50
    assert payload["metrics"]["output_excludes"] == ["source_status_publication", "resolver_cleanup"]


def test_main_disabled_opml_and_providers_are_explicit(offline_generation):
    assert u.main() == 0
    phases = json.loads((offline_generation / "source-status.json").read_text())["metrics"]["phases"]
    assert phases["opml"]["state"] == "skipped"
    assert phases["summaries"]["provider_enabled"] is False
    assert phases["translations"]["provider_request_count"] == 0


def test_skipped_child_duration_is_current_zero_without_resetting_failure():
    current = [{"site_id": "official_ai", "skipped": True, "ok": None, "subsources": []}]
    previous = {"sites": [{"site_id": "official_ai", "subsources": [
        {"source_id": "child", "ok": False, "duration_ms": 1234,
         "consecutive_failures": 2, "last_failure_at": "2026-09-27T00:00:00Z"}]}]}
    assert u.apply_source_health_history(current, previous, NOW) == []
    row = current[0]["subsources"][0]
    assert row["duration_ms"] == 0 and row["attempted"] is False
    assert row["consecutive_failures"] == 2


def test_public_translation_status_contains_only_safe_http_counts(offline_generation, monkeypatch, capsys):
    class OfflineSession:
        def post(self, *args, **kwargs):
            response = u.requests.Response()
            response.status_code = 503
            response.url = "https://example.invalid/private-url"
            response.reason = "private-reason"
            response.headers["X-Detail"] = "private-header"
            response._content = b"private-body"
            return response

    monkeypatch.setattr(u, "create_session", OfflineSession)
    monkeypatch.setenv("GEMINI_API_KEY", "private-placeholder")
    monkeypatch.setattr(sys, "argv", ["update_news.py", "--output-dir", str(offline_generation)])
    assert u.main() == 0
    data = json.loads((offline_generation / "source-status.json").read_text())
    status = data["translations"]
    assert status["http_errors"] == {"503": {"category": "service_unavailable", "count": 1}}
    assert status["request_count"] == status["failed_count"] == 1
    assert status["last_error_type"] == "http_error"
    assert data["metrics"]["phases"]["translations"]["provider_request_count"] == 1
    captured = capsys.readouterr()
    assert "private-" not in json.dumps(data) + captured.out + captured.err
    assert record()["title"] not in json.dumps(status)


def test_reader_time_state_failure_isolated_from_news(offline_generation, monkeypatch):
    output = offline_generation
    state = output / u.reader_time_health.STATE_FILE
    assert u.main() == 0
    saved = state.read_bytes()
    before = json.loads((output / "latest-24h-all.json").read_text())
    assert set(json.loads(saved)["active"]) == {x["id"] for x in before["items_all_raw"]}
    replace = os.replace

    def fail_state(source, target):
        if Path(target) == state:
            raise OSError("private diagnostic error")
        replace(source, target)

    monkeypatch.setattr(os, "replace", fail_state)
    monkeypatch.setattr(u, "utc_now", lambda: NOW + timedelta(minutes=30))
    assert u.main() == 0
    status = json.loads((output / "source-status.json").read_text())
    assert status["reader_time_health"] == {"partial": True, "reason": "io"}
    assert state.read_bytes() == saved
    assert not list(output.glob(".reader-time-state.json.*.tmp"))
    for name in ("latest-24h", "latest-24h-all", "stories-merged", "daily-brief", "editorial-candidates"):
        assert json.loads((output / f"{name}.json").read_text())["generated_at"] == status["generated_at"]

    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(u, "utc_now", lambda: NOW + timedelta(hours=1))
    assert u.main() == 0
    status = json.loads((output / "source-status.json").read_text())
    assert status["reader_time_health"] == {"partial": True, "reason": "invalid_state"}
    monkeypatch.setattr(u, "utc_now", lambda: NOW + timedelta(hours=1, minutes=30))
    assert u.main() == 0
    assert not json.loads((output / "source-status.json").read_text())["reader_time_health"]["partial"]
