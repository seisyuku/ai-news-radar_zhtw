"""Observe publication-time changes in the public raw pool, after selection."""

from collections import Counter
from datetime import datetime
from hashlib import blake2b
import json
import re
from typing import NamedTuple

try:
    from .archive_output import atomic_write_text
except ImportError:  # direct script invocation
    from archive_output import atomic_write_text

STATE_FILE = "reader-time-state.json"
MAX_BYTES = 2 * 1024 * 1024
HOUR = 3600 * 1_000_000
DAY = 24 * HOUR
RETENTION = 21 * DAY
LIVE = re.compile(
    r"\b(?:live blog|live updates?|live coverage|rolling coverage|correction|retraction|retracted|erratum)\b"
    r"|即時更新|滾動更新|更正|撤稿|持續更新", re.I)
ARTICLE_ID = re.compile("[0-9a-f]{40}")
DIGEST = re.compile("[0-9a-f]{32}")


def _time(value):
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return round(stamp.timestamp() * 1_000_000) if stamp.tzinfo else None
    except (AttributeError, ValueError, TypeError, OverflowError, OSError):
        return None


def _digest(*values):
    text = json.dumps(values, ensure_ascii=False, separators=(",", ":"))
    return blake2b(text.encode(), digest_size=16).hexdigest()


class Observation(NamedTuple):
    published: int | None
    flag: str
    identity: str
    content: str


def _material(row):
    native = row.get("source_material") or row
    return (native.get("title_original") or native.get("title") or "",
            native.get("summary") or "", row.get("url") or "")


def _inputs(row):
    return (row.get("published_at"), *_material(row), row.get("publication_time_basis"),
            row.get("source_updated_at"), row.get("first_seen_at"),
            (row.get("ingress") or {}).get("source_id") or row.get("site_id"))


def capture(archive):
    """Freeze comparison fields before merge. Only hash prior rows on re-entry."""
    return {key: _inputs(row) for key, row in archive.items()}


def _observe(values):
    stamp, title, summary, url, basis, updated, seen, source = values
    published = _time(stamp)
    if basis:
        flag = "clock"
    elif not source or not seen:
        flag = "identity"
    elif (not all(v.strip() for v in (title, summary, url)) or LIVE.search(title)
          or (updated and _time(updated) != published)):
        flag = "uncertain"
    else:
        flag = "ok"
    return Observation(published, flag, _digest(seen, source), _digest(title, summary, url))


def _material_kind(row):
    title, summary, _ = _material(row)
    if not summary:
        return "missing"
    title, summary = (re.sub(r"[\W_]", "", v.casefold()) for v in (title, summary))
    if title == summary:
        return "echo"
    if title and summary not in title and len(summary.replace(title, "")) >= 24:
        return "detail"
    return "short"


def _return_reason(last, current, prior, previous, now):
    # last = last appearance in the list. prior = archive immediately before this refresh.
    if prior is None or None in (last.published, current.published, prior.published):
        return "missing"
    flags = (last.flag, current.flag, prior.flag)
    if "clock" in flags:
        return "clock"
    if "identity" in flags or last.identity != current.identity or prior.identity != current.identity:
        return "identity"
    if last.content != current.content or prior.content != current.content:
        return "revision"
    if prior.published >= previous - DAY:
        return "not_expired"
    if ("uncertain" in flags or not now - DAY <= current.published <= now
            or current.published <= prior.published):
        return "uncertain"
    return "elapsed" if last.published < now - DAY else "restored"


