"""Time diagnostics read the unmerged archive and never change reader admission."""
from datetime import datetime, timedelta, timezone
import json

import pytest

from scripts import reader_time_health as health

NOW = datetime(2026, 12, 24, tzinfo=timezone.utc)
ID = "a" * 40


def stamp(hours):
    return (NOW + timedelta(hours=hours)).isoformat()


def article(hour=0, **changes):
    return {"id": ID, "title": "Atlas AI release", "summary": "Atlas AI release.",
            "published_at": stamp(hour), "first_seen_at": stamp(-25),
            "url": "https://example.org/story", "site_id": "test", **changes}


def step(path, hour, rows, previous=None, prior=None, window=24):
    return health.refresh(path, rows, health.capture({ID: prior} if prior else {}),
                          stamp(previous) if previous is not None else None, stamp(hour), window)


@pytest.fixture
def state(tmp_path):
    return tmp_path / health.STATE_FILE


@pytest.mark.parametrize("old,current,prior,reason", [
    (-24, {}, {}, "elapsed"),
    (-22, {}, {}, "restored"),  # exactly at the inclusive 24-hour boundary
    (-21, {}, {}, "restored"),
    (-24, {}, None, "missing"),
    (-24, {}, {"published_at": stamp(-23)}, "not_expired"),
    (-24, {"summary": "Price corrected"}, {}, "revision"),
    (-24, {}, {"title": "Edited during gap"}, "revision"),
    (-24, {"url": "https://example.org/b"}, {}, "revision"),
    (-24, {"first_seen_at": stamp(1)}, {}, "identity"),
    (-24, {"site_id": "other"}, {}, "identity"),
    (-24, {"publication_time_basis": "ithome_first_seen"}, {}, "clock"),
    (-24, {}, {"publication_time_basis": "infoq_utc8"}, "clock"),
    (-24, {"source_updated_at": stamp(1)}, {}, "uncertain"),
    (-24, {"published_at": stamp(3)}, {}, "uncertain"),
    (-24, {"source_updated_at": stamp(2)}, {}, "elapsed"),
])
def test_reentry_reasons(state, old, current, prior, reason):
    step(state, 0, [article(old)])
    step(state, 1, [], 0)
    row = article(2, **current)
    before = json.dumps(row)
    result = step(state, 2, [row], 1, article(-24, **prior) if prior is not None else None)
    assert result["partial"] is False and result[reason] == 1
    assert json.dumps(row) == before
    assert step(state, 3, [row], 2) == {"partial": False}


@pytest.mark.parametrize("summary,kind", [
    ("", "missing"), ("Atlas AI release!!!", "echo"), ("short", "short"),
    ("The product is available in three regions from today.", "detail"),
])
def test_native_material_and_archive_mutation(state, summary, kind):
    row = article(-24, summary=summary)
    step(state, 0, [row])
    step(state, 1, [], 0)
    prior = health.capture({ID: row})
    row.update(published_at=stamp(2), source_material={"title": row["title"], "summary": summary},
               title="Translated headline", summary="Generated summary")
    result = health.refresh(state, [row], prior, stamp(1), stamp(2), 24)
    assert result["material_" + kind] == 1
    if summary:
        assert result["elapsed"] == 1
    assert all(s not in state.read_text() for s in ("Atlas", "example.org", "Translated", "Generated"))


@pytest.mark.parametrize("delta,changes,expected", [
    (6, {}, {"forward": 1, "large_forward": 1}),
    (-6, {}, {"backward": 1, "large_backward": 1}),
    (5.99, {}, {"forward": 1}),
    (6, {"publication_time_basis": "infoq_utc8"}, {"clock_shift": 1}),
    (6, {"summary": "New capabilities"}, {"content_shift": 1}),
    (6, {"source_updated_at": stamp(-1)}, {"uncertain_shift": 1}),
])
def test_continuous_time_changes(state, delta, changes, expected):
    step(state, 0, [article(-10)])
    assert step(state, 1, [article(-10 + delta, **changes)], 0) == {"partial": False, **expected}


def test_retention_and_gap_boundaries(state):
    step(state, 0, [article()])
    for h in range(2, 21 * 24 + 1, 2):
        assert step(state, h, [], h-2) == {"partial": False}
    assert ID in state.read_text()
    step(state, 505, [], 504)
    assert ID not in state.read_text()
    assert step(state, 508, [article(508)], 505)["reason"] == "gap"


@pytest.mark.parametrize("bad", ["syntax", "version", "stamp", "extra", "duplicate", "entry", "group", "size"])
def test_invalid_state_is_reseeded(state, bad):
    step(state, 0, [article()])
    d = json.loads(state.read_text())
    if bad == "version":
        d["version"] = True
    elif bad == "stamp":
        d["at"] -= 1
    elif bad == "extra":
        d["unknown"] = "private"
    elif bad == "duplicate":
        d["absent"] = [[d["at"]-1, d["active"]]]
    elif bad == "entry":
        d["active"][ID][2] = "invalid"
    elif bad == "group":
        d["absent"] = [[d["at"], {}]]
    state.write_text({"syntax": "{", "size": "x" * (health.MAX_BYTES+1)}.get(bad, json.dumps(d)))
    assert step(state, 1, [article()], 0) == {"partial": True, "reason": "invalid_state"}
    assert step(state, 2, [article()], 1) == {"partial": False}


def test_diagnostic_failure_retains_state(state, monkeypatch):
    assert step(state, 0, [article()], -1)["reason"] == "cold_start"
    saved = state.read_bytes()
    assert step(state, 0, [], 0)["reason"] == "order"
    assert step(state, 1, [], 0, window=48)["reason"] == "window"
    assert step(state, 1, [article(), article()], 0)["reason"] == "invalid_pool"
    monkeypatch.setattr(health, "MAX_BYTES", 20)
    assert step(state, 1, [article()], 0)["reason"] == "capacity"
    assert state.read_bytes() == saved
