from datetime import date, datetime, timezone
import json
import subprocess
import sys
from unittest.mock import Mock

from bs4 import BeautifulSoup
import pytest
import requests

from scripts import review_official_material as review


SNAPSHOT_AT = "2026-11-25T00:00:00+00:00"
AWS, CHANGELOG, DEPRECATIONS, UNKNOWN, OUT_OF_WINDOW = (character * 40 for character in "abcde")
EVENT = "be1_" + "1" * 24
AWS_CLAUSE = (
    "If Licensee or any of its affiliates operates a Model as a Service business, and the aggregate gross "
    "revenue of Licensee and its affiliates exceeds US$20,000,000 during any consecutive 12 month period, "
    "Licensee must enter into a separate written agreement with Amazon before offering the Model."
)
AWS_HTML = f"<main><h1>Amazon Ergo Open-Weights License</h1><p>{AWS_CLAUSE}</p></main>"
ENTRY = (
    "### Nov 24\n\nFeature · Model: gpt-6.2-sol-healthcare · API: v1/responses\n\n"
    "Released the healthcare configuration.\n\n"
)
LOG = "# Changelog\n\n## November, 2026\n\n" + ENTRY
CUTOFF = (
    "We previously announced January 6, 2027, as the cutoff for creating new self-serve fine-tuning jobs. "
    "We’re moving that cutoff up to **December 15, 2026**."
)
DEPRECATION_DOC = "# Deprecations\n\n## Update to OpenAI’s self-serve fine-tuning\n\n" + CUTOFF


@pytest.fixture
def snapshot(tmp_path):
    topics = [
        (AWS, "Amazon Ergo license <script>1</script>", "license_threshold"),
        (CHANGELOG, "OpenAI gpt-6.2-sol-healthcare release", None),
        (DEPRECATIONS, "OpenAI self-serve fine-tuning cutoff", None),
        (UNKNOWN, "OpenAI releases a new v1/responses feature", None),
        (OUT_OF_WINDOW, "Amazon Ergo license", "license_threshold"),
    ]
    leads = [{"article_id": identifier, "lead_kind": kind, "publisher_links": ["http://127.0.0.1:1/"]}
             for identifier, _, kind in topics]
    values = {
        "archive": {"items": [{"id": identifier, "title": title, "url": "https://example.test/original"}
                              for identifier, title, _ in topics]},
        "source-status": {"news_quality": {"generated_at": SNAPSHOT_AT, "review_leads": leads,
                                         "articles": [{"article_id": identifier, "in_window": identifier != OUT_OF_WINDOW}
                                                      for identifier, _, _ in topics]}},
        "stories-merged": {
            "brief_events": {"generated_at": SNAPSHOT_AT, "status": "ready", "generation_id": "brief",
                             "state_revision": "state", "events": [{"brief_event_id": EVENT, "active_phase_id": "phase",
                                                                   "member_article_ids": [AWS]}]},
            "publisher_governance": {"generated_at": SNAPSHOT_AT, "status": "ready", "generation_id": "gov",
                                     "brief_generation_id": "brief", "brief_state_revision": "state",
                                     "registry_revision": "registry"},
        },
    }
    for name, data in values.items():
        (tmp_path / f"{name}.json").write_text(json.dumps({"generated_at": SNAPSHOT_AT, **data}), encoding="utf-8")
    return tmp_path


def test_round_budget_cache_and_original_binding(snapshot):
    path = snapshot / "source-status.json"
    source = json.loads(path.read_text())
    source["news_quality"]["review_leads"].append(source["news_quality"]["review_leads"][0])
    path.write_text(json.dumps(source))
    before = {path.name: path.read_bytes() for path in snapshot.iterdir()}
    pages = {"aws_license": AWS_HTML.encode(), "openai_changelog": LOG.encode()}
    fetch = Mock(side_effect=lambda key, _deadline: pages[key])
    now = datetime(2026, 12, 2, tzinfo=timezone.utc)

    report = review.review(snapshot, get_page=fetch, now=now)

    assert report["page_attempts"] == ["aws_license", "openai_changelog"]
    assert [call.args[0] for call in fetch.call_args_list] == report["page_attempts"]
    assert [row["status"] for row in report["results"]] == [
        "matched", "matched", "page_budget_exhausted", "unapproved_subject", "matched",
    ]
    assert report["brief_generation_id"] == "brief"
    assert report["registry_revision"] == "registry"
    first = report["results"][0]
    assert first["events"] == [{"event_id": EVENT, "phase_id": "phase"}]
    assert first["material"]["value"]["comparison"] == "greater_than"
    assert first["material"]["value"]["amount"] == 20_000_000
    assert first["material"]["value"]["consecutive_months"] == 12
    assert first["material"]["value"]["revenue_basis"] == "licensee_and_affiliates_gross_revenue"
    assert first["material"]["checked_at"] == now.isoformat()
    assert report["results"][1]["material"]["value"]["subjects"] == ["gpt-6.2-sol-healthcare"]
    assert {path.name: path.read_bytes() for path in snapshot.iterdir()} == before
    page = BeautifulSoup(review.render_report(report), "html.parser")
    assert page.find("script") is None
    assert page.find("article", id=f"event-{EVENT}").find("h2").text.endswith("<script>1</script>")
    assert len(page.find_all(id=f"event-{EVENT}")) == 1
    assert [a["href"] for a in page.find("article", id=f"event-{EVENT}").find_all("a")] == [
        "https://example.test/original", review.AWS_LICENSE,
    ]


