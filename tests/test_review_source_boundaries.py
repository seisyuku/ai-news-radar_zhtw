"""Pre-push regressions for feed validity, unknown counts and bounded reads."""

from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
import sys
from threading import Barrier, Event
from types import SimpleNamespace

import pytest

from scripts import update_news as news
from tests.test_signal_integration import NOW as GENERATION_NOW, generation, read


NOW = datetime(2026, 10, 3, 0, tzinfo=timezone.utc)
EMPTY = b'<rss version="2.0"><channel><title>Empty</title></channel></rss>'
GOOD = b'<rss version="2.0"><channel><title>Good</title><item><title>AI launch</title><link>https://example.test/news</link><pubDate>Fri, 02 Oct 2026 12:00:00 GMT</pubDate></item></channel></rss>'


@pytest.mark.parametrize("fallback", [False, True])
@pytest.mark.parametrize("invalid", [b'<html><body>Not a feed</body></html>', b'<rss>', b'<rss version="2.0"><channel><item><title>No link or date</title></item></channel></rss>'])
def test_opml_invalid_peer_fails_but_valid_empty_and_news_survive(tmp_path, monkeypatch, fallback, invalid):
    if fallback:
        monkeypatch.setattr(news, "feedparser", None)
    feeds = [{"title": name, "xml_url": f"https://example.test/{name}", "html_url": ""}
             for name in ("invalid", "empty", "good")]
    monkeypatch.setattr(news, "parse_opml_subscriptions", lambda _: feeds)
    bodies = {"invalid": invalid, "empty": EMPTY, "good": GOOD}
    monkeypatch.setattr(news.requests, "get", lambda url, **_: SimpleNamespace(
        content=bodies[url.rsplit('/', 1)[-1]], raise_for_status=lambda: None))
    items, summary, statuses = news.fetch_opml_rss(NOW, tmp_path / "input.opml")
    by_name = {row["feed_title"]: row for row in statuses}
    assert by_name["invalid"]["ok"] is False
    assert by_name["empty"]["ok"] is True and by_name["empty"]["item_count"] == 0
    assert by_name["good"]["ok"] is True and len(items) == 1
    assert summary["partial_failures"] == 1 and summary["ok"] is True
    # Inspect a temporary health artifact, never the checked-in snapshot.
    output = tmp_path / "source-status.json"
    output.write_text(json.dumps({"sites": [summary], "feeds": statuses}))
    assert json.loads(output.read_text())["sites"][0]["failed_feed_count"] == 1


@pytest.mark.parametrize("reverse", [False, True])
def test_opml_duplicate_id_follows_subscription_order_across_rounds(generation, monkeypatch, reverse):
    output, *_ = generation
    opml = output.parent / "same-name.opml"
    opml.write_text(
        '<opml version="2.0"><body>'
        '<outline text="Fixture" xmlUrl="https://example.test/b"/>'
        '<outline text="Fixture" xmlUrl="https://example.test/a"/>'
        '</body></opml>',
        encoding="utf-8",
    )
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--rss-opml", str(opml)])
    # On the old path, present completions in either order. The barrier
    # independently verifies that both requests still start concurrently.
    monkeypatch.setattr(news, "as_completed",
                        lambda futures: reversed(futures) if reverse else iter(futures), raising=False)
    title = "Cedar AI releases an inference model for developers"
    address = "https://the-decoder.com/s02-fixture-inference/"
    canonical_address = news.normalize_url(address)
    published = format_datetime(GENERATION_NOW - timedelta(minutes=10))
    item_id = news.make_item_id("opmlrss", "Fixture", title, canonical_address)
    first, second = ("a", "b") if reverse else ("b", "a")

    class ControlledExecutor(news.ThreadPoolExecutor):
        def submit(self, fn, feed):
            future = super().submit(fn, feed)
            edition = feed["xml_url"].rsplit("/", 1)[-1]

            def finished(_):
                completions.append(edition)
                if edition == first:
                    first_completed.set()

            future.add_done_callback(finished)
            return future

    monkeypatch.setattr(news, "ThreadPoolExecutor", ControlledExecutor)

    for round_number in (1, 2):
        rendezvous = Barrier(2, timeout=5)
        first_completed = Event()
        completions = []

        def get(url, **_):
            edition = url.rsplit("/", 1)[-1]
            rendezvous.wait()
            if edition == second and not first_completed.wait(timeout=5):
                pytest.fail("the leading OPML request did not finish")
            body = (f'<rss version="2.0"><channel><title>Fixture</title><item>'
                    f'<title>{title}</title><link>{address}</link><pubDate>{published}</pubDate>'
                    f'<description>Edition {edition} round {round_number}</description>'
                    '</item></channel></rss>')
            return SimpleNamespace(content=body.encode(), raise_for_status=lambda: None)

        monkeypatch.setattr(news.requests, "get", get)
        now = GENERATION_NOW + timedelta(minutes=30 * (round_number - 1))
        monkeypatch.setattr(news, "utc_now", lambda: now)
        assert news.main() == 0
        assert completions == [first, second]
        row, = [r for r in read(output, "archive.json")["items"] if r["url"] == canonical_address]
        assert row["id"] == item_id
        assert row["summary"] == f"Edition a round {round_number}"
        assert row["first_seen_at"] == news.iso(GENERATION_NOW)
        assert row["last_seen_at"] == news.iso(now)
        expected_history = ["Edition b round 1"]
        if round_number == 2:
            expected_history.extend(["Edition a round 1", "Edition b round 2"])
        assert [old["summary"] for old in row["article_history"]] == expected_history
        assert read(output / "items", item_id + ".json") == row
        assert row["summary"] in (output.parent / "item" / item_id / "index.html").read_text()
        for filename, key in (("latest-24h.json", "items_ai"), ("latest-24h-all.json", "items_all")):
            card, = [r for r in read(output, filename)[key] if r["id"] == item_id]
            assert card["summary"] == row["summary"]
        health = read(output, "source-status.json")
        opml_health = next(site for site in health["sites"] if site["site_id"] == "opmlrss")
        assert opml_health["ok"] and opml_health["item_count"] == 2 and opml_health["failed_feed_count"] == 0
        assert health["rss_opml"]["failed_feeds"] == []
        assert [feed["feed_url"] for feed in health["rss_opml"]["feeds"]] == [
            "https://example.test/b", "https://example.test/a",
        ]
