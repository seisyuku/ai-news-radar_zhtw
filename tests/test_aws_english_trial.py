from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
import json
import sys
from xml.sax.saxutils import escape

import pytest
import requests

from scripts import aws_english_trial as trial, update_news as u
from tests.js_bridge import extract_declarations, run_js
from tests.test_signal_integration import NOW, article, browser_result, generation, read


def url(slug):
    return f"https://aws.amazon.com/about-aws/whats-new/2026/12/{slug}/"


def feed_document(items):
    entries = [f"<item><title>{escape(title)}</title><link>{escape(link)}</link>"
               f"<pubDate>{format_datetime(published)}</pubDate>"
               f"<description>{escape(summary)}</description></item>"
               for title, link, published, summary in items]
    return ("<rss version='2.0'><channel><title>AWS</title>" + "".join(entries) + "</channel></rss>").encode()


@pytest.mark.parametrize("result", ["success", "redirect", "timeout", "chinese"])
def test_one_direct_english_request_and_scoped_feed(monkeypatch, result):
    recent = NOW - timedelta(minutes=10)
    title = "Amazon Bedrock adds a model for real-time speech"
    latest = (title, url("speech"), recent, "A new speech model is generally available.")
    items = [latest, latest, ("Amazon EBS adds larger volumes", url("volumes"), recent, "Storage."),
             (title, url("old"), NOW - timedelta(hours=24), "Expired."),
             (title, url("future"), NOW + timedelta(minutes=1), "Undated for this run."),
             (title, "https://aws.amazon.com/cn/about-aws/whats-new/2026/12/speech/", recent, "Chinese route."),
             (title, "https://not-aws.example/bedrock", recent, "External.")]
    calls = []

    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, address, **kwargs):
            assert self.trust_env is False
            calls.append((address, kwargs))
            if result == "timeout":
                raise requests.Timeout()
            response = requests.Response()
            response.status_code = 302 if result == "redirect" else 200
            response.headers["Content-Type"] = "application/rss+xml"
            response._content = feed_document([items[-2]] if result == "chinese" else items)
            response._content_consumed = True
            return response

    monkeypatch.setattr(u.requests, "Session", Session)
    if result == "success":
        got, = u.fetch_aws_english_trial(NOW)
        assert (got.title, got.url) == latest[:2]
        assert got.meta["summary"] == latest[3]
    else:
        error = {"redirect": requests.HTTPError, "timeout": requests.Timeout, "chinese": ValueError}[result]
        with pytest.raises(error):
            u.fetch_aws_english_trial(NOW)
    (address, kwargs), = calls
    assert address == trial.FEED_URL
    assert kwargs["headers"]["Accept-Language"].startswith("en-US")
    assert kwargs["allow_redirects"] is False


def test_trial_expiration_uses_taipei_midnight():
    until = date(2026, 12, 11)
    boundary = datetime(2026, 12, 10, 16, tzinfo=timezone.utc)
    assert trial.enabled(until, boundary - timedelta(seconds=1))
    assert not trial.enabled(until, boundary)
    assert not trial.enabled(None, boundary - timedelta(seconds=1))


def test_localized_announcement_match_uses_exact_aws_path():
    candidate = {"url": url("example")}
    assert trial.overlaps(candidate, {"url": url("example").replace(".com/", ".com/cn/")}, NOW, NOW)
    assert not trial.overlaps(candidate, {"url": url("example").replace(".com/", ".com.evil.test/cn/")}, NOW, NOW)


