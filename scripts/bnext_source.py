"""Business Next homepage intake, bounded catch-up and paired observations."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from statistics import median
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup

HOME = "https://www.bnext.com.tw/"
NAME = "數位時代"
NATIVE = "bnext_native"
GOOGLE = "bnext_news"
INTERVAL = 6 * 3600
WEEK = 7 * 86400
LIMIT = 8
ARTICLE = re.compile(r"https://www\.bnext\.com\.tw/article/([1-9][0-9]{0,9})/[A-Za-z0-9_-]{1,240}")
EDITIONS = {"www.bnext.com.tw": "main", "bnext.com.tw": "main",
            "meet.bnext.com.tw": "meet", "fc.bnext.com.tw": "fc"}


def _read(session, url, *, head_only=False):
    # Only fixed lists and validated publisher article paths. No redirect,
    # external canonical, embedded URL, or linked resource is requested.
    with session.get(url, timeout=(3, 6), stream=True, allow_redirects=False,
                     headers={"Accept": "text/html", "Accept-Language": "zh-TW,zh;q=0.9"}) as response:
        response.raise_for_status()
        if response.status_code != 200 or response.headers.get("Content-Type", "").split(";")[0].lower() != "text/html":
            raise ValueError("invalid_bnext_response")
        data = bytearray()
        for chunk in response.iter_content(16384):
            data.extend(chunk)
            if len(data) > (262144 if head_only else 1500000):
                raise ValueError("oversize_bnext_response")
            if head_only and b"</head>" in data:
                break
    return BeautifulSoup(bytes(data).split(b"</head>")[0] if head_only else bytes(data),
                         "html.parser", from_encoding="utf-8")


def _entry(title, link, date, summary):
    if not isinstance(title, str) or not title.strip() or not isinstance(date, str):
        raise ValueError("invalid_bnext_fields")
    stamp = datetime.fromisoformat(date.replace("Z", "+00:00"))
    if not stamp.tzinfo:
        raise ValueError("missing_bnext_offset")
    return {"title": title.strip()[:500], "link": link, "published": stamp.astimezone(timezone.utc),
            "summary": summary[:500] if isinstance(summary, str) else ""}


def homepage(soup):
    for node in soup.find_all(attrs={"wire:initial-data": True}):
        data = json.loads(node["wire:initial-data"])
        if data.get("fingerprint", {}).get("name") != "home-newest":
            continue
        records = data["serverMemo"]["data"]["records"]
        if not isinstance(records, list) or not 1 <= len(records) <= 60:
            raise ValueError("invalid_bnext_records")
        found = {}
        for row in records:
            if not isinstance(row, dict) or row.get("is_ads") or row.get("is_topic"):
                continue
            url = row.get("link_url")
            match = ARTICLE.fullmatch(url) if isinstance(url, str) else None
            if not match or match[1] != str(row.get("id")):
                continue
            try:
                found[match[1]] = _entry(row.get("title"), url, row.get("dateGMT"), row.get("summary"))
            except ValueError:
                continue
        if found:
            return found
    raise ValueError("missing_bnext_homepage")


def fetch(session, now, previous, diagnostics, accepts):
    found = homepage(_read(session, HOME))
    ids = list(found)
    diagnostics.update(home_ids=ids, list_requests=0, metadata_requests=0, catchup_errors=0)
    # A normal refresh overlaps the previous homepage. Only bootstrap or a
    # complete turnover needs the next page of listings and missing timestamps.
    prior = previous.get("home_ids")
    if not isinstance(prior, list) or not any(i in prior for i in ids):
        try:
            for path in ("articles", "articles?page=2"):
                diagnostics["list_requests"] += 1
                listing = _read(session, HOME + path)
                cards = {}
                for anchor in listing.select("a[href]"):
                    url = anchor["href"]
                    match = ARTICLE.fullmatch(url)
                    if match and (heading := anchor.parent.find("h2")):
                        cards[match[1]] = (heading.get_text(strip=True), url)
                if not cards:
                    raise ValueError("missing_bnext_list")
                for ident, (title, url) in cards.items():
                    if ident in found or not accepts(title, url):
                        continue
                    if diagnostics["metadata_requests"] >= 3:
                        diagnostics["catchup_capped"] = True
                        break
                    diagnostics["metadata_requests"] += 1
                    head = _read(session, url, head_only=True)
                    date = head.select_one('meta[name="my:publish_date"]')
                    summary = head.select_one('meta[name="description"]')
                    found[ident] = _entry(title, url, date.get("content") if date else None,
                                          summary.get("content") if summary else "")
                if diagnostics.get("catchup_capped"):
                    break
        except (ValueError, requests.RequestException):
            diagnostics["catchup_errors"] += 1  # Keep the independently valid homepage.
    return sorted((row for row in found.values() if row["published"] <= now),
                  key=lambda row: row["published"], reverse=True)


def last_attempt(previous, stamp):
    last = previous.get("last_google_attempt")
    return last if type(last) is int and 0 < last <= stamp else None


def edition(item):
    if item.source == NAME:
        return "main"
    href = (item.meta.get("rss_source") or {}).get("href") or ""
    return EDITIONS.get(urlsplit(href).hostname, "other")


def _fingerprint(item, title_key):
    label = edition(item)
    key = title_key(item) or item.url
    return label + "-" + hashlib.sha256(key.encode()).hexdigest()[:24]


def _trial(previous, stamp, observed, health):
    """Fixed seven-day cohort. First poll times measure ingestion, not indexing."""
    start = previous.get("start")
    if type(start) is not int or not 0 < start <= stamp:
        previous, start = {}, stamp
    end = start + WEEK
    samples = {}
    saved = previous.get("samples")
    if isinstance(saved, dict):
        for key, pair in list(saved.items())[:1024]:
            if (isinstance(key, str) and re.fullmatch(r"(main|meet|fc|other)-[0-9a-f]{24}", key)
                    and isinstance(pair, list) and len(pair) == 4
                    and all(type(v) is int and (v == 0 or start <= v <= min(stamp, end)) for v in pair)):
                samples[key] = pair.copy()
    report = {"start": start, "end": end, "complete": stamp >= end,
              "capacity_reached": previous.get("capacity_reached") is True}
    # Keep a bounded, whitelisted summary after expiry. Never republish arbitrary
    # fields from an earlier status or restart a finished trial on each refresh.
    finished = stamp >= end and previous.get("complete") is True
    rounds = previous.get("parallel_rounds")
    report["parallel_rounds"] = rounds if type(rounds) is int and rounds >= 0 else 0
    if stamp < end and previous.get("last_round") != stamp and all(health[r]["ok"] for r in (NATIVE, GOOGLE)):
        report["parallel_rounds"] += 1
    for idx, route in enumerate((NATIVE, GOOGLE)):
        for suffix in ("ok", "failed"):
            field = route + "_" + suffix
            count = previous.get(field, 0)
            report[field] = count if type(count) is int and count >= 0 else 0
        status = health[route]
        if stamp >= end or status.get("skipped") or previous.get("last_round") == stamp:
            continue
        report[route + ("_ok" if status["ok"] else "_failed")] += 1
        for key, item in observed[route].items():
            published = int(item.published_at.timestamp())
            if not start <= published <= stamp:
                continue
            if key not in samples and len(samples) >= 1024:
                report["capacity_reached"] = True
                continue
            pair = samples.setdefault(key, [0, 0, 0, 0])
            if not pair[2 * idx]:
                pair[2 * idx:2 * idx + 2] = [stamp, published]
    last = previous.get("last_round")
    report["last_round"] = stamp if stamp < end else (last if type(last) is int else None)
    if finished:
        for k in ("native_only", "google_only", "both", "timestamp_disagreements", "paired_count",
                  "native_first", "google_first", "same_round", "native_median_seconds", "google_median_seconds"):
            value = previous.get(k)
            report[k] = value if type(value) in (int, float) and 0 <= value <= WEEK else None
        editions = previous.get("editions")
        report["editions"] = {key: editions[key] if isinstance(editions, dict)
                              and type(editions.get(key)) is int else 0 for key in ("meet", "fc", "other")}
        return report
    main = [v for k, v in samples.items() if k.startswith("main-")]
    both = [v for v in main if v[0] and v[2]]
    # Use the same publisher clock for both lags. Flag mismatched feed times.
    paired = [v for v in both if v[2] >= v[1]]
    report.update(
        native_only=sum(bool(a and not b) for a, _, b, _ in main),
        google_only=sum(bool(b and not a) for a, _, b, _ in main),
        both=len(both), timestamp_disagreements=sum(v[1] != v[3] for v in both),
        native_first=sum(v[0] < v[2] for v in both),
        google_first=sum(v[0] > v[2] for v in both),
        same_round=sum(v[0] == v[2] for v in both),
        paired_count=len(paired),
        native_median_seconds=median(v[0] - v[1] for v in paired) if paired else None,
        google_median_seconds=median(v[2] - v[1] for v in paired) if paired else None,
        editions={e: sum(k.startswith(e + "-") for k in samples) for e in ("meet", "fc", "other")},
    )
    if stamp < end:
        report["samples"] = samples
    return report


def combine(now, previous, diagnostics, candidates, health, title_key):
    stamp = int(now.timestamp())
    last = last_attempt(previous, stamp) if health[GOOGLE].get("skipped") else stamp
    diagnostics.update(last_google_attempt=last, next_google_due=last + INTERVAL if last else None)
    if "home_ids" not in diagnostics and isinstance(previous.get("home_ids"), list):
        diagnostics["home_ids"] = [v for v in previous["home_ids"][:60]
                                   if isinstance(v, str) and re.fullmatch(r"[0-9]{1,10}", v)]
    observed = {route: {_fingerprint(row, title_key): row for row in candidates[route]}
                for route in (NATIVE, GOOGLE)}
    prior = previous.get("trial")
    diagnostics["trial"] = _trial(prior if isinstance(prior, dict) else {}, stamp, observed, health)
    # Remember admitted titles through the intake window, including
    # after the trial. Do not let an earlier Google hit suppress the original.
    def history(field):
        saved = previous.get(field)
        if not isinstance(saved, dict):
            return {}
        return {k: v for k, v in saved.items()
                if isinstance(k, str) and re.fullmatch(r"(main|meet|fc|other)-[0-9a-f]{24}", k)
                and type(v) is int and stamp - 5 * 86400 <= v <= stamp}

    seen, supplemented = history("native_seen"), history("google_seen")
    native = observed[NATIVE]
    # New originals first, then newly discovered gaps. Repeated homepage
    # observations can update summaries without starving the six-hour poll.
    originals = [k for k in native if k not in seen][:LIMIT]
    gaps = [(k, row) for k, row in observed[GOOGLE].items()
            if k not in native and k not in seen and k not in supplemented]
    gaps.sort(key=lambda pair: pair[1].published_at, reverse=True)
    extra = gaps[:LIMIT - len(originals)]
    originals.extend([k for k in native if k in seen][:LIMIT - len(originals) - len(extra)])
    for k in originals:
        seen[k] = int(native[k].published_at.timestamp())
    for k, item in extra:
        supplemented[k] = int(item.published_at.timestamp())
    for field, values in (("native_seen", seen), ("google_seen", supplemented)):
        diagnostics[field] = dict(sorted(values.items(), key=lambda pair: pair[1])[-512:])
    diagnostics.update(native_candidates=len(native), google_candidates=len(observed[GOOGLE]),
                       google_added=len(extra), google_over_cap=len(gaps) - len(extra))
    return [native[k] for k in originals] + [row for _, row in extra]
