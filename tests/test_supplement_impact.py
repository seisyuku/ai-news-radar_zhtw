"""The adopted impact threshold applies to all qualified 24-hour featured events."""

import copy
import json

import pytest

from scripts import signal_selection, supplement_impact
from tests.js_bridge import run_js
from tests.test_publisher_governance import article
from tests.test_signal_selection import bundle, resign, selection_row
from tests.test_publisher_governance_ui import harness


@pytest.mark.parametrize("title,summary,expected", [
    ("Meta launches $35 billion stock offering to fund AI expansion",
     "Meta launches $35 billion stock offering to fund AI expansion.", (15, 10, 10, 20, 55, False)),
    ("Cedar AI secures $800 million funding for cybersecurity",
     "Cedar AI secures $800 million funding for cybersecurity.", (15, 10, 10, 20, 55, False)),
    ("Cedar AI raises $800 million for a planned acquisition",
     "Cedar AI raises $800 million for a planned acquisition.", (15, 10, 10, 20, 55, False)),
    ("Cedar AI secures $800 million funding for AI inference",
     "Cedar AI closed the round. Cedar AI now operates 2,000 additional inference GPUs for enterprise customers.",
     (15, 20, 20, 20, 75, True)),
    ("Cedar AI secures $800 million funding for AI inference",
     "Cedar AI closed the round. It plans to make inference available. Fox AI has deployed GPUs for enterprise customers.",
     (15, 10, 20, 20, 65, False)),
    ("OpenAI audit reveals monitoring gap",
     "The audit found that 25% of agent traffic went unmonitored across its deployed AI services.", (30, 0, 20, 20, 70, True)),
    ("Nvidia open-sources Flora to make robot video labeling 125x cheaper than GPT-6 Astra",
     "Flora labels one hour of robot video for 72 cents instead of $88 with GPT-6 Astra, while scoring higher on quality and catching errors in robot actions.", (15, 20, 20, 20, 75, True)),
    ("Honeywell deploys AI platform at refinery", "Honeywell deploys AI platform at refinery.", (15, 20, 10, 10, 55, False)),
    ("Grok releases an AI-generated Odyssey clip", "The footage looks okay, without an announced product or commercial effect.", (0, 0, 10, 0, 10, False)),
])
def test_native_material_scores(title, summary, expected):
    got = supplement_impact.score({"title_original": title, "summary": summary}, "industry_news")
    assert tuple(got.values()) == expected
    assert run_js("const G=require('./assets/publisher-governance.js');console.log(JSON.stringify(G.impactScore("
        + json.dumps({"title": title, "summary": summary}) + ", 'industry_news')));") == got



@pytest.mark.parametrize("title,summary,amount", [
    ("Cedar AI acquires Willow for $625M", "Cedar previously postponed an IPO of up to $2.2 billion.", 625000000),
    ("Cedar AI acquires Willow for $625M", "Separately, Marvell agreed to buy Lumentum for $115 billion.", 625000000),
    ("Cedar AI is acquiring AI startup Willow", "Cedar AI agreed to acquire Willow for $625 million.", 625000000),
    ("Cedar AI acquires Willow", "Cedar AI agreed to acquire Willow for $625 million. Cedar AI acquired Willow for $1.2 billion.", 0),
    ("Cedar AI completes its acquisition of Willow", "Cedar AI agreed to acquire Willow for $2 billion.", 0),
    ("Cedar AI completes its acquisition of Willow", "Cedar AI acquired Willow for $625 million. Cedar AI agreed to acquire Willow for $2 billion.", 625000000),
    ("Cedar AI acquires Willow", "Rival AI acquired Willow for $2 billion.", 0),
    ("Cedar AI acquires Willow", "Cedar AI acquired Birch for $2 billion.", 0),
    ("Cedar AI merges with Willow", "Cedar AI acquired Willow for $2 billion.", 0),
    ("Cedar AI acquires Willow and Birch for $2 billion", "", 0),
    ("Cedar AI acquires Willow", "Cedar AI acquired Willow, which previously raised $2 billion.", 0),
    ("Cedar AI acquires Willow", "Willow has a valuation of $2 billion. Cedar posted quarterly revenue.", 0),
    ("Cedar AI may acquire Willow for $2 billion", "", 0),
    ("Cedar AI acquired Willow for $1,250,000,000", "", 1250000000),
    ("Cedar AI acquired Willow for $1.25B", "", 1250000000),
    ("Cedar AI acquired Willow for $42 per share", "", 0),
    ("Cedar AI completes its merger with Willow", "Cedar AI merged with Willow for $1.25B.", 1250000000),
    ("Cedar AI acquired Willow for USD 1,250.5 million", "", 1250500000),
    ("Cedar AI acquired Willow for $1,25 million", "", 0),
    ("Marvell砸1,150億美元收購Lumentum，整合AI晶片與光通訊技術", "Marvell預估，合併後可服務的市場規模將達5,500億美元。", 115000000000),
    ("Marvell以1，150億美元收購Lumentum", "", 115000000000),
    ("Cedar已收購Willow", "Cedar宣布將以2億美元收購Willow。", 0),
    ("Cedar收購Willow", "Cedar以1,15億美元收購Willow。", 0),
    ("Cedar收購Willow", "Cedar收購Willow，交易對價約6.25億美元。", 625000000),
    ("Cedar收購Willow", "Rival收購Willow，交易對價約16億美元。", 0),
    ("Oura 砸重金併購 Counsel Health  攻 AI 醫療商機", "芬蘭智慧戒指大廠 Oura 10 日宣布，將以 6.25 億美元現金收購 AI 醫療新創公司 Counsel Health。", 625000000),
    ("Cedar AI acquires Willow in a $1,150 million all-stock deal", "", 1150000000),
    ("Cedar AI acquires Willow for $2 billion in funding", "", 0),
])
def test_purchase_consideration_matches_reader(title, summary, amount):
    native = {"title": title, "summary": summary}
    assert supplement_impact.purchase_consideration(title, summary) == amount
    axes = supplement_impact.score(native, "supported_core")
    source = "const G=require('./assets/publisher-governance.js'), n=" + json.dumps(native) + ";"
    price, current, previous = run_js(source + """
      console.log(JSON.stringify([G.purchaseConsideration(n.title,n.summary),G.impactScore(n,'supported_core'),
        G.impactScore(n,'supported_core',null,false,true,true,true,true,true,false)]));
    """)
    assert (price, current) == (amount, axes)
    assert all(current[k] == previous[k] for k in ("p", "e", "c"))



