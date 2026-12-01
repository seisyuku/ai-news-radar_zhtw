"""Review existing Pulse leads against three fixed official pages."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import html
import json
from pathlib import Path
import re
from time import monotonic
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
import requests

try:
    from scripts import archive_output, evidence_policy, news_quality
except ModuleNotFoundError:  # direct generator CLI
    import archive_output
    import evidence_policy
    import news_quality


AWS_LICENSE = "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-ergo-1-0-license.html"
OPENAI_CHANGELOG = "https://developers.openai.com/api/docs/changelog.md"
OPENAI_DEPRECATIONS = "https://developers.openai.com/api/docs/deprecations.md"
APPROVED = {
    "aws_license": (AWS_LICENSE, AWS_LICENSE, "text/html"),
    "openai_changelog": (OPENAI_CHANGELOG, OPENAI_CHANGELOG.removesuffix(".md"), "text/markdown"),
    "openai_deprecations": (OPENAI_DEPRECATIONS, OPENAI_DEPRECATIONS.removesuffix(".md"), "text/markdown"),
}
MAX_PAGES = 2
MAX_BYTES = 256 * 1024
ROUND_SECONDS = 14
CHANGELOG_LOOKBACK_DAYS = 7
_ID = re.compile(r"[a-f0-9]{40}")
_EVENT_ID = re.compile(r"be1_[a-f0-9]{24}")
_DEPRECATION = re.compile(r"\b(?:deprecat\w+|retir\w+|shutdown|cutoff|deadline|sunset)\b|退役|停用|終止|停止支援|截止", re.I)
_SUBJECT = re.compile(r"(?<![\w.-])(?:gpt-[0-9][a-z0-9.-]*|gpt-(?:live|image)-[0-9][a-z0-9.-]*|chat-latest)(?![\w.-])|self-serve fine-tuning", re.I)
_TAGGED_MODEL = re.compile(r"Model: ([-.\w]+)", re.I)
_MONTH = re.compile(r"([A-Za-z]+), (20\d{2})")
_AWS_TERM = re.compile(r"\bexceeds US\$(\d{1,3}(?:,\d{3})+)\b.*?\bany consecutive (\d+) month period\b", re.I | re.S)
_FINE_TUNING_CHANGE = re.compile(
    r"previously announced ([A-Za-z]+ \d{1,2}, 20\d{2}),? as the cutoff for creating new self-serve fine-tuning jobs\..*?"
    r"moving that cutoff up to \**([A-Za-z]+ \d{1,2}, 20\d{2})", re.I | re.S,
)


def select_page(lead, article):
    title = str(article.get("title") or "")
    original_url = str(article.get("url") or "")
    text = f"{title}\n{lead.get('signal') or ''}"
    if (lead.get("lead_kind") == "license_threshold" and re.search(r"\bAmazon\b", text, re.I)
            and re.search(r"\bErgo\b", text, re.I)):
        return "aws_license", ()
    if re.search(r"\bOpenAI\b", text, re.I) or original_url.startswith(("https://openai.com/", "https://developers.openai.com/")):
        subjects = tuple(dict.fromkeys(match[0].lower().rstrip(".") for match in _SUBJECT.finditer(text)))
        if subjects:
            key = "openai_deprecations" if _DEPRECATION.search(text) else "openai_changelog"
            return key, subjects
    return None, ()


def snapshot_inputs(archive, status, merged):
    timestamp = archive["generated_at"]
    if status["generated_at"] != timestamp or merged["generated_at"] != timestamp:
        raise ValueError("snapshot_generations_differ")
    snapshot_time = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if snapshot_time.tzinfo is None:
        raise ValueError("snapshot_time_requires_timezone")
    quality = status["news_quality"]
    if quality["generated_at"] != timestamp:
        raise ValueError("diagnostic_generation_differs")
    brief = merged["brief_events"]
    governance = merged["publisher_governance"]
    if (brief["generated_at"] != timestamp or governance["generated_at"] != timestamp
            or governance["brief_generation_id"] != brief["generation_id"]
            or governance["brief_state_revision"] != brief["state_revision"]):
        raise ValueError("event_governance_generation_differs")
    if brief["status"] != "ready" or governance["status"] != "ready":
        raise ValueError("event_governance_unavailable")
    articles = {row["id"]: row for row in archive["items"]}
    in_window = {row["article_id"] for row in quality["articles"] if row["in_window"]}
    events = {}
    for event in brief["events"]:
        for article_id in in_window.intersection(event["member_article_ids"]):
            events.setdefault(article_id, []).append({"event_id": event["brief_event_id"], "phase_id": event["active_phase_id"]})
    binding = {"brief_generation_id": brief["generation_id"], "brief_state_revision": brief["state_revision"],
               "publisher_generation_id": governance["generation_id"], "registry_revision": governance["registry_revision"]}
    return snapshot_time, quality["review_leads"], articles, in_window, events, binding


def fetch_page(session, key, deadline):
    url, _, mime = APPROVED[key]
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError("round_deadline")
    with session.get(url, headers={"Accept": mime}, stream=True, allow_redirects=False,
                     timeout=(min(3, remaining), min(4, remaining))) as response:
        response.raise_for_status()
        if response.status_code != 200 or response.url != url:
            raise ValueError("invalid_official_response")
        if response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != mime:
            raise ValueError("unexpected_official_format")
        content = bytearray()
        for chunk in response.iter_content(16_384):
            if monotonic() >= deadline:
                raise TimeoutError("round_deadline")
            if len(content) + len(chunk) > MAX_BYTES:
                raise ValueError("official_page_too_large")
            content.extend(chunk)
    return bytes(content)


def read_text(content):
    if len(content) > MAX_BYTES:
        raise ValueError("official_page_too_large")
    return evidence_policy.validate_text_bytes(content).decode("utf-8-sig")


def aws_license(text):
    document = BeautifulSoup(text, "html.parser")
    main = document.find("main") or document.find(id="main-content")
    header = main.find("h1") if main else None
    if not header or header.get_text(" ", strip=True).casefold() != "amazon ergo open-weights license":
        raise ValueError("official_license_heading_missing")
    for node in main.select(evidence_policy.NON_TEXT_NODES):
        node.decompose()
    for node in main.find_all(["p", "li"]):
        quote = node.get_text(" ", strip=True)
        _, terms = news_quality.split_license_thresholds(quote)
        for clause in terms:
            match = _AWS_TERM.search(clause)
            normalized = clause.casefold()
            if (match and len(clause) <= 900 and all(term in normalized for term in (
                    "model as a service", "aggregate gross revenue", "of licensee and its affiliates",
                    "separate written agreement", "before offering"))):
                return {"field": "model_service_revenue_license_threshold",
                        "value": {"comparison": "greater_than", "amount": int(match[1].replace(",", "")),
                                  "currency": "USD", "consecutive_months": int(match[2]),
                                  "applies_to": "model_as_a_service", "revenue_basis": "licensee_and_affiliates_gross_revenue",
                                  "equivalent_currencies": "the equivalent in other currencies" in normalized,
                                  "requirement": "separate_written_agreement_before_offering"},
                        "heading": header.get_text(" ", strip=True), "quote": clause}
    return None


def markdown_sections(text):
    heading, lines = "", []
    fence = ""
    for line in text.splitlines():
        token = re.match(r"^`{3,}|^~{3,}", line.lstrip())
        if token:
            marker = token[0]
            if not fence:
                fence = marker
            elif marker.startswith(fence) and line.strip() == marker:
                fence = ""
            continue
        if fence:
            continue
        if line.startswith(("## ", "### ")):
            yield heading, lines
            heading, lines = line.lstrip("# "), []
        elif line and not line.lstrip().startswith(("|", ">", "#")):
            lines.append(line)
    yield heading, lines


def openai_notice(key, text, subjects, cutoff):
    title = "# Changelog" if key == "openai_changelog" else "# Deprecations"
    if not text.startswith(title + "\n"):
        raise ValueError("official_document_heading_missing")
    year = None
    candidates = []
    for heading, lines in markdown_sections(text):
        match = _MONTH.fullmatch(heading)
        if match:
            year = int(match[2])
        if key == "openai_changelog" and year is not None:
            try:
                notice = datetime.strptime(f"{heading} {year}", "%b %d %Y").date()
            except ValueError:
                continue
            if not cutoff - timedelta(days=CHANGELOG_LOOKBACK_DAYS) <= notice <= cutoff:
                continue
            tags = lines[0] if lines else ""
            tagged = {tag.lower() for tag in _TAGGED_MODEL.findall(tags)}
            matched = [subject for subject in subjects if subject in tagged]
            if matched and len(lines) > 1 and len(lines[1]) <= 900:
                candidates.append({"field": "api_changelog_notice", "value": {"subjects": matched, "notice_date": notice.isoformat()},
                                   "heading": f"{heading} {year}", "quote": lines[1]})
        elif (key == "openai_deprecations" and heading.casefold() == "update to openai’s self-serve fine-tuning"
              and "self-serve fine-tuning" in subjects):
            for line in lines:
                match = _FINE_TUNING_CHANGE.search(line)
                if match and len(line) <= 900:
                    before, after = [datetime.strptime(s, "%B %d, %Y").date() for s in match.groups()]
                    if after < before:
                        candidates.append({"field": "fine_tuning_creation_cutoff",
                                           "value": {"previous_date": before.isoformat(), "scheduled_date": after.isoformat()},
                                           "heading": heading, "quote": line})
    distinct = {json.dumps(candidate, sort_keys=True): candidate for candidate in candidates}
    return next(iter(distinct.values())) if len(distinct) == 1 else None


def review(directory, *, get_page, now=None):
    archive, status, merged = (json.loads((directory / name).read_text(encoding="utf-8"))
                               for name in ("archive.json", "source-status.json", "stories-merged.json"))
    return review_payloads(archive, status, merged, get_page=get_page, now=now)


def review_payloads(archive, status, merged, *, get_page, now=None, reader_articles=None):
    checked_at = now or datetime.now(timezone.utc)
    snapshot_time, leads, articles, in_window, events, binding = snapshot_inputs(archive, status, merged)
    deadline = monotonic() + ROUND_SECONDS
    pages, results = {}, []
    for lead in leads:
        article_id = lead.get("article_id")
        if not isinstance(article_id, str) or not _ID.fullmatch(article_id) or article_id not in articles or article_id not in in_window:
            continue
        if reader_articles is not None and article_id not in reader_articles:
            continue
        article = articles[article_id]
        key, subjects = select_page(lead, article)
        result = {"article_id": article_id, "events": events.get(article_id, []), "title": article.get("title"),
                  "original_url": article.get("url"), "status": "unapproved_subject"}
        if key is None:
            results.append(result)
            continue
        if key not in pages:
            if len(pages) == MAX_PAGES:
                results.append({**result, "status": "page_budget_exhausted"})
                continue
            if monotonic() >= deadline:
                results.append({**result, "status": "round_time_exhausted"})
                continue
            try:
                content = get_page(key, deadline)
                if monotonic() >= deadline:
                    raise TimeoutError("round_deadline")
                pages[key] = (read_text(content), hashlib.sha256(content).hexdigest())
            except (OSError, ValueError):
                pages[key] = None
        proof = pages[key]
        if proof is None:
            results.append({**result, "status": "official_page_unavailable"})
            continue
        try:
            raw, digest = proof
            fact = aws_license(raw) if key == "aws_license" else openai_notice(key, raw, subjects, snapshot_time.date())
        except ValueError:
            fact = None
        result.update(status="matched" if fact else "no_supported_match", evidence_url=APPROVED[key][1])
        if fact:
            result["material"] = {**fact, "sha256": digest, "checked_at": checked_at.isoformat()}
        results.append(result)
    return {"schema_version": 1, "snapshot_at": snapshot_time.isoformat(), "checked_at": checked_at.isoformat(), **binding,
            "page_attempts": list(pages), "results": results}


READER_SOURCES = {
    "model_service_revenue_license_threshold": ("aws_license", "AWS 模型授權"),
    "api_changelog_notice": ("openai_changelog", "OpenAI API 版本紀錄"),
    "fine_tuning_creation_cutoff": ("openai_deprecations", "OpenAI 自助微調停用公告"),
}


def reader_projection(archive, status, merged, *, get_page, now=None):
    checked_at = now or datetime.now(timezone.utc)
    if checked_at < datetime.fromisoformat(merged["generated_at"].replace("Z", "+00:00")):
        return None
    events = {row["brief_event_id"]: row for row in merged["brief_events"]["events"]
              if row["eligible"] and datetime.fromisoformat(row["effective_at"]) <= checked_at < datetime.fromisoformat(row["expires_at"])}
    reader_articles = {
        ref["id"] for event in events.values() for ref in event["sources"]
        if ref["role"] == "active_phase" and ref["phase_id"] == event["active_phase_id"]
        and ref["source_policy"]["allow_general"]
    }
    if not reader_articles:
        return None
    report = review_payloads(archive, status, merged, get_page=get_page, now=checked_at, reader_articles=reader_articles)
    rows = {}
    for result in report["results"]:
        material = result.get("material")
        if not material or len(result["events"]) != 1:
            continue
        article_id = result["article_id"]
        event_id = result["events"][0]["event_id"]
        event = events.get(event_id)
        if not event:
            continue
        source, label = READER_SOURCES[material["field"]]
        value = material["value"]
        if source == "aws_license":
            currency = "美元或等值外幣" if value["equivalent_currencies"] else "美元"
            detail = (f'模型即服務業者及其關係企業在任意連續 {value["consecutive_months"]} 個月的合計毛營收'
                      f'逾 {value["amount"]:,} {currency}，須在提供模型前另簽書面協議。')
        elif source == "openai_changelog":
            detail = f'{value["notice_date"]} 版本紀錄列有 {", ".join(value["subjects"])}。'
        else:
            detail = f'新建自助微調工作的截止日從 {value["previous_date"]} 提前到 {value["scheduled_date"]}。'
        row = {"event_id": event_id, "phase_id": event["active_phase_id"], "article_id": article_id,
               "expires_at": event["expires_at"], "source": source, "url": result["evidence_url"], "label": label,
               "detail": detail, "sha256": material["sha256"]}
        rows.setdefault((event_id, article_id, source), row)
    if not rows:
        return None
    return {"schema_version": 1, "record_type": "official_material_projection", "generated_at": merged["generated_at"],
            **{key: report[key] for key in ("checked_at", "brief_generation_id", "brief_state_revision",
                                          "publisher_generation_id", "registry_revision")}, "items": list(rows.values())}


def render_report(report):
    rows = {}
    official_urls = {page[1] for page in APPROVED.values()}
    for result in report["results"]:
        material = result.get("material")
        evidence_url = result.get("evidence_url")
        if not material or evidence_url not in official_urls:
            continue
        title = html.escape(str(result.get("title") or ""))
        bindings = result["events"]
        event_id = bindings[0]["event_id"] if len(bindings) == 1 else ""
        anchor = event_id if _EVENT_ID.fullmatch(event_id) else result["article_id"]
        article_id = html.escape(result["article_id"], quote=True)
        field = html.escape(material["field"], quote=True)
        evidence_link = f'<a href="{html.escape(evidence_url, quote=True)}">官方材料</a>'
        quote = f'<h3>{html.escape(material["heading"])}</h3><blockquote>{html.escape(material["quote"])}</blockquote>'
        card = (f'<section id="article-{article_id}-{field}"><h2>{title}</h2>'
                f'<p>{original_link(result.get("original_url"))}{evidence_link}</p>{quote}</section>')
        rows.setdefault(anchor, {})[(article_id, evidence_url, material["field"])] = card
    body = "\n".join(f'<article id="event-{html.escape(anchor, quote=True)}">' + "\n".join(cards.values()) + "</article>"
                     for anchor, cards in rows.items())
    body = body or "<p>這次沒有找到可配對的官方材料。</p>"
    return ("<!doctype html><html lang=zh-Hant><meta charset=utf-8>"
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            "<title>Pulse 官方材料查漏</title>"
            "<style>body{max-width:48rem;margin:2rem auto;padding:0 1rem;font:1rem/1.6 system-ui}"
            "article{border-top:1px solid #aaa}blockquote{overflow-wrap:anywhere}</style>"
            f"<main><h1>Pulse 官方材料查漏</h1><p>快照 {html.escape(report['snapshot_at'])}</p>{body}</main></html>")


def original_link(url):
    if not isinstance(url, str):
        return ""
    try:
        parsed = urlsplit(url)
        if parsed.scheme == "https" and parsed.hostname and parsed.username is None:
            return f'<a href="{html.escape(url, quote=True)}">新聞原文</a> · '
    except ValueError:
        pass
    return ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--saved-pages", type=Path, help="Use captured aws_license.html / openai_*.md files without HTTP")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    if args.saved_pages:
        def get_page(key, _deadline):
            suffix = ".html" if key == "aws_license" else ".md"
            with (args.saved_pages / (key + suffix)).open("rb") as file:
                return file.read(MAX_BYTES + 1)
        result = review(args.snapshot_dir, get_page=get_page)
    else:
        with requests.Session() as session:
            session.trust_env = False
            result = review(args.snapshot_dir, get_page=lambda key, deadline: fetch_page(session, key, deadline))
    result["mode"] = "saved_pages" if args.saved_pages else "live"
    archive_output.atomic_write_text(args.output_dir / "official-review.json", json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    archive_output.atomic_write_text(args.output_dir / "index.html", render_report(result))
    print(f"Completed {len(result['page_attempts'])} page attempts and {len(result['results'])} reviews.")


if __name__ == "__main__":
    main()
