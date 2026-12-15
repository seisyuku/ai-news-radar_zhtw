"""Offline regression for 9edab3cafc1c, including stale page-wide history."""
from datetime import timedelta

from scripts import brief_events as b, update_news as u

NOW = b.parse("2026-12-14T23:05:34.158397Z")
PAGE = "https://developers.openai.com/codex/changelog"
CHAT = "Chat and Work are now in one place"
SKY = "Skydive in the ChatGPT desktop app for Mac"
IDS = {"61efa2950d855e3bdc7abcce33ae929fbec07c18", "2b888eba37149995506846392b5fa23e0076d267"}


def entries(*titles):
    html = "".join(f'<li id="post-{i}"><time datetime="2026-12-14"></time><h3>{title}</h3></li>'
                   for i, title in enumerate(titles))
    return u.parse_openai_codex_changelog_items(html, NOW)


def records(*titles):
    archive = {}
    raw = entries(*titles)
    u.merge_raw_items_into_archive(archive, raw, NOW)
    assert u.merge_raw_items_into_archive(archive, raw, NOW) == set(archive)
    return list(archive.values())


def project(rows, history, previous=None):
    stories = u.merge_story_items(rows, NOW, 24)
    return u.build_brief_event_payloads(
        stories, history, b.StateInput("valid", previous) if previous else b.StateInput("missing"),
        NOW, 24, archive_meta=b.ArchiveMeta("valid", b.stamp(NOW)))


def test_fixed_story_and_reader_pools():
    rows = records(CHAT, SKY)
    assert {r["url"] for r in rows} == {PAGE}
    for random_pick in (True, False):
        pool = u.dedupe_items_by_title_url(rows + rows, random_pick=random_pick)
        assert {r["id"] for r in pool} == IDS
    stories = u.merge_story_items(rows, NOW, 24)
    assert {s["story_id"] for s in stories} == {u.story_id_for_item(r) for r in rows}
    assert len(stories) == 2
    assert all(s["source_count"] == 1 for s in stories)


def test_legacy_expired_page_state_and_replay():
    rows = records(CHAT, SKY)
    old = dict(rows[0], id="aug", title="Codex CLI 0.99", published_at="2026-08-19T00:00:00Z",
               first_seen_at="2026-08-19T01:00:00Z")
    # A generic source recreates the legacy URL-only event and matching last_reported_at.
    legacy = [dict(r, source="Legacy", site_id="legacy") for r in [old, *rows]]
    prior = project(legacy[1:], legacy)
    event, = prior.projection["events"]
    assert event["eligibility_reason"] == "expired"
    state = prior.next_state
    previous_ids = None
    for _ in range(2):
        result = project(rows, [old, *rows], state)
        events = result.projection["events"]
        assert len(events) == 2
        assert all(e["eligible"] and e["effective_at"] == rows[0]["published_at"] for e in events)
        assert {tuple(e["member_article_ids"]) for e in events} == {(i,) for i in IDS}
        ids = {e["brief_event_id"] for e in events}
        assert event["brief_event_id"] not in ids
        assert b.validate_state(result.next_state)
        if previous_ids is not None:
            assert ids == previous_ids
        previous_ids = ids
        state = result.next_state


def test_title_bridge_cannot_join_two_entries():
    title = "OpenAI launches major new Codex desktop features for Mac developers"
    a, c = records(title, title + "!")
    external = dict(a, id="press", site_id="press", source="Press", url="https://example.org/report")
    assert len(u.suppress_near_duplicate_items([a, c])) == 2
    for rows in ([external, a, c], [a, external, c], [c, a, external]):
        stories = u.merge_story_items(rows, NOW, 24)
        assert sorted(s["source_count"] for s in stories) == [1, 2]
        assert all(len({r["id"] for r in s["sources"]} & {a["id"], c["id"]}) == 1 for s in stories)


def test_reused_title_across_days():
    raw, = entries(CHAT)
    archive = {}
    u.merge_raw_items_into_archive(archive, [raw], NOW)
    raw.published_at += timedelta(days=1)
    for _ in range(2):
        u.merge_raw_items_into_archive(archive, [raw], NOW + timedelta(days=1))
    assert len(archive) == 2
    assert len(u.dedupe_items_by_title_url(list(archive.values()))) == 2


def test_ordinary_fragments_and_tracking_still_merge():
    a, c = records(CHAT, SKY)
    rows = [dict(r, source="Press", url="https://example.org/article" + suffix)
            for r, suffix in zip((a, c), ("#intro", "?utm_source=feed#end"))]
    assert len(u.merge_story_items(rows, NOW, 24)) == 1
    assert len(project(rows, rows).projection["events"]) == 1


def test_same_day_siblings_are_stable_if_feed_order_changes():
    raw = entries(CHAT, CHAT)
    archive = {}
    ids = u.merge_raw_items_into_archive(archive, raw, NOW)
    assert len(ids) == 2
    assert u.merge_raw_items_into_archive(archive, raw[::-1], NOW) == ids
    rows = u.dedupe_items_by_title_url(list(archive.values()))
    assert len(rows) == len(project(rows, rows).projection["events"]) == 2


def test_missing_fragment_does_not_restore_page_identity():
    raw = entries(CHAT, SKY)
    for item in raw:
        item.url = PAGE
    archive = {}
    assert u.merge_raw_items_into_archive(archive, raw, NOW) == IDS
    assert len(u.merge_story_items(list(archive.values()), NOW, 24)) == 2


def test_single_strong_claim_does_not_absorb_other_entry_by_url():
    rows = records("PHP vulnerability CVE-2026-12345", CHAT)
    assert b.extract_claim(rows[0], NOW).strength == "strong"
    assert len(project(rows, rows).projection["events"]) == 2