@pytest.mark.parametrize("error", [requests.HTTPError("429"), requests.Timeout(), ValueError("invalid MIME")])
def test_fetch_failure_uses_budget_and_never_retries_same_page(snapshot, error):
    path = snapshot / "source-status.json"
    source = json.loads(path.read_text())
    leads = source["news_quality"]["review_leads"]
    leads.insert(1, leads[0])
    path.write_text(json.dumps(source))
    fetch = Mock(side_effect=error)
    report = review.review(snapshot, get_page=fetch)
    assert [call.args[0] for call in fetch.call_args_list] == ["aws_license", "openai_changelog"]
    assert [row["status"] for row in report["results"]] == [
        "official_page_unavailable", "official_page_unavailable", "official_page_unavailable",
        "page_budget_exhausted", "unapproved_subject",
    ]
    assert "沒有找到" in review.render_report(report)


def test_deadline_stops_later_attempts(snapshot, monkeypatch):
    monkeypatch.setattr(review, "monotonic", Mock(side_effect=[0, 0, 15, 15, 15]))
    fetch = Mock(return_value=AWS_HTML.encode())
    report = review.review(snapshot, get_page=fetch)
    assert fetch.call_count == 1
    assert [row["status"] for row in report["results"][:3]] == [
        "official_page_unavailable", "round_time_exhausted", "round_time_exhausted",
    ]


@pytest.mark.parametrize("field,value", [("generated_at", "2026-11-24T01:00:00+00:00"),
                                          ("brief_generation_id", "other"), ("brief_state_revision", "other"),
                                          ("status", "degraded")])
def test_mismatched_or_unready_governance_never_fetches(snapshot, field, value):
    path = snapshot / "stories-merged.json"
    stories = json.loads(path.read_text())
    stories["publisher_governance"][field] = value
    path.write_text(json.dumps(stories))
    fetch = Mock()
    with pytest.raises(ValueError, match="event_governance_"):
        review.review(snapshot, get_page=fetch)
    fetch.assert_not_called()


def test_deprecation_requires_the_prose_and_exact_creation_scope():
    subjects = ("self-serve fine-tuning",)
    parse = lambda text: review.openai_notice("openai_deprecations", text, subjects, date(2026, 12, 2))
    result = parse(DEPRECATION_DOC)
    assert result["field"] == "fine_tuning_creation_cutoff"
    assert result["value"] == {"previous_date": "2027-01-06", "scheduled_date": "2026-12-15"}
    heading = DEPRECATION_DOC.removesuffix(CUTOFF)
    assert parse(heading + f"  | {CUTOFF} |") is None
    assert parse(heading + f"```text\n{CUTOFF}\n```") is None
    assert parse(DEPRECATION_DOC.replace("creating new", "running existing")) is None


@pytest.mark.parametrize("subjects, cutoff, log", [
    (("gpt-6.2-sol",), date(2026, 11, 25), LOG),
    (("v1/responses",), date(2026, 11, 25), LOG),
    (("gpt-6.2-sol-healthcare",), date(2026, 11, 23), LOG),
    (("gpt-6.2-sol-healthcare",), date(2026, 12, 2), LOG),
    (("gpt-6.2-sol-healthcare",), date(2026, 11, 25), LOG + ENTRY.replace("Released", "Changed")),
    (("gpt-6.2-sol-healthcare",), date(2026, 11, 25), LOG.removesuffix(ENTRY) + f"```md\n{ENTRY}```"),
])
def test_changelog_leaves_generic_stale_future_or_ambiguous_notices_unmatched(subjects, cutoff, log):
    assert review.openai_notice("openai_changelog", log, subjects, cutoff) is None


@pytest.mark.parametrize("body", [f"<table><tr><td><p>{AWS_CLAUSE}</p></td></tr></table>",
                                 f"<p>{AWS_CLAUSE.replace('aggregate gross', 'yearly net')}</p>",
                                 f"<p>{AWS_CLAUSE.replace('before offering', 'after offering')}</p>"])
def test_license_rejects_unsupported_format_or_changed_qualifiers(body):
    assert review.aws_license(f"<main><h1>Amazon Ergo Open-Weights License</h1>{body}</main>") is None


@pytest.mark.parametrize("status, url, mime, content, reason", [
    (302, review.AWS_LICENSE, "text/html", b"", "invalid_official_response"),
    (200, "http://127.0.0.1/", "text/html", b"", "invalid_official_response"),
    (200, review.AWS_LICENSE, "application/pdf", b"", "unexpected_official_format"),
    (200, review.AWS_LICENSE, "text/html", b" " * (review.MAX_BYTES + 1), "official_page_too_large"),
])
def test_http_boundary(status, url, mime, content, reason):
    response = Mock(status_code=status, url=url, headers={"Content-Type": mime})
    response.iter_content.return_value = [content]
    session = Mock()
    session.get.return_value.__enter__ = Mock(return_value=response)
    session.get.return_value.__exit__ = Mock(return_value=False)
    with pytest.raises(ValueError, match=reason):
        review.fetch_page(session, "aws_license", review.monotonic() + 12)
    assert session.get.call_args.args == (review.AWS_LICENSE,)
    assert session.get.call_args.kwargs["allow_redirects"] is False


def test_cli_saved_pages_isolated_from_normal_outputs(snapshot):
    pages = snapshot / "pages"
    pages.mkdir()
    (pages / "aws_license.html").write_text(AWS_HTML)
    (pages / "openai_changelog.md").write_text(LOG)
    out = snapshot / "preview"
    subprocess.run([sys.executable, review.__file__, "--snapshot-dir", str(snapshot), "--saved-pages", str(pages),
                    "--output-dir", str(out)], check=True)
    report = json.loads((out / "official-review.json").read_text())
    assert report["mode"] == "saved_pages"
    assert report["results"][0]["status"] == "matched"
    assert {path.name for path in out.iterdir()} == {"official-review.json", "index.html"}
