from datetime import timedelta
import json

import pytest

from scripts import brief_events as b, product_rollout, signal_selection as s
from tests.js_bridge import run_js
from tests.test_publisher_governance import NOW, article
from tests.test_publisher_governance_ui import harness
from tests.test_signal_selection import bundle, schema_validator


def row(label, title, summary, minute):
    stamp = b.stamp(NOW + timedelta(minutes=minute))
    return article(label, title=title, summary=summary, published_at=stamp, first_seen_at=stamp,
                   business_events=[], url="https://openai.com/news/rollout-" + label)


def release(label, minute, *, market="歐盟", channel="網頁版", stage="公開預覽", name="CedarPilot", alternate=False):
    if stage == "正式版":
        return row(label, f"{name} is now available in EU",
                   f"The AI assistant {name} is generally available in EU via web app. The new tool uses local workflow isolation and includes private spaces for customers.",
                   minute)
    verb = "開放公開預覽"
    title = f"{name} 在{market}{verb}" if not alternate else f"{market}的{name}{verb}"
    summary = f"AI 助理 {name} 在{market}{verb}，可從分享選單開啟{channel}。功能採用獨立的工作空間。"
    return row(label, title, summary, minute)


def overlay(parent, daily):
    schema_validator().validate(parent["publisher_governance"])
    assert s.validate(parent["publisher_governance"], parent["brief_events"])
    assert run_js(harness(parent,daily) + """
      const checked=G.resolve(state);
      console.log(JSON.stringify({valid:G.valid(parent),good:!!checked.projection}));
    """) == {"valid": True, "good": True}
    return parent["brief_events"]["events"]


def test_same_scope_recap_preserves_legacy_id_phase_and_clock_through_expiry(monkeypatch):
    first = release("first", -30)
    with monkeypatch.context() as old:
        old.setattr(s, "SELECTION_POLICY", s.FALLBACK_RANKING_POLICY)
        old_parent, old_daily, old_result = bundle([first])
    old_event, = overlay(old_parent,old_daily)

    repeat = release("repeat", 5, alternate=True)
    after_now = NOW + timedelta(minutes=10)
    migrated, daily, result = bundle([first, repeat], now=after_now,
        previous=b.StateInput("valid", old_result.next_state))
    event, = overlay(migrated, daily)
    for key in ("brief_event_id","active_phase_id","effective_at","expires_at"):
        assert event[key] == old_event[key]
    assert event["member_article_ids"] == ["first","repeat"]
    assert event["identity"]["subject"] == "rollout:cedarpilot"
    assert all(entry["rule_id"] == "R7" for entry in event["match_evidence"])
    assert b.validate_state(result.next_state)
    assert len(daily["items"]) == 1

    # The first article ages out and is omitted from this test's archive input.
    # The persisted identity must still prevent a reprint from reopening it.
    again = release("again", 24*60, alternate=True)
    expired, expired_daily, _ = bundle([again], now=NOW+timedelta(hours=24, minutes=1),
        previous=b.StateInput("valid", result.next_state))
    expired_event, = overlay(expired, expired_daily)
    assert expired_event["brief_event_id"] == old_event["brief_event_id"]
    assert expired_event["effective_at"] == old_event["effective_at"]
    assert not expired_daily["items"]


@pytest.mark.parametrize(("change", "axis"), [
    ({"market":"英國"}, "market"),
    ({"market":"歐洲經濟區"}, "market"),
    ({"channel":"API"}, "channel"),
    ({"stage":"正式版"}, "stage"),
    ({"name":"WillowPilot"}, "product"),
])
def test_rollout_scopes_keep_genuine_new_events(change, axis):
    first, later = release("first", -30), release("later", 5, **change)
    p0,d0,r0=bundle([first])
    before, = overlay(p0,d0)
    p1,d1,_=bundle([first,later],now=NOW+timedelta(minutes=10),
        previous=b.StateInput("valid",r0.next_state))
    events=overlay(p1,d1)
    assert len(events)==2
    a,c=sorted(events,key=lambda e:e["effective_at"])
    assert a["effective_at"]==before["effective_at"]
    assert c["effective_at"]==later["published_at"]
    assert a["active_phase_id"]==before["active_phase_id"]!=c["active_phase_id"]
    assert a["brief_event_id"]==before["brief_event_id"]!=c["brief_event_id"]
    assert {tuple(x["member_article_ids"]) for x in events}=={("first",),("later",)}
    if axis=="product":
        assert a["identity"]["subject"]!=c["identity"]["subject"]
    else:
        assert [x for x in a["identity"]["scope"] if x.startswith(axis+":")] != [
            x for x in c["identity"]["scope"] if x.startswith(axis+":")]
    assert len(d1["items"])==2


