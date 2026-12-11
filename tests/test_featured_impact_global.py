"""Shared impact gate and time-aware ranking, independent of event labels."""
from datetime import timedelta
import json

import pytest

from scripts import supplement_impact as impact
from tests.js_bridge import run_js
from tests.test_publisher_governance import NOW, article
from tests.test_signal_selection import bundle


@pytest.mark.parametrize('hours', [0, 1, 6, 12, 24, 48])
def test_freshness_and_rank_match_browser(hours):
    effective = NOW - timedelta(hours=hours)
    for cls in ['core', 'supplement']:
        expected = impact.rank({'total':80}, cls, effective, NOW)
        code = "const G=require('./assets/publisher-governance.js'); console.log(JSON.stringify(G.rank({total:80}," + json.dumps(cls) + ',' + json.dumps(effective.isoformat()) + ',Date.parse(' + json.dumps(NOW.isoformat()) + '))));'
        assert run_js(code) == expected
    if hours not in (0,48):
        assert impact.freshness(hours) < 2 ** (-hours/48)
    if hours == 48:
        assert impact.freshness(hours) == .5



@pytest.mark.parametrize("title,summary,expected_i", [
    ("Cedar is now available to all users", "The AI service Cedar has removed the subscription requirement for all accounts.", 30),
    ("Cedar is now available to all users", "The AI service Cedar has migrated all accounts worldwide to its new platform and permanently retired the previous access channel.", 40),
    ("Cedar is now available to free users", "The AI service Cedar is on the platform.", 5),
    ("Cedar changes its AI subscription", "The AI service Cedar has cut the price from $10 to $20 per month for students.", 0),
    ("Cedar changes its AI subscription", "The AI service Cedar has cut the price from $20 to $10 per month for students.", 20),
    ("Cedar opens a waitlist", "The AI service Cedar has lifted the invitation requirement for all accounts in the simulation.", 0),
    ("Cedar changes access", "The AI service Cedar has lifted the invitation requirement for all accounts.", 30),
    ("Cedar reports AI infrastructure deliveries", "Cedar began delivering compute capacity under a supply contract.", 20),
    ("Cedar AI acquires Willow for $150 million", "The deal closed.", 30),
    ("Cedar AI acquires Willow for $2 billion", "The deal closed.", 40),
    ("Cedar AI publishes runtime release notes", "Cedar now supports asynchronous tool execution.", 20),
    ("Cedar AI publishes runtime release notes", "Cedar now supports parallel tool calls by default on all production deployments.", 30),
    ("Cedar AI publishes runtime release notes", "Cedar now supports offline inference by default in all production deployments and permanently retired the previous runtime.", 40),
    ("Cedar reports an AI service incident", "Cedar’s outage blocked inference in one region.", 20),
    ("Cedar reports an AI service incident", "Cedar’s outage stopped API requests in all regions.", 30),
    ("Cedar reports an AI service incident", "Cedar’s outage stopped API requests in all regions and caused permanent data loss.", 40),
    ("Cedar AI 服務異動", "Cedar已啟用離線推理，並已成為所有生產部署的預設，且已永久停用舊執行環境。", 40),
    ("Cedar reports an AI service incident", "Cedar’s outage stopped API requests in 0 regions.", 0),
    ("Cedar reports an AI service incident", "Rival’s outage stopped API requests in all regions and caused permanent data loss.", 0),
    ("Cedar reports an AI service incident", "A drill assumed Cedar’s outage stopped API requests in all regions.", 0),
    ("Cedar updates its AI service", "Cedar has enabled offline inference. Rival permanently retired the previous runtime.", 20),
    ("Cedar AI raises $800 million", "Cedar now supports offline inference by default on all production deployments.", 15),
])
def test_pathway_evidence_and_browser_policy_compatibility(title, summary, expected_i):
    native = {"title": title, "summary": summary}
    score = impact.score(native, "industry_news")
    assert score["i"] == expected_i
    source = "const G=require('./assets/publisher-governance.js'), n=" + json.dumps(native) + ";"
    current, phase_one = run_js(source + """
        console.log(JSON.stringify([G.impactScore(n,'industry_news'),
          G.impactScore(n,'industry_news',null,false,true,true,true,true,false)]));
    """)
    assert current == score
    assert all(current[axis] == phase_one[axis] for axis in ("p", "e", "c"))


def test_core_only_gets_three_points_and_old_leader_can_be_overtaken():
    assert impact.rank({'total':80}, 'core', NOW, NOW) == round(83/103,4)
    assert impact.rank({'total':80}, 'supplement', NOW, NOW) == round(80/103,4)
    old = impact.rank({'total':90}, 'core', NOW-timedelta(hours=24), NOW)
    fresh = impact.rank({'total':80}, 'supplement', NOW-timedelta(hours=1), NOW)
    assert fresh > old


