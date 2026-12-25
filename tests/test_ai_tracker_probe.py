import json
from datetime import datetime, timezone
from unittest.mock import Mock

import pytest
import requests

from scripts import ai_tracker_probe as probe

NOW = datetime(2026, 12, 25, 9, tzinfo=timezone.utc)
URL = probe.ROOT + "2026-12-24-example"


def item(date="25 Dec 2026 08:00:00 GMT", url=URL):
    return (f"<item><title>Google Gemini 4 API 新計費方式</title><link>{url}</link>"
            f"<pubDate>{date}</pubDate><description>消息來自第三方。</description></item>")


def feed(*entries):
    return ('<rss version="2.0"><channel>' + ''.join(entries) + '</channel></rss>').encode()


def test_full_feed_preserved_time_by_pubdate():
    rows, counts = probe.collect(feed(item("24 Dec 2026 09:00:00 GMT", URL+"-old"),
                                      item(), item(), item("25 Dec 2026 09:00:01 GMT", URL+"-future"),
                                      item("25 Dec 2026 08:00:00", URL+"-naive"),
                                      item(url=URL.replace("zh-tw/", "")),
                                      item(url=URL.replace(".io/", ".io.example/"))), NOW)
    assert counts["rejected"] == {"duplicate": 1, "future": 1, "invalid_fields": 3}
    assert [x["in_24h"] for x in rows] == [True, False]
    assert rows[0]["published_at"] == "2026-12-25T08:00:00Z"
    assert rows[0]["source"] == "AI Tracker"


@pytest.mark.parametrize("content", [b"broken", feed(), feed(item(url="https://x.com/post"))])
def test_unusable_feed_fails(content):
    with pytest.raises(ValueError):
        probe.collect(content, NOW)


def test_snapshot_time_is_independent():
    rows, _ = probe.collect(feed(item(), item("25 Dec 2026 08:50:00 GMT", URL+"-late")), NOW)
    snapshot = dict(generated_at="2026-12-25T08:30:00Z", window_hours=24,
                    items_all_raw=[dict(title=rows[-1]["title"], url="https://example.org/")])
    result = probe.compare(rows, snapshot, NOW)
    assert len(result["comparisons"]) == 1
    assert result["comparisons"][0]["review"][0]["similarity"] == 1
    snapshot["generated_at"] = "2026-12-03T09:00:00Z"
    with pytest.raises(ValueError, match="stale_snapshot"):
        probe.compare(rows, snapshot, NOW)


def test_source_and_comparison_failure_isolation(tmp_path, monkeypatch):
    fetch = Mock(side_effect=[requests.Timeout(), feed(item()), requests.Timeout()])
    monkeypatch.setattr(probe, "download", fetch)
    failed = probe.run(None, tmp_path / "first", NOW)
    assert failed["status"] == "failed" and failed["comparison"] == "skipped"
    second = tmp_path / "second"
    status = probe.run(None, second, NOW)
    assert status["status"] == "ok" and status["comparison"] == "failed"
    assert json.loads((second / "source-status.json").read_text()) == status
    assert (second / "candidate-items.json").exists()
    assert [c.args[1] for c in fetch.call_args_list] == [probe.RSS, probe.RSS, probe.BASELINE]
    with pytest.raises(FileExistsError):
        probe.run(None, second, NOW)


def test_collect_preserves_base_score_and_counts_only_current_supplements():
    def article(slug, title, date="25 Dec 2026 08:00:00 GMT"):
        return item(date, URL + slug).replace("Google Gemini 4 API 新計費方式", title)

    rows, counts = probe.collect(feed(
        item(), article("-model", "Hy4.1 Flash 現已可在 OpenCode 免費使用"),
        article("-glasses", "荷蘭法院禁止在荷蘭銷售 Meta 相機眼鏡"),
        article("-older", "Seed ASR 語音轉文字排名第一", "23 Dec 2026 08:00:00 GMT"),
    ), NOW)
    assert (counts["in_24h"], counts["ai_in_24h"], counts["supplemental_in_24h"]) == (3, 2, 1)
    model = next(row for row in rows if row["url"].endswith("-model"))
    assert model["ai_related"] and not model["base_relevance"]["is_ai_related"]
    assert model["supplemental_topic"] == "model_access"
    assert not next(row for row in rows if row["url"].endswith("-glasses"))["ai_related"]
