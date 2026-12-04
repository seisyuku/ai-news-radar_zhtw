from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json

import pytest
from requests import HTTPError

from scripts import openrouter_models as o, update_news as u


NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)
DAY1, DAY2 = "2026-12-20", "2027-01-05"


def model(key, **extra):
    return {"id": f"example/{key}", "name": key.upper(), **extra}


def catalog(*rows):
    return {"data": list(rows), "total_count": len(rows), "links": {"next": None}}


class Response:
    def __init__(self, payload, date, *, age=0, code=200):
        self.payload = payload
        self.status_code = code
        self.headers = {"Date": format_datetime(date, usegmt=True), "Age": str(age), "Content-Type": "application/json"}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise HTTPError("provider body is private")

    def iter_content(self, _size):
        yield json.dumps(self.payload).encode()


class Session:
    def __init__(self, payload, now, *, count=None, age=0, code=200, response_at=None):
        self.calls = []
        self.response_at = response_at or now
        self.payload = payload
        self.count = payload.get("total_count") if count is None else count
        self.age, self.code = age, code

    def get(self, url, **kwargs):
        assert kwargs["allow_redirects"] is False and kwargs["stream"]
        self.calls.append(url)
        body = self.payload if url == o.MODELS_URL else {"data": {"count": self.count}}
        return Response(body, self.response_at, age=self.age, code=self.code)


def test_lifecycle_add_remove_expiration_recovery_and_relisting(tmp_path):
    path = tmp_path / o.STATE_FILE
    a, b, c, d = model("a", expiration_date=None), model("b", expiration_date=DAY1), model("c"), model("d")
    alias = {"id": "~example/current", "name": "Current alias", "expiration_date": None}
    router = {"id": "openrouter/auto", "name": "Auto Router", "expiration_date": None}

    def refresh(now, *rows):
        session = Session(catalog(*rows, alias, router), now)
        report = o.refresh(session, now, path)
        assert report["ok"]
        return o.load_state(path), report, session.calls

    state, status, calls = refresh(NOW, a, b, c, d)
    assert state["signals"] == [] and sorted(state["models"]) == [a["id"], b["id"], c["id"], d["id"]]
    assert status["item_count"] == 6 and calls == [o.MODELS_URL, o.COUNT_URL]

    first = NOW + timedelta(minutes=15)
    a["expiration_date"], c["expiration_date"] = DAY1, DAY1
    new = model("e", expiration_date=None)
    state, status, calls = refresh(first, a, model("b"), c, new)
    assert state["models"][b["id"]]["expiration_date"] == DAY1
    assert state["missing"] == {d["id"]: o.stamp(first)}
    assert [(e["event_type"], e["model_id"]) for e in state["signals"]] == [("MODEL_ADDED", new["id"]), ("EXPIRATION_ADDED", a["id"])]
    assert status["signal_count"] == 2 and calls == [o.MODELS_URL, o.COUNT_URL]

    second = first + timedelta(minutes=15)
    a["expiration_date"], b["expiration_date"] = DAY2, None
    state, status, _ = refresh(second, a, b, c, new)
    assert state["missing"] == {} and d["id"] not in state["models"]
    assert [e["event_type"] for e in state["signals"][-3:]] == ["EXPIRATION_CHANGED", "EXPIRATION_REMOVED", "MODEL_REMOVED"]
    removed = state["signals"][-1]
    assert removed["observed_at"] == o.stamp(first) and removed["confirmed_at"] == o.stamp(second)
    assert (removed["old_value"], removed["new_value"]) == ("listed", "absent")
    assert "effective_at" not in removed
    assert status["signal_count"] == 3
    assert removed in o.visible_signals(path, second)
    assert removed not in o.visible_signals(path, first + o.SIGNAL_WINDOW)
    assert o.visible_signals(path, first) == []

    unchanged = path.read_bytes()
    _, retry, calls = refresh(second, a, b, c, new)
    assert retry["signal_count"] == 0 and path.read_bytes() == unchanged and calls == [o.MODELS_URL]
    state, restored, calls = refresh(second + timedelta(minutes=15), new, d, c, b, a)
    assert restored["signal_count"] == 0 and d["id"] in state["models"] and d["id"] not in state["removed"]
    assert calls == [o.MODELS_URL]
    state, _, _ = refresh(second + timedelta(hours=24), a, b, c, d, new)
    assert state["signals"] == []