def _shift(old, new, counts):
    if old.published == new.published:
        return
    if "clock" in (old.flag, new.flag):
        counts["clock_shift"] += 1
    elif old.identity != new.identity or old.content != new.content:
        counts["content_shift"] += 1
    elif old.flag != "ok" or new.flag != "ok" or None in (old.published, new.published):
        counts["uncertain_shift"] += 1
    else:
        delta = new.published - old.published
        direction = "forward" if delta > 0 else "backward"
        counts[direction] += 1
        if abs(delta) >= 6 * HOUR:
            counts["large_" + direction] += 1


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def _load(path, previous):
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("oversized")
    obj = json.loads(raw, object_pairs_hook=_unique)
    if (not isinstance(obj, dict) or obj.keys() != {"version", "at", "active", "absent"}
            or type(obj["version"]) is not int or obj["version"] != 1
            or type(obj["at"]) is not int or obj["at"] != previous
            or not isinstance(obj["absent"], list)):
        raise ValueError("invalid or mismatched state")
    seen = set()

    def validate(rows):
        if not isinstance(rows, dict):
            raise ValueError("rows")
        for key, entry in rows.items():
            if (not ARTICLE_ID.fullmatch(key) or key in seen or not isinstance(entry, list)
                    or len(entry) != 4
                    or (entry[0] is not None and (type(entry[0]) is not int or abs(entry[0]) >= 10**18))
                    or entry[1] not in ("clock", "identity", "uncertain", "ok")
                    or not all(isinstance(v, str) and DIGEST.fullmatch(v) for v in entry[2:])):
                raise ValueError("invalid observation")
            seen.add(key)

    validate(obj["active"])
    lower = previous - RETENTION - 1
    for group in obj["absent"]:
        if not isinstance(group, list) or len(group) != 2 or not group[1]:
            raise ValueError("group")
        stamp, rows = group
        if type(stamp) is not int or not lower < stamp < previous:
            raise ValueError("group time")
        validate(rows)
        lower = stamp
    return obj["active"], obj["absent"]


def _dump(now, latest, groups):
    # One line per active article and per departure group keeps snapshot diffs small.
    def encode(value):
        return json.dumps(value, separators=(",", ":"))

    active = ",\n".join(encode(key) + ":" + encode(value) for key, value in latest.items())
    absent = ",\n".join(map(encode, groups))
    return ('{"version":1,"at":' + str(now) + ',"active":{\n' + active
            + '\n},"absent":[\n' + absent + '\n]}\n')


def _advance(latest, items, prior, previous, now, active, groups):
    counts = Counter()
    entering = latest.keys() - active.keys()
    keep = []
    returning = {}
    for stamp, rows in groups:
        if stamp < now - RETENTION:
            continue
        for key in entering.intersection(rows):
            returning[key] = rows.pop(key)
        if rows:
            keep.append((stamp, rows))
    for key, current in latest.items():
        if key in active:
            _shift(Observation(*active.pop(key)), current, counts)
        elif key in returning:
            reason = _return_reason(Observation(*returning[key]), current,
                                    _observe(prior[key]) if key in prior else None, previous, now)
            counts[reason] += 1
            counts["material_" + _material_kind(items[key])] += 1
    if active:
        keep.append((previous, active))
    return counts, keep


def _refresh(path, rows, prior, archive_time, generated_at):
    now, previous = _time(generated_at), _time(archive_time)
    if now is None or (previous is not None and now <= previous):
        return {"partial": True, "reason": "order"}
    items = {row["id"]: row for row in rows}
    if len(items) != len(rows) or not all(ARTICLE_ID.fullmatch(k) for k in items):
        return {"partial": True, "reason": "invalid_pool"}
    latest = {k: _observe(_inputs(row)) for k, row in items.items()}
    groups = []
    if previous is None or prior is None:
        reason = "no_archive"
    elif now - previous > 2 * HOUR:
        reason = "gap"
    else:
        try:
            active, history = _load(path, previous)
        except FileNotFoundError:
            reason = "cold_start"
        except (ValueError, RecursionError):
            reason = "invalid_state"
        else:
            reason = None
            counts, groups = _advance(latest, items, prior, previous, now, active, history)
    text = _dump(now, latest, groups)
    if len(text) > MAX_BYTES:  # ASCII only
        return {"partial": True, "reason": "capacity"}
    atomic_write_text(path, text)
    if reason:
        return {"partial": True, "reason": reason}
    return {"partial": False, **counts}


def refresh(path, rows, prior, archive_time, generated_at, window_hours):
    if window_hours != 24:
        return {"partial": True, "reason": "window"}
    try:
        return _refresh(path, rows, prior, archive_time, generated_at)
    except OSError:
        return {"partial": True, "reason": "io"}
    except Exception:
        # Diagnostics cannot prevent publication or expose arbitrary input/error text.
        return {"partial": True, "reason": "unavailable"}
