"""Read-only AI Tracker RSS trial. Never imported by the production collector."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from . import evidence_policy, update_news as news
from .ai_tracker_source import ARTICLE, ROOT, RSS, published_at
from .ai_relevance import assess_article

BASELINE = "https://seisyuku.github.io/ai-news-radar_zhtw/data/latest-24h-all.json"
DAY = timedelta(days=1)


def classify(item):
    base, result = assess_article(item)
    topic = result["reason"].removeprefix("article_") if not base["is_ai_related"] and result["is_ai_related"] else None
    return dict(ai_related=result["is_ai_related"], base_relevance=base,
                supplemental_topic=topic)


def download(session, url, limit):
    with session.get(url, timeout=20, stream=True, allow_redirects=False,
                     headers={"User-Agent": news.BROWSER_UA}) as response:
        response.raise_for_status()
        if response.status_code != 200:
            raise ValueError("unexpected_status")
        mime = response.headers.get("Content-Type", "")
        if url == RSS:
            evidence_policy.validate_text_mime(mime, feed=True)
        body = bytearray()
        for chunk in response.iter_content(65536):
            if len(body) + len(chunk) > limit:
                raise ValueError("response_too_large")
            body.extend(chunk)
        if url == RSS:
            return evidence_policy.validate_text_bytes(bytes(body), mime, feed=True)
        return bytes(body)


def collect(content, now):
    entries = news.parse_group_feed_entries(content, now)
    rejected = Counter()
    rows = {}
    for entry in entries:
        title = (entry.get("title") or "").strip()
        url = (entry.get("link") or "").strip().rstrip("/")
        published = published_at(entry)
        summary = news.feed_entry_evidence(entry, max_chars=320)["summary"]
        if not (title and summary and ARTICLE.fullmatch(url) and published):
            rejected["invalid_fields"] += 1
            continue
        if published > now:
            rejected["future"] += 1
            continue
        if url in rows:
            rejected["duplicate"] += 1
            continue
        item = dict(source="AI Tracker", source_id="ai_tracker", site_id="curated_media",
                    title=title, summary=summary, url=url, published_at=news.iso(published))
        item["in_24h"] = published > now - DAY
        item.update(classify(item))
        rows[url] = item
    if not rows:
        raise ValueError("no_valid_items")
    items = sorted(rows.values(), key=lambda x: x["published_at"], reverse=True)
    return items, dict(feed_entries=len(entries), retained=len(items), rejected=dict(rejected),
                       in_24h=sum(x["in_24h"] for x in items),
                       supplemental_in_24h=sum(x["in_24h"] and bool(x["supplemental_topic"]) for x in items),
                       ai_in_24h=sum(x["in_24h"] and x["ai_related"] for x in items))


def compare(items, snapshot, now):
    """Rank review hints only. Missing matches do not establish new events."""
    cutoff = news.parse_iso(snapshot.get("generated_at"))
    pool = snapshot.get("items_all_raw")
    if not cutoff or not timedelta(0) <= now - cutoff < timedelta(hours=2):
        raise ValueError("stale_snapshot")
    if snapshot.get("window_hours") != 24 or not isinstance(pool, list) or not pool:
        raise ValueError("invalid_snapshot")
    hints = []
    for row in items:
        if not cutoff - DAY < news.parse_iso(row["published_at"]) <= cutoff:
            continue
        title = row["title"]
        ranked = sorted(((news.title_similarity(title, ref["title"]), ref) for ref in pool
                         if news.story_titles_can_merge(title, ref["title"])),
                        key=lambda pair: pair[0], reverse=True)
        hints.append(dict(url=row["url"], title=title, review=[
            dict(similarity=score, title=ref["title"], url=ref["url"])
            for score, ref in ranked[:3] if score > 0]))
    return dict(generated_at=news.iso(cutoff), baseline_count=len(pool), comparisons=hints)


def run(session, directory, now):
    directory.mkdir(parents=True, exist_ok=False)
    stamp = news.iso(now)

    def save(name, data):
        (directory / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")

    status = dict(generated_at=stamp, mode="isolated_candidate_probe", source_id="ai_tracker",
                  feed_url=RSS, status="failed", comparison="skipped")
    try:
        items, counts = collect(download(session, RSS, 2_000_000), now)
    except (requests.RequestException, ValueError) as error:
        status["reason"] = str(error) if type(error) is ValueError else type(error).__name__
    else:
        status.update(counts, status="ok")
        save("candidate-items.json", dict(generated_at=stamp, items=items))
        try:
            snapshot = json.loads(download(session, BASELINE, 12_000_000))
            result = compare(items, snapshot, now)
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError) as error:
            status.update(comparison="failed", comparison_reason=(
                str(error) if type(error) is ValueError else type(error).__name__))
        else:
            save("review.json", result)
            status.update(comparison="ok", compared=len(result["comparisons"]),
                          baseline_at=result["generated_at"], baseline_count=result["baseline_count"])
    save("source-status.json", status)
    return status


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    output = Path.home() / "Downloads" / "ai-tracker-probe" / now.strftime("%Y%m%dT%H%M%S%fZ")
    with requests.Session() as client:
        client.trust_env = False
        result = run(client, output, now)
    print(output)
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(0 if result["comparison"] == "ok" else 1)