@pytest.mark.parametrize("problem", ("empty", "partial", "next", "duplicate", "bad_date", "count", "stale", "429"))
def test_failed_observations_keep_last_baseline_and_pending_removal(tmp_path, problem):
    path = tmp_path / o.STATE_FILE
    a, b = model("a"), model("b")
    assert o.refresh(Session(catalog(a,b), NOW), NOW, path)["ok"]
    first = NOW + timedelta(minutes=15)
    assert o.refresh(Session(catalog(a), first), first, path)["ok"]
    prior = path.read_bytes()
    now = first + timedelta(minutes=15)
    session = Session(catalog(a), now)
    if problem == "empty": session.payload = catalog()
    if problem == "partial": session.payload["total_count"] = 2
    if problem == "next": session.payload["links"]["next"] = "https://example.invalid/page"
    if problem == "duplicate": session.payload = catalog(a, a)
    if problem == "bad_date": session.payload = catalog(model("a", expiration_date="2026-02-31"))
    if problem == "count": session.count = 2
    if problem == "stale": session.age = 121
    if problem == "429": session.code = 429
    status = o.refresh(session, now, path)
    assert not status["ok"] and status["signal_count"] == 0 and path.read_bytes() == prior
    assert status["error"] == {"429": "fetch_failed", "count": "catalog_count_mismatch", "stale": "stale_catalog_response"}.get(problem, "invalid_catalog")
    assert o.refresh(Session(catalog(a,b), now), now, path)["ok"]
    assert o.load_state(path)["missing"] == {} and o.load_state(path)["signals"] == []


def test_cached_and_older_responses_do_not_confirm_a_removal(tmp_path):
    path = tmp_path / o.STATE_FILE
    a, b = model("a"), model("b")
    assert o.refresh(Session(catalog(a,b), NOW), NOW, path)["ok"]
    first = NOW + timedelta(minutes=15)
    assert o.refresh(Session(catalog(a), first), first, path)["ok"]
    prior = path.read_bytes()
    later = first + timedelta(seconds=50)
    replay = Session(catalog(a), later, response_at=first, age=50)
    assert o.refresh(replay, later, path)["ok"] and replay.calls == [o.MODELS_URL]
    assert not o.refresh(Session(catalog(a), later, response_at=first - timedelta(seconds=1)), later, path)["ok"]
    assert not o.refresh(Session(catalog(b), later, response_at=first), later, path)["ok"]
    assert path.read_bytes() == prior
    assert o.refresh(Session(catalog(a), later), later, path)["signal_count"] == 0
    assert o.load_state(path)["missing"] == {b["id"]: o.stamp(first)}


def test_corrupt_state_locked_state_and_write_failure_fail_closed(tmp_path, monkeypatch):
    path = tmp_path / o.STATE_FILE
    session = Session(catalog(model("a")), NOW)
    with o.state_lock(path):
        assert o.refresh(session, NOW, path)["error"] == "lifecycle_lock_unavailable"
    assert not path.exists() and session.calls == []
    path.write_text("broken JSON")
    assert o.refresh(session, NOW, path)["error"] == "lifecycle_state_unavailable"
    assert path.read_text() == "broken JSON" and session.calls == []
    path.unlink()
    assert o.refresh(session, NOW, path)["ok"]
    previous = path.read_bytes()
    later = NOW + timedelta(minutes=15)
    def fail_write(*args):
        raise OSError("disk is unavailable")
    monkeypatch.setattr(o, "atomic_write_text", fail_write)
    assert o.refresh(Session(catalog(model("a"), model("b")), later), later, path)["error"] == "lifecycle_write_failed"
    assert path.read_bytes() == previous


