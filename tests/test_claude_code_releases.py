"""Official release collection, article identity, and bounded reader permissions."""

from datetime import datetime, timedelta, timezone
import json

import pytest
from requests import HTTPError

from scripts import brief_events, claude_code_source as source, corroboration, update_news as u
from tests.test_claude_announcements_integration import session as official_session


NOW = datetime(2026, 12, 1, 9, 51, tzinfo=timezone.utc)
PUBLISHED = "2026-11-30T22:30:49Z"
FEATURE = "Added support for stopping one agent without interrupting the rest of its workflow."


def release(tag="v2.1.333", release_id=1, body=f"- {FEATURE}", **fields):
    return {"id": release_id, "tag_name": tag, "html_url": source.RELEASE_URL_PREFIX + tag,
            "draft": False, "prerelease": False, "published_at": PUBLISHED, "body": body, **fields}


class ReleaseResponse:
    def __init__(self, content=b"[]", status_code=200, mime="application/json; charset=utf-8"):
        self.content = content
        self.status_code = status_code
        self.headers = {"Content-Type": mime}
        self.closed = False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise HTTPError("private response text")

    def iter_content(self, size):
        assert size > 0
        yield self.content

    def close(self):
        self.closed = True


def fetch_group(monkeypatch, response, now=NOW):
    session = official_session()
    existing_get = session.get
    calls = []

    def get(url, **kwargs):
        if url == source.API_URL:
            calls.append(url)
            assert kwargs["stream"] is True and kwargs["allow_redirects"] is False
            return response
        return existing_get(url, **kwargs)

    monkeypatch.setattr(u, "OFFICIAL_AI_FEEDS", ())
    monkeypatch.setattr(session, "get", get)
    items, details = u.fetch_official_ai_updates_with_status(session, now)
    assert calls == [source.API_URL] and response.closed
    child = next(row for row in details["subsources"] if row["source_id"] == source.SOURCE_ID)
    return items, details, child


def test_releases_keep_material_stable_versions_and_original_dates():
    routine = release("v2.1.334", 2, "- Fixed a typo in agent settings.\n- Added a footer showing workflow status.")
    major_fix = release("v2.1.335", 3, "- Fixed data loss when resuming a session.")
    preview = release("v2.1.336-preview.1", 4, prerelease=True)
    draft = release("v2.1.337", 5, draft=True)
    historical = release("v2.1.321", 6)
    historical["published_at"] = "2026-11-20T00:00:00Z"
    future = release("v2.1.338", 7)
    future["published_at"] = "2026-12-03T00:00:00Z"
    stable = release(body=f"## Changes\n- {FEATURE}\n- {FEATURE}\n```md\n- Removed sandbox permissions\n```\n- Fixed a typo.")

    rows = source.parse_releases(json.dumps([stable, routine, major_fix, preview, draft, historical, future, stable]).encode(), NOW)
    assert [row["title"] for row in rows] == ["Claude Code v2.1.333", "Claude Code v2.1.335"]
    assert rows[0]["summary"] == FEATURE
    assert rows[0]["published_at"].isoformat() == "2026-11-30T22:30:49+00:00"
    assert source.parse_releases(b"[]", NOW) == []
    mixed_notes = (f"- {FEATURE}\n- Added approvals to workflows.\n- Added MCP support in agents.\n"
                   "- Fixed data loss when resuming a session.")
    assert source.release_summary(mixed_notes).startswith("Fixed data loss when resuming a session.")


@pytest.mark.parametrize("fields", [
    {"id": True}, {"published_at": "2026-11-30"}, {"published_at": None},
    {"prerelease": "false"}, {"html_url": "https://github.com/other/claude-code/releases/tag/v2.1.333"},
    {"html_url": source.RELEASE_URL_PREFIX + "v2.1.333/other"},
    {"html_url": source.RELEASE_URL_PREFIX + "v2.1.332"},
])
def test_releases_reject_invalid_publication_metadata(fields):
    row = {**release(), **fields}
    with pytest.raises(ValueError):
        source.parse_releases(json.dumps([row]).encode(), NOW)


