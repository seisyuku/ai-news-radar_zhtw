"""Native intake and cross-refresh checks. No network or credentials."""
from datetime import datetime, timedelta, timezone
from html import escape
import json

import pytest
import requests

from scripts import bnext_source as b, update_news as u

NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)
STAMP = int(NOW.timestamp())
FIRST = b.HOME + "article/101/model-update"


def post(i=101, title="AI 模型發表", when=NOW):
    return dict(id=i, title=title, summary="公開摘要", dateGMT=when.isoformat(),
                link_url=b.HOME + f"article/{i}/model-update")


def home(*rows):
    data = {"fingerprint": {"name": "home-newest"}, "serverMemo": {"data": {"records": rows}}}
    return '<div wire:initial-data="' + escape(json.dumps(data)) + '"></div>'


def rss(*rows):
    items = "".join(f"<item><title>{title} - 數位時代</title>"
                    f"<link>https://news.google.com/rss/articles/{i}</link>"
                    f'<source url="https://{edition}.bnext.com.tw/">數位時代</source>'
                    f"<pubDate>{NOW.isoformat()}</pubDate></item>"
                    for i, (title, edition) in enumerate(rows))
    return f'<rss version="2.0"><channel><title>news</title>{items}</channel></rss>'


class Client:
    def __init__(self, page, google):
        self.pages = {b.HOME: page}
        self.google = google
        self.urls = []

    def get(self, url, **kwargs):
        self.urls.append(url)
        if url.startswith("https://news.google.com/rss"):
            data = self.google
        else:
            assert kwargs["allow_redirects"] is False
            data = self.pages[url]
        r = requests.Response()
        r.status_code = data if type(data) is int else 200
        r._content = str(data).encode()
        r._content_consumed = True
        r.headers["Content-Type"] = "text/html"
        return r


@pytest.fixture(autouse=True)
def routes(monkeypatch):
    monkeypatch.setattr(u, "TW_MEDIA_FEEDS", tuple(
        f for f in u.TW_MEDIA_FEEDS if f["source_id"] in (b.NATIVE, b.GOOGLE)))


def run(client, now=NOW, prior=None):
    previous = {"home_ids": ["101"]} if prior is None else json.loads(json.dumps(prior))
    rows, details = u.fetch_tw_media_with_status(client, now, bnext_previous=previous)
    return rows, details["bnext"], details


def test_main_first_separate_editions_and_cap():
    client = Client(home(post()), rss(("AI 模型發表", "www"), ("AI 新創", "meet"), ("AI 零售", "fc"),
                                    *((f"AI 消息{i}", "www") for i in range(12))))
    rows, state, details = run(client)
    assert len(rows) == 8 and rows[0].url == FIRST
    assert [x["item_count"] for x in details["subsources"]] == [1, 7]
    assert state["google_candidates"] == 15
    trial = state["trial"]
    assert (trial["both"], trial["google_only"], trial["native_only"]) == (1, 12, 0)
    assert trial["editions"] == {"meet": 1, "fc": 1, "other": 0}
    assert "AI 模型" not in json.dumps(state, ensure_ascii=False)
    archive = {}
    u.merge_raw_items_into_archive(archive, [rows[0]], NOW)
    raw = next(iter(archive.values()))
    public = u.add_reader_source_policy_fields(raw)
    assert public["ingress"]["kind"] == "public_adapter"
    assert public["source_policy"]["scope_id"] == "bnext"
    assert public["source_tier_rank"] == 4
    assert u.make_item_id("tw_media", b.NAME, "revised", FIRST + "-new") == raw["id"]
    old = dict(raw, source="數位時代 (Google News)", title="AI 模型發表 - 數位時代",
               url="https://news.google.com/rss/articles/older")
    assert u.dedupe_same_publisher_items([old, raw]) == [raw]


@pytest.mark.parametrize("response", [429, 503, rss()])
def test_six_hours_survive_skips_even_after_failure(response):
    client = Client(home(post()), response)
    _, state, first = run(client)
    assert state["next_google_due"] == STAMP + 21600
    client.urls.clear()
    _, state, skipped = run(client, NOW + timedelta(seconds=21599), state)
    assert client.urls == [b.HOME]
    assert skipped["subsources"][1]["skipped"] and not skipped["degraded"]
    assert state["last_google_attempt"] == STAMP
    _, state, due = run(client, NOW + timedelta(hours=6), state)
    assert len(client.urls) == 3 and not due["subsources"][1].get("skipped")
    assert state["last_google_attempt"] == STAMP + 21600
    assert state["trial"]["bnext_news_failed"] == (2 if isinstance(response, int) else 0)


def test_comparison_freezes_but_supplement_continues():
    client = Client(home(post()), rss())
    _, state, _ = run(client)
    client.google = rss(("AI 模型發表", "www"))
    rows, state, _ = run(client, NOW + timedelta(hours=6), state)
    assert len(rows) == 1 and state["google_added"] == 0
    report = state["trial"]
    assert report["both"] == 1 and report["native_median_seconds"] == 0
    assert report["google_median_seconds"] == 21600
    assert report["native_first"] == 1 and report["parallel_rounds"] == 2
    _, state, _ = run(client, NOW + timedelta(days=7), state)
    frozen = state["trial"]
    assert frozen["complete"] and "samples" not in frozen and frozen["both"] == 1
    _, state, _ = run(client, NOW + timedelta(days=8), state)
    assert state["trial"] == frozen and state["last_google_attempt"] == STAMP + 8 * 86400