def test_cross_company_amount_cannot_raise_an_admitted_acquisition():
    title = "Oura is acquiring medical AI chatbot startup Counsel Health"
    original = "Oura announced its quarterly earnings today and said it agreed to acquire Counsel Health for $625 million."
    for extra in ("", " Separately, Oura postponed a $2.2 billion IPO.",
                  " Separately, Marvell announced a $115 billion deal to acquire Lumentum."):
        row = article("oura", title=title, summary=original + extra,
                      url="https://techcrunch.com/synthetic/oura", site_id="curated_media", source="TechCrunch AI")
        parent, daily, _ = bundle([row])
        decision = parent["publisher_governance"]["events"][0]
        assert decision["eligibility_basis"] == "supported_core"
        assert decision["supplement_impact"]["i"] == 30
        assert decision["supplement_impact"]["p"] == 20
        assert decision["selection_tier"] == "primary"
        assert run_js(harness(parent, daily) + "console.log(JSON.stringify(G.valid(parent)));") is True


def test_unit_cost_needs_comparable_quality_and_never_implies_realized_savings():
    title = "Nvidia open-sources Flora AI data tool"
    summary = "The tool labels one hour of robot video for 72 cents instead of $88 with GPT-6 Astra."
    material = {"title_original": title, "summary": summary}
    assert supplement_impact.score(material, "industry_news")["i"] == 5
    material["summary"] += " It achieved comparable quality in the labeling benchmark."
    assert supplement_impact.score(material, "industry_news")["i"] == 15


def test_global_selection_does_not_protect_lower_ranked_core():
    rows = [selection_row(1, core=True, score=.1), selection_row(2, score=.99),
            selection_row(3, score=.2, publisher="other")]
    rows[1]["supplement_impact"] = {"total": 65, "passes": False}
    rows[2]["supplement_impact"] = {"total": 80, "passes": True}
    assert signal_selection.select(rows) == [rows[2]["brief_event_id"], rows[0]["brief_event_id"]]


def test_backend_and_browser_reject_forged_impact_score():
    row = article("funded", title="Cedar AI secures $150 million funding for inference infrastructure",
        summary="Cedar AI closed the round and plans to expand its inference infrastructure.",
        site_id="curated_media", source="The Decoder AI News", url="https://the-decoder.com/synthetic-funding")
    parent, daily, _ = bundle([row])
    decision = parent["publisher_governance"]["events"][0]
    assert not decision["supplement_impact"]["passes"] and not daily["items"]
    forged = copy.deepcopy(parent)
    forged_decision = forged["publisher_governance"]["events"][0]
    forged_decision["supplement_impact"]["i"] = 40
    forged_decision["supplement_impact"]["total"] += 10
    resign(forged)
    assert not signal_selection.validate(forged["publisher_governance"], forged["brief_events"])
    assert run_js(harness(forged, daily) + "console.log(JSON.stringify({valid:G.valid(parent)}));") == {"valid": False}


def test_chinese_supply_chain_release_keeps_pypi_boundary_and_browser_score():
    title = "LiteLLM公布供應鏈攻擊後續調查，5月外洩金鑰讓駭客操控官方發布流程"
    summary = "開源AI模型串接工具LiteLLM公布1.107.0版供應鏈攻擊的調查結果，發現攻擊者利用5月外洩後未撤銷的AI代理平臺主金鑰，取得GitHub組織擁有者的存取權杖。攻擊者隨後竊取另外兩名維護者的憑證，最終操控官方發布流程，讓含有竊密程式的版本上架PyPI及容器映像檔儲存庫。"
    native = {"title": title, "summary": summary}
    assert supplement_impact.score(native, "industry_news") == {
        "i": 40, "p": 20, "e": 20, "c": 20, "total": 100, "passes": True}
    row = article("chain", title=title, title_original="", summary=summary,
        site_id="tw_media", source="iThome", url="https://www.ithome.com.tw/news/179955", business_events=[])
    parent, daily, _ = bundle([row])
    d = parent["publisher_governance"]["events"][0]
    assert d["selection_class"] == "supplement" and d["supplement_impact"]["total"] == 100
    assert run_js(harness(parent, daily) + "console.log(JSON.stringify({valid:G.valid(parent)}));") == {"valid": True}