def test_normal_collection_keeps_article_id_and_uses_anthropic_general_scope(monkeypatch):
    first = release()
    second = release(body=f"- {FEATURE}\n- Added support for approvals in team workflows.",
                     updated_at="2026-12-01T10:20:00Z")
    archive = {}
    for content, now in [(first, NOW), (second, NOW + timedelta(hours=1))]:
        items, details, child = fetch_group(monkeypatch, ReleaseResponse(json.dumps([content]).encode()), now)
        assert details["ok"] and not details["degraded"]
        assert child["ok"] and child["item_count"] == 1
        u.merge_raw_items_into_archive(archive, items, now)
    rows = [row for row in archive.values() if row["ingress"].get("source_id") == source.SOURCE_ID]
    assert len(rows) == 1 and rows[0]["published_at"] == PUBLISHED
    assert "approvals" in rows[0]["summary"]
    row = u.add_reader_source_policy_fields(rows[0])
    policy = row["source_policy"]
    assert row["publisher"]["publisher_id"] == "anthropic"
    assert policy["scope_id"] == "anthropic_claude_code_releases" and policy["source_tier_rank"] == 0
    assert policy["allow_general"] and not policy["allow_featured"] and not policy["allow_radar"]
    peer = {"site_id": "official_ai", "source": "Anthropic News", "url": "https://www.anthropic.com/news/example"}
    assert corroboration.count([row, peer]) == 1
    assert u.add_reader_source_policy_fields(peer)["source_policy"]["allow_featured"]
    for url in (source.RELEASE_URL_PREFIX + "v2.1.333-preview", source.RELEASE_URL_PREFIX + "v2.1.333/other",
                "https://github.com/anthropics/claude-code/issues/12"):
        assert corroboration.identity({**row, "url": url})[0] is None


@pytest.mark.parametrize("response,error", [
    (lambda: ReleaseResponse(status_code=429), "fetch_failed"),
    (lambda: ReleaseResponse(status_code=302), "invalid_source"),
    (lambda: ReleaseResponse(mime="text/html"), "invalid_source"),
    (lambda: ReleaseResponse(content=b"{invalid"), "invalid_source"),
    (lambda: ReleaseResponse(content=b"x" * (source.MAX_BYTES + 1)), "invalid_source"),
    (lambda: ReleaseResponse(), None),
])
def test_release_health_and_failures_do_not_suppress_other_official_feeds(monkeypatch, response, error):
    items, group, child = fetch_group(monkeypatch, response())
    assert any(item.source == "Anthropic News" for item in items)
    assert group["ok"] and group["degraded"] == (error is not None)
    assert child["error"] == error and child["item_count"] == 0
    assert "private response text" not in json.dumps(group)


def test_normal_session_does_not_retry_release_rate_limits():
    with u.create_session() as session:
        assert session.get_adapter(source.API_URL).max_retries.total == 0
        assert session.get_adapter("https://api.github.com/repos/other/project/releases").max_retries.total == 3


def test_two_material_releases_in_one_window_stay_distinct(monkeypatch):
    response = ReleaseResponse(json.dumps([release(), release("v2.1.334", 2)]).encode())
    items, _, child = fetch_group(monkeypatch, response)
    assert child["item_count"] == 2
    archive = {}
    u.merge_raw_items_into_archive(archive, items, NOW)
    rows = [u.add_ai_relevance_fields(row) for row in archive.values()
            if row["ingress"]["source_id"] == source.SOURCE_ID]
    assert len(u.suppress_near_duplicate_items(rows)) == 2
    stories = u.merge_story_items(rows, NOW, 24)
    assert len(stories) == 2
    projected = u.build_brief_event_payloads(stories, rows, brief_events.StateInput("missing"), NOW, 24,
                                            archive_meta=brief_events.ArchiveMeta("valid", u.iso(NOW)))
    assert len(projected.projection["events"]) == 2


def test_slow_release_body_stops_without_delaying_other_feeds(monkeypatch):
    ticks = iter((100, 117))
    monkeypatch.setattr(source, "monotonic", lambda: next(ticks))
    _, group, child = fetch_group(monkeypatch, ReleaseResponse())
    assert group["ok"] and group["degraded"] and child["error"] == "fetch_failed"