@pytest.mark.parametrize(("failure", "error"), [
    ("lock", "lifecycle_lock_unavailable"), ("write", "lifecycle_write_failed"),
    ("corrupt", "lifecycle_state_unavailable"), ("future", "lifecycle_state_unavailable"),
])
def test_failed_refresh_projects_committed_signals_and_recovers(tmp_path, monkeypatch, failure, error):
    path = tmp_path / o.STATE_FILE
    a, b, c = model("a"), model("b"), model("c")
    assert o.refresh(Session(catalog(a), NOW), NOW, path)["ok"]
    added_at = NOW + timedelta(minutes=1)
    status, previous_signals = o.refresh_with_signals(Session(catalog(a, b), added_at), added_at, path)
    assert status["signal_count"] == 1
    valid_state = path.read_bytes()
    later = added_at + timedelta(minutes=1)
    at = NOW if failure == "future" else later
    session = Session(catalog(a, b, c), at)
    if failure == "corrupt":
        path.write_bytes(b"incomplete")
    before_failure = path.read_bytes()
    if failure == "lock":
        with o.state_lock(path):
            status, visible = o.refresh_with_signals(session, at, path)
    else:
        with monkeypatch.context() as patch:
            if failure == "write":
                def fail_write(*_args):
                    raise OSError("write failed")
                patch.setattr(o, "atomic_write_text", fail_write)
            status, visible = o.refresh_with_signals(session, at, path)
    assert status["error"] == error and not status["ok"] and status["signal_count"] == 0
    assert visible == (previous_signals if failure in ("lock", "write") else [])
    assert session.calls == ([o.MODELS_URL] if failure == "write" else [])
    assert path.read_bytes() == before_failure

    if failure == "corrupt":
        path.write_bytes(valid_state)
    recovered, visible = o.refresh_with_signals(Session(catalog(a, b, c), later), later, path)
    assert recovered["ok"] and recovered["signal_count"] == 1
    assert [s["model_id"] for s in visible] == [b["id"], c["id"]]
    assert visible == o.visible_signals(path, later)


@pytest.mark.parametrize("extra_observation", [False, True], ids=["direct", "with-intermediate"])
@pytest.mark.parametrize("offset_seconds", [-1, 0, 1, 86400],
                         ids=["before-21d", "exactly-21d", "after-21d", "day-22"])
def test_relisting_depends_on_time_since_confirmed_removal(tmp_path, extra_observation, offset_seconds):
    path = tmp_path / o.STATE_FILE
    a, b = model("a"), model("b")

    def refresh(at, *models):
        report = o.refresh(Session(catalog(*models), at), at, path)
        assert report["ok"]
        return report["signal_count"]

    first_missing = NOW + timedelta(minutes=1)
    confirmed = first_missing + timedelta(minutes=15)
    assert refresh(NOW, a, b) == 0
    assert refresh(first_missing, a) == 0
    assert refresh(confirmed - timedelta(seconds=1), a) == 0
    assert refresh(confirmed, a) == 1
    assert o.load_state(path)["removed"] == {b["id"]: o.stamp(confirmed)}

    returned = confirmed + timedelta(days=21, seconds=offset_seconds)
    if extra_observation:
        assert refresh(returned - timedelta(seconds=1), a) == 0
    expected = [("MODEL_ADDED", b["id"])] if offset_seconds > 0 else []
    assert refresh(returned, a, b) == len(expected)
    state = o.load_state(path)
    assert state["removed"] == {} and b["id"] in state["models"]
    assert [(s["event_type"], s["model_id"]) for s in o.visible_signals(path, returned)] == expected
    assert refresh(returned, a, b) == 0
    assert o.load_state(path) == state


def test_openrouter_uses_bounded_no_retry_transport():
    with u.create_session() as session:
        assert session.get_adapter(o.MODELS_URL).max_retries.total == 0
        assert session.get_adapter(o.COUNT_URL).max_retries.total == 0
