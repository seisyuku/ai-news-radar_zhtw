"""Opt-in OpenRouter catalog observations and model lifecycle signals."""

from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
from pathlib import Path
import re
from time import monotonic

import requests

try:
    from scripts.archive_output import atomic_write_text
except ModuleNotFoundError:  # direct generator CLI
    from archive_output import atomic_write_text


MODELS_URL = "https://openrouter.ai/api/v1/models"
COUNT_URL = MODELS_URL + "/count"
STATE_FILE = "openrouter-model-lifecycle.json"
SOURCE_ID = "openrouter_models"
MAX_MODELS = 4_096
MAX_BYTES = 3_000_000
MAX_AGE = timedelta(seconds=120)
CLOCK_TOLERANCE = timedelta(seconds=30)
SIGNAL_WINDOW = timedelta(hours=24)
CONFIRM_REMOVAL_AFTER = timedelta(minutes=15)
REMOVAL_HISTORY = timedelta(days=21)
_ID = re.compile(r"~?[A-Za-z0-9_.-]+/[A-Za-z0-9_.:+-]+")


def stamp(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def timestamp(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("invalid_timestamp")
    return datetime.fromisoformat(value)


def model_fields(row):
    model_id, name = row.get("id"), row.get("name")
    if (not isinstance(model_id, str) or len(model_id) > 160 or not _ID.fullmatch(model_id)
            or not isinstance(name, str) or not 1 <= len(name.strip()) <= 180
            or any(ord(char) < 32 for char in name)):
        raise ValueError("invalid_model_identity")
    model = {"name": name.strip()}
    if "expiration_date" in row:
        expiration = row["expiration_date"]
        if expiration is not None and (not isinstance(expiration, str)
                or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", expiration)):
            raise ValueError("invalid_expiration_date")
        if expiration is not None:
            date.fromisoformat(expiration)
        model["expiration_date"] = expiration
    return model_id, model


def parse_catalog(payload):
    if not isinstance(payload, dict):
        raise ValueError("invalid_catalog")
    rows, total, links = payload.get("data"), payload.get("total_count"), payload.get("links")
    if (not isinstance(rows, list) or type(total) is not int or not 0 < len(rows) == total <= MAX_MODELS
            or not isinstance(links, dict) or "next" not in links or links["next"] is not None):
        raise ValueError("incomplete_catalog")
    entries = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid_catalog_entry")
        model_id, model = model_fields(row)
        if model_id in entries:
            raise ValueError("duplicate_model_id")
        entries[model_id] = model
    # Moving aliases and the platform's routers are not named models.
    models = {key: model for key, model in entries.items() if not key.startswith(("~", "openrouter/"))}
    if not models:
        raise ValueError("empty_model_catalog")
    return models, total


def load_state(path: Path):
    try:
        with path.open("rb") as file:
            raw = file.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return {}
    if len(raw) > MAX_BYTES:
        raise ValueError("state_too_large")
    state = json.loads(raw)
    if not isinstance(state, dict) or type(state.get("schema_version")) is not int or state["schema_version"] != 1:
        raise ValueError("invalid_state_version")
    observed_at = timestamp(state["observed_at"])
    response_at = timestamp(state["response_at"])
    if (not re.fullmatch(r"[a-f0-9]{64}", state["catalog_sha256"])
            or not observed_at - MAX_AGE <= response_at <= observed_at + CLOCK_TOLERANCE):
        raise ValueError("invalid_state_observation")
    models, missing, removed, signals = (state[key] for key in ("models", "missing", "removed", "signals"))
    if (not isinstance(models, dict) or not 0 < len(models) <= MAX_MODELS
            or not isinstance(missing, dict) or not isinstance(removed, dict) or len(removed) > MAX_MODELS
            or set(missing) - set(models) or set(removed) & set(models)
            or not isinstance(signals, list)):
        raise ValueError("invalid_lifecycle_state")
    for key, model in models.items():
        if not isinstance(model, dict) or model_fields({**model, "id": key})[1] != model:
            raise ValueError("invalid_state_model")
    for key, when in (missing | removed).items():
        if not _ID.fullmatch(key) or timestamp(when) > observed_at:
            raise ValueError("invalid_state_history")
    for signal in signals:
        if (not isinstance(signal, dict) or not isinstance(signal.get("id"), str)
                or timestamp(signal["observed_at"]) > timestamp(signal["confirmed_at"])
                or timestamp(signal["confirmed_at"]) > observed_at):
            raise ValueError("invalid_state_signal")
    return state


def visible_signals(path, now):
    """Project recent confirmed changes from the last committed sensor state."""
    try:
        return signals_from_state(load_state(path), now)
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return []


def signals_from_state(state, now):
    if not state or timestamp(state["observed_at"]) > now:
        return []
    return [signal for signal in state["signals"]
            if now - SIGNAL_WINDOW < timestamp(signal["observed_at"])
            <= timestamp(signal["confirmed_at"]) <= now]


def make_signal(kind, model_id, model, before, after, observed_at, confirmed_at, digest):
    key = json.dumps([kind, model_id, before, after, observed_at], separators=(",", ":"))
    return {
        "id": hashlib.sha256(key.encode()).hexdigest(), "event_type": kind, "model_id": model_id,
        "model_name": model["name"], "old_value": before, "new_value": after,
        "observed_at": observed_at, "confirmed_at": confirmed_at,
        "evidence_url": MODELS_URL, "catalog_sha256": digest,
    }


def transition(previous, models, now, response_at, digest):
    """Compare a complete, fresh catalog observation to the previous one."""
    observed = stamp(now)
    old = previous.get("models", {})
    missing, removed, fresh = {}, {}, []
    for key, when in previous.get("removed", {}).items():
        if now - REMOVAL_HISTORY <= timestamp(when):
            removed[key] = when
    active = dict(models)
    for key in sorted(models.keys() - old.keys()):
        if previous and removed.pop(key, None) is None:
            fresh.append(make_signal("MODEL_ADDED", key, models[key], "absent", "listed", observed, observed, digest))
    for key in sorted(models.keys() & old.keys()):
        model, before = models[key], old[key]
        if "expiration_date" not in model and "expiration_date" in before:
            active[key] = {**model, "expiration_date": before["expiration_date"]}
        elif "expiration_date" in before and "expiration_date" in model and model["expiration_date"] != before["expiration_date"]:
            old_date, new_date = before["expiration_date"], model["expiration_date"]
            kind = "EXPIRATION_REMOVED" if new_date is None else "EXPIRATION_ADDED" if old_date is None else "EXPIRATION_CHANGED"
            fresh.append(make_signal(kind, key, model, old_date, new_date, observed, observed, digest))
    for key in sorted(old.keys() - models.keys()):
        first = previous["missing"].get(key)
        if first and now - timestamp(first) >= CONFIRM_REMOVAL_AFTER:
            removed[key] = observed
            fresh.append(make_signal("MODEL_REMOVED", key, old[key], "listed", "absent", first, observed, digest))
        else:
            missing[key] = first or observed
            active[key] = old[key]
    signals = [signal for signal in previous.get("signals", []) + fresh
               if now - SIGNAL_WINDOW < timestamp(signal["observed_at"]) <= now]
    state = {"schema_version": 1, "observed_at": observed, "response_at": stamp(response_at), "catalog_sha256": digest,
             "models": dict(sorted(active.items())), "missing": missing, "removed": removed,
             "signals": signals}
    return state, len(fresh)


def fetch_json(session, url, now, deadline, limit, observation=None):
    if monotonic() >= deadline:
        raise TimeoutError("openrouter_deadline")
    params = {"observation": observation} if observation else None
    with session.get(url, params=params, timeout=(4, 6), stream=True, allow_redirects=False,
                     headers={"Accept": "application/json", "Cache-Control": "no-cache"}) as response:
        response.raise_for_status()
        if response.status_code != 200 or response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise ValueError("invalid_catalog_response")
        response_at = parsedate_to_datetime(response.headers["Date"])
        age = int(response.headers.get("Age", "0"))
        if (response_at.tzinfo is None or not 0 <= age <= MAX_AGE.total_seconds()
                or not now - MAX_AGE <= response_at <= now + CLOCK_TOLERANCE):
            raise ValueError("stale_catalog_response")
        content = bytearray()
        for chunk in response.iter_content(16_384):
            if monotonic() >= deadline:
                raise TimeoutError("openrouter_deadline")
            if len(content) + len(chunk) > limit:
                raise ValueError("openrouter_response_too_large")
            content.extend(chunk)
    return json.loads(content), response_at, hashlib.sha256(content).hexdigest()


def refresh(session, now, path):
    """Return source health for callers that only need the refresh status."""
    status, _ = refresh_with_signals(session, now, path)
    return status


def refresh_with_signals(session, now, path):
    """Return source health and visible signals for the same observation."""
    started = monotonic()
    status = {"site_id": SOURCE_ID, "site_name": "OpenRouter Model Catalog", "ok": False,
              "item_count": 0, "signal_count": 0, "error": None}
    state = None
    try:
        with state_lock(path):
            try:
                state = load_state(path)
                if state and timestamp(state["observed_at"]) > now:
                    raise ValueError("future_state")
            except (OSError, ValueError, KeyError, TypeError, RecursionError):
                status["error"] = "lifecycle_state_unavailable"
                return status, []
            deadline = started + 18
            try:
                total, signals, state = observe(session, now, path, state, deadline)
            except ValueError as exc:
                if str(exc) not in {"catalog_count_mismatch", "stale_catalog_response"}:
                    raise
                # Request both endpoints under a fresh cache key within the same deadline.
                total, signals, state = observe(session, now, path, state, deadline, int(now.timestamp()))
            status.update(ok=True, item_count=total, signal_count=signals)
    except (requests.RequestException, TimeoutError):
        status["error"] = "fetch_failed"
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        reason = str(exc)
        status["error"] = reason if reason in {"catalog_count_mismatch", "stale_catalog_response"} else "invalid_catalog"
    except (BlockingIOError, ImportError):
        status["error"] = "lifecycle_lock_unavailable"
    except OSError:
        status["error"] = "lifecycle_write_failed"
    finally:
        status["duration_ms"] = round((monotonic() - started) * 1_000)
    # Without the directory lock we can still read one atomically committed v1 file.
    visible = visible_signals(path, now) if state is None else signals_from_state(state, now)
    return status, visible


@contextmanager
def state_lock(path):
    """Lock the output directory without creating a published lock file."""
    import fcntl

    directory = os.open(path.parent, os.O_RDONLY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(directory)


def observe(session, now, path, previous, deadline, observation=None):
    payload, response_at, digest = fetch_json(session, MODELS_URL, now, deadline, MAX_BYTES, observation)
    models, total = parse_catalog(payload)
    if previous:
        last_response = timestamp(previous["response_at"])
        if response_at < last_response or (response_at == last_response and digest != previous["catalog_sha256"]):
            raise ValueError("older_catalog_response")
        if response_at == last_response or now <= timestamp(previous["observed_at"]):
            return total, 0, previous
    if not previous or previous["models"].keys() - models.keys():
        count, _, _ = fetch_json(session, COUNT_URL, now, deadline, 4_096, observation)
        count = count.get("data") if isinstance(count, dict) else None
        if not isinstance(count, dict) or type(count.get("count")) is not int or count["count"] != total:
            raise ValueError("catalog_count_mismatch")
    state, signals = transition(previous, models, now, response_at, digest)
    text = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
    if len(text.encode()) > MAX_BYTES or len(state["removed"]) > MAX_MODELS:
        raise ValueError("lifecycle_state_too_large")
    atomic_write_text(path, text)
    return total, signals, state
