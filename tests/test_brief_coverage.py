"""AI conversation settings and observed (not synthetic) blank periods."""
import json

import pytest

from scripts import product_evidence as pe, signal_selection as ss, source_health as health
from scripts import supplement_impact as impact, update_news as news
from tests.js_bridge import run_js
from tests.test_signal_integration import generation, read, browser_result
from tests.test_signal_selection import article, bundle

TITLE = "Meta turns your Muse AI chats into personalized Instagram and Facebook ads"
FLOW = "Muse summarizes your preferences and feeds that information into Meta's ad system. "
DEFAULT = "Data sharing is on by default for new Muse users, but you can turn it off."
SUMMARY = FLOW + DEFAULT + " Meta won't start showing personalized ads until March."
JS = "const G=require('./assets/publisher-governance.js');"


@pytest.mark.parametrize("title,summary,allowed", [
    (TITLE, SUMMARY, True),
    ("Cedar AI 對話用於個人化廣告", "Cedar 將對話偏好送入廣告系統。資料分享預設開啟，使用者可自行關閉。", True),
    ("Cedar AI chats shared across services", "Cedar shares conversation history across services. Data sharing is on by default and you can opt out.", True),
    ("Cedar AI 對話用於模型訓練", "Cedar 將對話用於模型訓練。模型訓練預設開啟，使用者可自行關閉。", True),
    (TITLE, FLOW + "OtherApp data sharing is on by default and you can opt out.", False),
    (TITLE, FLOW, False),
    (TITLE, DEFAULT, False),
    (TITLE, FLOW + DEFAULT.replace("on by default", "off by default"), False),
    (TITLE, FLOW + DEFAULT.replace("can turn", "cannot turn"), False),
    (TITLE, FLOW.replace("feeds", "will send") + DEFAULT, False),
    (TITLE, FLOW.replace("Muse", "Other").replace("Meta", "Other") + DEFAULT, False),
    (TITLE, FLOW + "Other news. " + DEFAULT, False),
    (TITLE, FLOW + "Related articles " + DEFAULT, False),
    ("Meta might use Muse AI chats for personalized ads", SUMMARY, False),
    ("How can Muse AI chats be used for advertising?", SUMMARY, False),
])
def test_privacy_scoring_is_native_and_matches_browser(title, summary, allowed):
    native = {"title": title, "summary": summary}
    assert pe.privacy_change(*ss.material.native(native)[1:]) is allowed
    score = impact.score(native, "industry_news")
    if allowed:
        assert score["total"] == 65
    else:
        assert score == impact.score(native, "industry_news", privacy=False)
    assert run_js(JS + "console.log(JSON.stringify(G.impactScore(" + json.dumps(native)
                  + ",'industry_news')));") == score


@pytest.mark.parametrize("legacy", [True, False])
def test_data_use_bundle_preserves_old_policy(monkeypatch, legacy):
    if legacy:
        monkeypatch.setattr(ss, "SELECTION_POLICY", ss.PRODUCT_POLICY)
    row = article(title=TITLE, summary=SUMMARY, business_events=[], site_id="curated_media",
                  source="The Decoder AI News", url="https://the-decoder.com/example-muse")
    parent, daily, _ = bundle([row])
    assert ss.validate(parent["publisher_governance"], parent["brief_events"])
    assert run_js(JS + "console.log(JSON.stringify(G.valid(" + json.dumps(parent) + ")));")
    assert len(daily["items"]) == int(not legacy)
    if not legacy:
        assert daily["items"][0]["selection_tier"] == "fallback"


def test_refresh_windows_drop_expired_and_reject_invalid_data():
    day = 86400
    ts = day * 30
    rows = [[ts-14*day, 1], [ts-8*day, 0], [ts-7*day, 1], [ts-300, -1],
            [ts, 1], [ts+1, 1], None, [ts-5, True], ["private", "invalid"]]
    result = health.brief_coverage({"brief_coverage": {"samples": rows}}, ts, 1, True)
    assert result["last_7d"] == dict(observed=1, empty=0, unavailable=1, empty_percent=0, partial=True)
    assert result["last_14d"]["observed"] == 3
    assert result["last_14d"]["empty_percent"] == 33.33
    assert "private" not in json.dumps(result)
    assert health.brief_coverage({}, ts, 0, False)["last_7d"]["empty_percent"] is None


def test_coverage_streak_threshold_gaps_and_reset():
    s = {}
    for h in range(14):
        r = health.brief_coverage(s, h * 3600, 0, True)
        s = {"brief_coverage": r}
        assert r["over_12h"] == (h > 12)
    for h, count, ready in [(14, 1, True), (14, 0, False), (16, 0, True)]:
        assert health.brief_coverage(s, h * 3600, count, ready)["empty_seconds"] == 0


def test_generated_status_observes_without_changing_selection(generation):
    output, _ = generation
    for _ in range(2):
        assert news.main() == 0
        status = read(output, "source-status.json")
        assert status["brief_coverage"]["last_7d"]["observed"] == 1
        assert status["brief_coverage"]["samples"][0][1] == int(not read(output, "daily-brief.json")["items"])
        assert browser_result(output)["ready"]
