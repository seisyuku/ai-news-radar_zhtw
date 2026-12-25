from email.utils import format_datetime

from scripts import ai_tracker_source as tracker, update_news as u
from tests.test_group_source_status import Session, rss
from tests.test_signal_integration import generation, read, NOW


def xml():
    def entry(title, slug):
        return (f"<item><title>{title}</title><link>{tracker.ROOT}2026-12-24-{slug}</link>"
                f"<pubDate>{format_datetime(NOW)}</pubDate><description>平台宣布使用條件。</description></item>")
    good = entry("Hy4.1 Flash 現已可在 OpenCode 免費使用", "free")
    other = entry("荷蘭法院禁止在荷蘭銷售 Meta 相機眼鏡", "glasses")
    return (f'<rss version="2.0"><channel>{other}{good}{good}</channel></rss>').encode()


def test_tracker_failure_and_rollback_leave_peer_healthy(monkeypatch):
    peer = {"source_id": "peer", "xml_url": "https://example.org/rss", "title": "Peer"}
    monkeypatch.setattr(u, "CURATED_AI_MEDIA_FEEDS", (tracker.FEED, peer))
    session = Session({peer["xml_url"]: rss(format_datetime(NOW)), tracker.RSS: b"broken"})
    items, status = u.fetch_curated_ai_media_with_status(session, NOW)
    assert len(items) == 1 and status["ok"] and status["degraded"]
    monkeypatch.setattr(tracker, "ENABLED", False)
    items, status = u.fetch_curated_ai_media_with_status(session, NOW)
    assert len(items) == 1 and not status["degraded"] and len(status["subsources"]) == 1


def test_tracker_generator_and_rollback(generation, monkeypatch):
    output = generation[0]
    monkeypatch.setattr(u, "CURATED_AI_MEDIA_FEEDS", (tracker.FEED,))
    original = u.collect_all

    def collect(session, now):
        items, status = u.fetch_curated_ai_media_with_status(Session({tracker.RSS: xml()}), now)
        assert len(items) == 1 and items[0].url.endswith("-free")
        statuses = original(session, now)[1]
        statuses[1].update(status, item_count=1)
        return items, statuses

    monkeypatch.setattr(u, "collect_all", collect)
    assert u.main() == 0
    rows = read(output, "latest-24h.json")["items"]
    row, = [r for r in rows if tracker.is_tracker(r)]
    assert row["ai_relevance_reason"] == "article_model_access"
    assert row["source_policy"]["scope_id"] == "ai_tracker"
    assert row["source_tier_rank"] == 6 and row["source_policy"]["allow_general"]
    assert not row["source_policy"]["allow_featured"] and not row["source_policy"]["allow_radar"]
    assert u.corroboration.identity(row)[0] is None
    assert read(output, "stories-merged.json")["publisher_governance"]["status"] == "ready"
    monkeypatch.setattr(u, "collect_all", original)
    monkeypatch.setattr(tracker, "ENABLED", False)
    assert u.main() == 0
    assert any(map(tracker.is_tracker, read(output, "archive.json")["items"]))
    assert not any(map(tracker.is_tracker, read(output, "latest-24h-all.json")["items_all_raw"]))
    assert [r["id"] for r in read(output, "latest-24h.json")["items"]] == [
        r["id"] for r in rows if not tracker.is_tracker(r)]
