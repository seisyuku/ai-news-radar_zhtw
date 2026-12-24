"""B06 native evidence and browser parity, independent of live feeds."""
import json

import pytest

from scripts import product_evidence as pe, signal_selection as ss, supplement_impact as impact
from tests.js_bridge import run_js
from tests.test_signal_selection import article, bundle

FINANCE = ("The new ChatGPT for Financial Services gets smarter with GPT-6.3 Astra",
           "Explore the new ChatGPT for Financial Services with GPT-6.3 Astra: stronger financial reasoning, "
           "improved financial search, company screening tools, and expanded financial data.")
MOBILE = ("Google推出Antigravity行動版", "Google推出Antigravity的Android及iOS原生應用程式，可透過手機指派AI代理人撰寫程式、審查程式碼。")
MODEL = ("Moonshot AI launches Kimi K3.2 Flash, its first Flash model",
         "The smaller model takes image and video input and is rolling out now across Kimi's apps, "
         "with API access and open weights due in the coming weeks.")
TERMS = ("Anthropic推出Claude 5.6，強化空間推理", "Anthropic推出Claude Opus 5.6及Claude Sonnet 5.6，提升視覺及推理能力，維持原有定價。")
JS = "const G=require('./assets/publisher-governance.js');"


@pytest.mark.parametrize("case,model,expected", [
    (FINANCE, False, 65), (MODEL, True, 75), (TERMS, True, 75), (MOBILE, False, 65),
])
def test_score_and_browser_parity(case, model, expected):
    native = dict(zip(("title", "summary"), case))
    basis = "supported_core" if model else "industry_news"
    score = impact.score(native, basis, model_release=model)
    assert score["total"] == expected and score["e"] == 20
    args = json.dumps([native, basis, None, model])
    assert run_js(JS + f"console.log(JSON.stringify(G.impactScore(...{args})));") == score


@pytest.mark.parametrize("title,summary", [
    (FINANCE[0], FINANCE[1].replace("Financial Services", "Healthcare")),
    (FINANCE[0], FINANCE[1].replace("expanded financial data", "more data")),
    (FINANCE[0], FINANCE[1].replace("improved", "not improved")),
    (FINANCE[0], "New and improved!"),
    (MODEL[0], MODEL[1].replace("Kimi", "Other")),
    (MODEL[0], MODEL[1].replace("is rolling out now", "will roll out")),
    (TERMS[0], TERMS[1].replace("5.6", "5.60")),
    (TERMS[0], TERMS[1] + " […]"),
    (MOBILE[0], MOBILE[1].replace("Android", "Mac")),
    (MOBILE[0], MOBILE[1].replace("Antigravity", "AntigravityPro")),
    (MOBILE[0], MOBILE[1].replace("，可", "。OtherApp可")),
    (FINANCE[0], FINANCE[1].replace("expanded financial data", "enhanced enterprise search")),
    (MOBILE[0], MOBILE[1].replace("指派", "尚未開放指派")),
])
def test_do_not_transfer_future_unrelated_or_truncated_claims(title, summary):
    assert pe.evidence(title, summary, True) is None


def test_finance_admission_fallback_and_rejection_counts():
    row = article(title=FINANCE[0], summary=FINANCE[1], business_events=[])
    parent, daily, _ = bundle([row])
    g = parent["publisher_governance"]
    assert ss.validate(g, parent["brief_events"])
    assert g["events"][0]["selection_tier"] == "fallback"
    assert daily["selection_diagnostics"]["rejection_counts"] == {}
    assert run_js(JS + "console.log(JSON.stringify(G.valid(" + json.dumps(parent) + ")));")
    row["summary"] = "New and improved!"
    _, daily, _ = bundle([row])
    assert daily["selection_diagnostics"]["rejection_counts"] == {"no_current_qualified_article": 1}


def test_dedupe_keeps_distinct_products_and_legacy_policy():
    def candidate(key, vendor, name, score):
        title, summary = [v.replace("Google", vendor).replace("Antigravity", name) for v in MOBILE]
        native = {"title": title, "summary": summary}
        return {"brief_event_id": key, "featured_eligible": True, "featured_score": score,
                "supplement_impact": impact.score(native, "industry_news"),
                "featured_primary_item": {"corroboration_key": key, "source_material": native}}
    rows = [candidate("a", "Google", "Antigravity", .8), candidate("b", "Google", "Antigravity", .7),
            candidate("c", "Acme", "Antigravity", .6)]
    assert ss.select(rows) == ["a", "c"]
    assert ss.select(rows, selection_policy=ss.FUNDING_POLICY) == ["a", "b"]
    assert ss.rejection_counts(rows, ["a", "c"]) == {"duplicate_product": 1}
    assert run_js(JS + "console.log(JSON.stringify(G.selectIds(" + json.dumps(rows) + ")));") == ["a", "c"]