@pytest.mark.parametrize('title,summary,basis', [
    ('OpenAI-backed Holdings acquires HomeSecurityCo', 'The $15.3 billion deal plans to bring AI to the home security business.', 'supported_core'),
    ('OpenAI launches GPT-6.1 Sol', 'GPT-6.1 Sol is now available.', 'supported_core'),
    ('Cedar AI secures $800 million funding', 'The company closed the round and expands inference capacity for its enterprise customers.', 'industry_news'),
    ('Anthropic reports revenue concentration', 'One customer accounts for 34.5% of revenue.', 'supported_core'),
])
def test_material_axes_match_browser(title, summary, basis):
    native={'title':title,'summary':summary}
    result=impact.score(native,basis)
    js="const G=require('./assets/publisher-governance.js');console.log(JSON.stringify(G.impactScore("+json.dumps(native)+','+json.dumps(basis)+')));'
    assert run_js(js)==result
    if 'backed' in title:
        assert result['i']==15 and result['c']==10 and not result['passes']


def test_core_material_qualification_does_not_bypass_shared_impact_gate():
    parent,daily,_=bundle([article(summary='GPT-6.1 Sol is now available to developers.')])
    d=parent['publisher_governance']['events'][0]
    assert d['featured_eligible'] and d['selection_class']=='core'
    assert d['supplement_impact']['total']==65 and not d['supplement_impact']['passes']
    assert not daily['items']


def test_browser_view_does_not_reuse_old_importance_breakdown():
    parent,daily,_=bundle()
    event=parent['brief_events']['events'][0]
    decision=parent['publisher_governance']['events'][0]
    code="const G=require('./assets/publisher-governance.js');console.log(JSON.stringify(G.view("+json.dumps(event)+','+json.dumps(decision)+').importance_breakdown));'
    assert run_js(code)==daily['items'][0]['importance_breakdown']
    assert set(daily['items'][0]['importance_breakdown'])=={'impact','core_bonus','freshness'}


def test_real_browser_selector_and_producer_mix_high_impact_news_before_core():
    from tests.js_bridge import extract_declarations
    rows=[article(summary='The AI model adds tool calling and supports enterprise customers using longer context windows.',
                  published_at='2026-10-22T13:00:00Z'),
          article('funded',title='Cedar AI secures $800 million funding',
                  summary='Cedar AI now operates 2,000 additional inference GPUs for enterprise customers.',
                  url='https://the-decoder.com/round',source='The Decoder AI News',site_id='curated_media')]
    parent,daily,_=bundle(rows)
    code=extract_declarations('dplusStories')+"const AiRadarGovernance=require('./assets/publisher-governance.js');const parent="+json.dumps(parent)+"; Date.now=()=>Date.parse(parent.generated_at); const state={storiesMerged:parent,generatedAt:parent.generated_at,latestGovernanceMeta:parent.publisher_governance}; const pool=AiRadarGovernance.resolve(state).projection.events;console.log(JSON.stringify(dplusStories(pool,'hot',10).map(x=>x.brief_event_id)));"
    assert [x['selection_class'] for x in daily['items']]==['supplement','core']
    assert run_js(code)==[x['brief_event_id'] for x in daily['items']]


@pytest.mark.parametrize('summary,expected', [
    ('GPT-6.2 Astra is now generally available in GitHub Copilot.', 20),
    ('GPT-6.2 Sol is now generally available in GitHub Copilot.', 10),
    ('GPT-6.2 Astra will be generally available in GitHub Copilot.', 10),
    ('GPT-6.2 Astra arrives. Astra ranks second in synthetic trials.', 10),
    ('GPT-6.2 Astra arrives. In the Artificial Analysis Intelligence Index, Astra ranks second.', 20),
])
def test_concrete_model_release_detail_stays_bound_to_native_material(summary, expected):
    native = {'title': 'OpenAI launches GPT-6.2 Astra', 'summary': summary}
    result = impact.score(native, 'supported_core', model_release=True)
    assert result['e'] == expected
    code = ("const G=require('./assets/publisher-governance.js');"
            "console.log(JSON.stringify(G.impactScore(" + json.dumps(native) + ",'supported_core',null,true)));")
    assert run_js(code) == result


@pytest.mark.parametrize("availability,expected", [
    ("推出開源AI開發框架", True),
    ("將於明年推出開源AI開發框架", False),
    ("評估開源AI開發框架", False),
])
def test_new_product_access_uses_native_release_and_usage(availability, expected):
    native = {"title": "Vendor Cedar AI agent platform",
              "summary": f"Vendor {availability} Cedar，供Java開發者在自己的環境中建置應用。"}
    result = impact.score(native, "industry_news")
    assert (result["total"] >= 65) == expected
    code = "const G=require('./assets/publisher-governance.js');console.log(JSON.stringify(G.impactScore("
    assert run_js(code + json.dumps(native) + ",'industry_news')));") == result