@pytest.mark.parametrize("title,summary",[
    ("CedarPilot 在歐盟開放公開預覽","AI 助理 CedarPilot 在歐盟開放公開預覽。"),
    ("CedarPilot 即將在歐盟開放公開預覽","AI 助理 CedarPilot 下月在歐盟開放公開預覽，可使用網頁版。"),
    ("CedarPilot 在歐盟開放公開預覽","AI 助理 WillowPilot 在歐盟開放公開預覽，提供網頁版。"),
    ("CedarPilot 在歐盟開放公開預覽","AI 助理 CedarPilot 在歐盟開放公開預覽，提供網頁版。CedarPilot 在英國正式上線，提供 API。"),
    ("CedarPilot 在歐盟開放公開預覽","AI 助理 CedarPilot 在歐盟開放公開預覽，提供網頁版與 API。"),
    ("CedarPilot 在英國等市場上線","AI 助理 CedarPilot 在英國等市場上線，提供網頁版。"),
])
def test_incomplete_conflicting_and_future_claims_stay_article_only(title,summary):
    assert product_rollout.identify(title,summary,reported=NOW) is None
    parent,daily,_=bundle([row("ambiguous",title,summary,-5)])
    events=overlay(parent,daily)
    assert not any(e["identity"]["subject"].startswith("rollout:") for e in events)


def test_dated_rollout_announcement_does_not_match_later_general_availability():
    title="CedarPilot 擴大開放！歐盟與英國"
    summary="Cedar Labs 10月23日宣布，AI 助理 CedarPilot 將陸續在歐盟與英國開放付費用戶使用。"
    announcement=product_rollout.identify(title,summary,reported=NOW)
    assert announcement.stage=="announced-rollout"
    assert announcement.markets==("eu","uk")
    assert product_rollout.identify(title,summary,reported=NOW,dated_announcements=False) is None

    go_live=product_rollout.identify("CedarPilot 在歐盟正式上線",
        "AI 助理 CedarPilot 在歐盟正式上線，使用網頁版。",reported=NOW)
    assert go_live.stage=="ga"
    assert announcement!=go_live


def test_v63_still_validates_the_special_rollout_skip(monkeypatch):
    rows = [
        row("one", "ChatGPT Dots 開放歐盟使用者",
            "ChatGPT Dots 是 AI 助理，在歐盟已能註冊使用。AI 助理從分享選單可使用新的工作流程。",-30),
        row("two", "ChatGPT Dots 開放英國使用者",
            "ChatGPT Dots 是 AI 助理，在英國已能註冊使用。AI 助理從分享選單可使用新的工作流程。",-5),
    ]
    with monkeypatch.context() as old:
        old.setattr(s,"SELECTION_POLICY",s.FALLBACK_RANKING_POLICY)
        parent, daily, _=bundle(rows)
    overlay(parent,daily)
    assert len(daily["items"])==1
    current,current_daily,_=bundle(rows)
    overlay(current,current_daily)
    assert len(current_daily["items"])==2


@pytest.mark.parametrize("scope", ["英國與墨西哥","墨西哥、英國","UK and Brazil","Brazil, UK"])
def test_unknown_market_is_not_dropped_from_a_declared_list(scope):
    assert product_rollout._markets(scope) == ()


def test_bilingual_market_aliases_are_counted_once_with_distinct_neighbors():
    assert product_rollout._markets("歐洲經濟區 (European Economic Area)、英國和瑞士") == ("ch","eea","uk")
    assert product_rollout._markets("Taiwan, Japan") == ("jp","tw")


def paid_rollout(label, minute, audience, *, day=23):
    return row(label, "CedarPilot 在英國開放使用",
               f"Cedar Labs 10月{day}日宣布，AI 助理 CedarPilot 在英國開放{audience}。"
               "使用者可從分享選單操作並以獨立工作空間管理個人資料。",
               minute)


def rollout_snapshot(rows, minute=0, prior=None):
    previous = b.StateInput("valid", prior) if prior else None
    parent, daily, result = bundle(rows, now=NOW + timedelta(minutes=minute), previous=previous)
    assert b.validate_state(result.next_state)
    return overlay(parent, daily), daily["items"], result.next_state


@pytest.mark.parametrize("keep_first", [True, False])
@pytest.mark.parametrize("after_expiry", [True, False])
def test_dated_paid_rollout_refines_retained_identity_without_restarting_clock(keep_first, after_expiry):
    first = paid_rollout("unnamed", -30, "付費用戶使用網頁版")
    events, _, state = rollout_snapshot([first])
    before, = events
    assert not any(fact.startswith("plan:") for fact in before["identity"]["facts"])
    recap_minute = 24 * 60 - 5 if after_expiry else 5
    recap = paid_rollout("named", recap_minute, "網頁版給 Gold 與 Silver 方案")
    rows = [first, recap] if keep_first else [recap]
    now = 24 * 60 + 1 if after_expiry else 10

    events, selected, state = rollout_snapshot(rows, now, state)
    refined, = events
    for field in ("brief_event_id", "active_phase_id", "effective_at", "expires_at"):
        assert refined[field] == before[field]
    assert {"plan:gold", "plan:silver"} <= set(refined["identity"]["scope"])
    assert len(state["events"]) == 1
    assert bool(selected) is not after_expiry