def test_trial_enters_only_general_and_references_existing_cards(generation, monkeypatch):
    output, *_ = generation
    original = read(output, "archive.json")
    daybreak_url = url("openai-daybreak-red-6-cyber-blue-6-sol-luna-on-amazon-bedrock")
    factories_url = url("ai-factories-frontiermodels-on-premises")
    managed_url = url("claude-managed-agents-amazon-bedrock-preview")
    same_url = url("bedrock-existing-model")
    mark = NOW - timedelta(minutes=10)
    excerpts = [
        ("d" * 40, "Sam Altman 現身！AWS 與 OpenAI 擴大合作，引進 GPT-6 Cyber、提供雲端額度",
         "OpenAI 模型在 Bedrock 成長速度居冠，雙方也進一步擴大合作。", "https://www.inside.com.tw/article/reinvent-ai"),
        ("f" * 40, "AWS is making Anthropic Claude available on-premises for the first time",
         "Anthropic is putting Claude in data centers via AWS AI Factories infrastructure.", "https://techcrunch.com/aws-claude"),
    ]
    for row_id, title, summary, address in excerpts:
        original["items"].append(article(
            row_id, url=address, title=title, summary=summary, site_id="curated_media",
            source="Test Publisher", site_name="Synthetic media", last_seen_at=u.iso(NOW),
        ))
    original["items"].append(article(
        "a" * 40, url=same_url, title="Amazon Bedrock now offers Cedar AI for developers",
        summary="Cedar is a new large language model on Amazon Bedrock.", source="AWS News",
        last_seen_at=u.iso(NOW),
    ))

    incoming = [
        ("Daybreak Red: GPT-6 Cyber is now available on Amazon Bedrock", daybreak_url,
         "The Daybreak model is available on Amazon Bedrock for cybersecurity."),
        ("AWS AI Factories now bring Anthropic and OpenAI models to customers' own data centers", factories_url,
         "Organizations can use Claude and OpenAI frontier AI models on their premises."),
        ("Claude Managed Agents for Amazon Bedrock is now available in preview", managed_url,
         "The AI agent service can use tools to execute tasks and manage workflows."),
        ("Amazon Bedrock releases the Cedar AI foundation model for developers", same_url,
         "The generative AI large language model supports tool calling and new AI agents on Amazon Bedrock."),
    ]
    attempts = []
    timeout = False

    def fetch(now):
        attempts.append(now)
        if timeout:
            raise requests.Timeout()
        return [u.RawItem(trial.SITE_ID, "Official AI Updates", trial.SOURCE_NAME, title, address,
                          mark, {"summary": summary}) for title, address, summary in incoming]

    def collect(*args):
        return [], [{"site_id": trial.SITE_ID, "site_name": "Official AI Updates", "ok": True, "item_count": 0,
                     "subsources": [{"source_id": "aws_news", "ok": True, "item_count": 0, "error": None}]}]

    monkeypatch.setattr(u, "fetch_aws_english_trial", fetch)
    monkeypatch.setattr(u, "collect_all", collect)
    outputs = ("latest-24h-all.json", "stories-merged.json", "daily-brief.json", "llm-radar.json", "market-signals.json")

    def run(label, seed, *trial_args):
        target = output / label
        target.mkdir()
        (target / "archive.json").write_text(json.dumps(seed))
        argv = ["update_news.py", "--output-dir", str(target), "--translate-max-new", "0", *trial_args]
        monkeypatch.setattr(sys, "argv", argv)
        assert u.main() == 0
        assert browser_result(target)["ready"]
        return target

    base = run("base", original)
    enabled = run("active", original, "--aws-english-trial")
    assert attempts == [NOW]
    base_items = read(base, "latest-24h.json")["items_ai"]
    active_items = read(enabled, "latest-24h.json")["items_ai"]
    assert [row["id"] for row in active_items if not trial.is_trial(row)] == [row["id"] for row in base_items]
    assert {row["id"]: row["aws_announcement_url"] for row in active_items if "aws_announcement_url" in row} == {
        "d" * 40: daybreak_url, "f" * 40: factories_url,
    }
    assert any(row["id"] == "a" * 40 for row in active_items)
    assert read(enabled, "source-status.json")["aws_english_trial"]["overlaps"] == 3
    added, = [row for row in active_items if trial.is_trial(row)]
    assert added["url"] == managed_url.rstrip("/")
    assert added["publisher"]["publisher_id"] == "amazon"
    assert added["source_policy"]["allow_general"] and not added["source_policy"]["allow_featured"]
    assert not added["source_policy"]["allow_radar"]
    selection = run_js(extract_declarations("isHighPriorityItem") + """
const highPriorityScore = () => 100, itemPriorityScore = () => 100, sourceTierPercent = () => 100;
const pilot = """ + json.dumps(added) + """;
console.log(JSON.stringify([
  isHighPriorityItem(pilot),
  isHighPriorityItem({...pilot, ingress: {...pilot.ingress, source_id: "aws_news"}})
]));
""")
    assert selection == [False, True]
    for name in outputs:
        assert read(enabled, name) == read(base, name), name

    timeout = True
    failed = run("timeout", original, "--aws-english-trial-until", "2026-10-24")
    for name in (*outputs, "latest-24h.json"):
        assert read(failed, name) == read(base, name), name
    official, *_ = read(failed, "source-status.json")["sites"]
    chinese, english = official["subsources"]
    assert official["ok"] and official["degraded"] and chinese["ok"] and english["error"] == "fetch_failed"

    expired = run("expired", read(enabled, "archive.json"), "--aws-english-trial-until", "2026-10-23")
    assert attempts == [NOW, NOW]
    assert not any(trial.is_trial(row) for row in read(expired, "latest-24h.json")["items_ai"])
    assert added["id"] in {row["id"] for row in read(expired, "archive.json")["items"]}
    for name in outputs:
        assert read(expired, name) == read(base, name), name

    # Re-enable with a failed fetch. Eligible archived English records can
    # return to the general view without creating a different article ID.
    reopened = run("reopened", read(expired, "archive.json"), "--aws-english-trial")
    assert attempts == [NOW, NOW, NOW]
    assert read(reopened, "latest-24h.json") == read(enabled, "latest-24h.json")
    for name in outputs:
        assert read(reopened, name) == read(base, name), name

    timeout = False
    recovered = run("recovered", read(reopened, "archive.json"), "--aws-english-trial")
    assert attempts == [NOW, NOW, NOW, NOW]
    assert read(recovered, "latest-24h.json") == read(enabled, "latest-24h.json")
    for name in outputs:
        assert read(recovered, name) == read(base, name), name