def test_catchup_only_reads_bounded_first_party_metadata():
    client = Client(home(post()), rss())
    links = [FIRST, "https://bad.example/article/203/test", b.HOME + "article/300/../other",
             *(b.HOME + f"article/{i}/safe" for i in range(201, 206))]
    client.pages[b.HOME + "articles"] = "".join(
        f'<div><a href="{url}"></a><h2>AI 補漏{i}</h2></div>' for i, url in enumerate(links))
    for url in links[3:6]:
        client.pages[url] = ('<head><link rel="canonical" href="https://bad.example"/>'
                             '<meta name="my:publish_date" content="2027-01-01T08:00:00+08:00"/>'
                             '<meta name="description" content="摘要"/></head>秘密正文')
    rows, state, _ = run(client, prior={})
    assert [r.url for r in rows] == [FIRST] + links[3:6]
    assert all(r.published_at == NOW for r in rows)
    assert rows[1].meta["summary"] == "摘要"
    assert state["metadata_requests"] == 3 and state["catchup_capped"]
    assert client.urls[:-1] == [b.HOME, b.HOME + "articles"] + links[3:6]


def test_bad_homepage_is_failure_without_forcing_google():
    client = Client(home(post()), rss())
    _, state, _ = run(client)
    client.google = rss(("AI 備援", "www"))
    client.pages[b.HOME] = "<html>no data</html>"
    client.urls.clear()
    rows, state, details = run(client, NOW + timedelta(hours=1), state)
    assert not rows and not details["ok"] and client.urls == [b.HOME]
    rows, state, details = run(client, NOW + timedelta(hours=6), state)
    assert details["degraded"] and len(rows) == 1 and rows[0].title.startswith("AI 備援")


def test_reject_ads_foreign_future_and_bad_dates():
    client = Client(home(post(), dict(post(102), is_ads=True),
                         dict(post(103), link_url="https://evil.example/article/103/test"),
                         post(104, "AI 未來", NOW + timedelta(minutes=2)),
                         dict(post(105), dateGMT="2027-01-01")), rss())
    rows, _, _ = run(client)
    assert [r.url for r in rows] == [FIRST]


def test_repeat_does_not_starve_new_gaps_or_hide_later_original():
    client = Client(home(*(post(101+i, f"AI 主站{i}") for i in range(8))), rss(("AI 補入", "www")))
    rows, state, _ = run(client)
    assert len(rows) == 8 and state["google_over_cap"] == 1
    rows, state, _ = run(client, NOW + timedelta(hours=6), state)
    assert len(rows) == 8 and state["google_added"] == 1
    rows, state, _ = run(client, NOW + timedelta(hours=12), state)
    assert len(rows) == 8 and not state["google_added"]
    client.pages[b.HOME] = home(post(101, "AI 主站0"), post(202, "AI 補入"))
    rows, state, _ = run(client, NOW + timedelta(hours=13), state)
    assert rows[0].source == b.NAME and rows[0].title == "AI 補入"
    assert state["trial"]["both"] == 1


def test_skipped_google_retains_real_failure_history():
    client = Client(home(post()), 429)
    _, state, group = run(client)
    group["site_id"] = "tw_media"
    u.apply_source_health_history([group], {}, NOW)
    _, _, later = run(client, NOW + timedelta(minutes=30), state)
    later["site_id"] = "tw_media"
    assert not u.apply_source_health_history([later], {"sites": [group]}, NOW + timedelta(minutes=30))
    google = later["subsources"][1]
    assert google["consecutive_failures"] == 1 and google["attempted"] is False
    assert google["last_attempt_ok"] is False and later["degraded"]


def test_bad_history_is_not_republished():
    client = Client(home(post()), rss())
    _, state, _ = run(client, prior={"last_google_attempt": "invalid", "home_ids": ["101"],
                                     "trial": {"start": STAMP - 8 * 86400, "complete": True,
                                               "extra": "untrusted", "samples": {"x": ["bad"]}}})
    assert state["last_google_attempt"] == STAMP
    assert "untrusted" not in json.dumps(state) and state["trial"]["complete"]


def test_seven_days_of_half_hour_snapshots_use_only_28_google_polls():
    client = Client(home(post()), rss(("AI 模型發表", "www")))
    state = {"home_ids": ["101"]}
    for i in range(336):
        _, state, details = run(client, NOW + timedelta(minutes=30*i), state)
        assert not details["degraded"]
    report = state["trial"]
    assert report["bnext_native_ok"] == 336
    assert report["bnext_news_ok"] == report["parallel_rounds"] == 28
    assert report["both"] == report["same_round"] == 1
    assert len(client.urls) == 336 + 28
    _, state, _ = run(client, NOW + timedelta(days=7), state)
    assert state["trial"]["complete"] and state["trial"]["parallel_rounds"] == 28
    assert state["last_google_attempt"] == STAMP + 7 * 86400