@pytest.mark.parametrize("keep_exact_source", [True, False])
def test_ambiguous_paid_rollout_does_not_lend_evidence_to_either_plan_set(keep_exact_source):
    first = paid_rollout("unnamed", -30, "付費用戶使用網頁版")
    _, _, state = rollout_snapshot([first])
    named = paid_rollout("named", 5, "網頁版給 Gold 與 Silver 方案")
    events, _, state = rollout_snapshot([named], 10, state)
    established, = events

    unrelated = paid_rollout("other-plan", 15, "網頁版給 Amber 與 Ruby 方案")
    ambiguous = paid_rollout("ambiguous", 17, "付費用戶使用網頁版")
    rows = [ambiguous, unrelated]
    if keep_exact_source:
        rows.append(named)
    events, selected, state = rollout_snapshot(rows, 20, state)
    by_id = {event["brief_event_id"]: event for event in events}
    assert len(by_id) == len(state["events"]) == 2
    retained = by_id.pop(established["brief_event_id"])
    separate, = by_id.values()
    assert retained["active_phase_id"] == established["active_phase_id"]
    assert retained["expires_at"] == established["expires_at"]
    assert {"plan:gold", "plan:silver"} <= set(retained["identity"]["scope"])
    assert {"plan:amber", "plan:ruby"} <= set(separate["identity"]["scope"])
    assert separate["member_article_ids"] == ["other-plan"]
    assert next(ref["role"] for ref in retained["sources"] if ref["id"] == "ambiguous") == "context_unknown"
    assert (retained["brief_event_id"] in {item["brief_event_id"] for item in selected}) is keep_exact_source


def test_named_paid_rollout_does_not_borrow_clock_from_different_announcement():
    first = paid_rollout("unnamed", -30, "付費用戶使用網頁版")
    events, _, state = rollout_snapshot([first])
    first_event, = events
    different_day = paid_rollout("named", 5, "網頁版給 Gold 與 Silver 方案", day=22)
    events, _, state = rollout_snapshot([different_day], 10, state)
    named_event, = events
    assert len(state["events"]) == 2
    assert named_event["brief_event_id"] != first_event["brief_event_id"]
    assert named_event["effective_at"] == different_day["published_at"]


def test_legacy_selection_preserves_refined_paid_rollout_identity(monkeypatch):
    first = paid_rollout("unnamed", -30, "付費用戶使用網頁版")
    _, _, state = rollout_snapshot([first])
    named = paid_rollout("named", 5, "網頁版給 Gold 與 Silver 方案")
    events, _, state = rollout_snapshot([named], 10, state)
    before, = events
    recap = paid_rollout("recap", 24 * 60 - 5, "網頁版給 Silver 與 Gold 方案")
    monkeypatch.setattr(s, "SELECTION_POLICY", s.ROLLOUT_LEGACY_SELECTION)

    events, selected, _ = rollout_snapshot([recap], 24 * 60 + 1, state)
    expired, = events
    for field in ("brief_event_id", "active_phase_id", "effective_at", "expires_at"):
        assert expired[field] == before[field]
    assert not selected


def test_refinement_keeps_rollout_root_when_named_source_already_has_an_article_id():
    unnamed = paid_rollout("unnamed", -40, "付費用戶使用網頁版")
    unnamed["first_seen_at"] = b.stamp(NOW - timedelta(minutes=20))
    article_only = row("unchanged-url", "CedarPilot adds a new AI workspace",
                       "The AI assistant offers separate workspaces for organizing user data.", -30)
    events, _, state = rollout_snapshot([unnamed, article_only])
    original = next(event for event in events if event["identity"]["subject"].startswith("rollout:"))
    unresolved = next(event for event in events if event["identity"]["subject"].startswith("article:"))
    assert unresolved["first_observed_at"] < original["first_observed_at"]

    named = paid_rollout("unchanged-url", -30, "網頁版給 Gold 與 Silver 方案")
    events, _, state = rollout_snapshot([named], 10, state)
    refined, = events
    for field in ("brief_event_id", "active_phase_id", "effective_at", "expires_at"):
        assert refined[field] == original[field]
    retained, = state["events"]
    assert unresolved["brief_event_id"] in retained["alias_event_ids"]
