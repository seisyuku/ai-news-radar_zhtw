from pathlib import Path
from tests.js_bridge import extract_declarations, run_js


ROOT = Path(__file__).resolve().parent.parent


def test_price_and_openrouter_use_the_same_optional_surface():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'id="breakingSignalsWrap"' not in html
    assert 'id="marketSignalsWrap" hidden' in html
    assert "價格變更" in html
    assert "OpenRouter 目錄異動" in html
    assert html.index('id="marketSignalsWrap"') < html.index('id="openRouterMarketGroup"') < html.index('class="list-wrap"')
    assert "價格與免費額度變更" not in html


def test_llm_radar_surface_is_optional_between_today_signals_and_market_changes():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'id="llmRadarWrap" hidden' in html
    assert "LLM 發布雷達" in html
    assert html.index('id="briefPicksWrap"') < html.index('id="llmRadarWrap"') < html.index('id="marketSignalsWrap"')


def test_ui_loads_price_sensor_payload():
    js = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")
    loader = (ROOT / "assets" / "loader.js").read_text(encoding="utf-8")
    assert "data/market-signals.json" in loader
    assert "loadMarketSignalsData().then" in js
    assert 'signal?.category === "price"' in js
    assert 'breakingSignalsWrapEl' not in js
    assert 'sortMode === "importance"' in js
    assert "renderMarketSignals();" in js
    assert "data/llm-radar.json" in loader
    assert "loadLlmRadarData().then" in js
    assert "renderLlmRadar();" in js
    assert "renderCompactSignalGroup(" in js
    assert "buildCompactSignalLink(signal)" in js


def test_old_canary_payload_cannot_reappear_in_price_list():
    script = extract_declarations("renderMarketSignals") + "\n" + """
const state = {marketSignals: [
  {id: 'old-canary', category: 'usage_policy', urgency: 'breaking'},
  {id: 'old-free', category: 'free_tier', urgency: 'standard'},
  {id: 'price', category: 'price', urgency: 'standard'},
]};
const marketSignalsWrapEl = {}, marketSignalsListEl = {}, marketSignalsMetaEl = {};
const marketPriceGroupEl = null, openRouterMarketGroupEl = null;
function renderCompactSignalGroup(_wrap, _list, _meta, signals) {
  console.log(JSON.stringify(signals.map((signal) => signal.id)));
}
renderMarketSignals();
"""
    assert run_js(script) == ["price"]


def test_market_panel_shows_either_category_and_drops_expired_lifecycle_rows():
    script = extract_declarations("renderMarketSignals", "openRouterMarketItem") + r"""
const state = {marketSignals: [], openRouterSignals: []};
const marketSignalsWrapEl = {}, marketPriceGroupEl = {}, marketSignalsListEl = {}, marketSignalsMetaEl = {};
const openRouterMarketGroupEl = {}, openRouterMarketListEl = {}, openRouterMarketMetaEl = {};
const now = Date.parse('2026-12-02T08:00:00Z');
Date.now = () => now;
function renderCompactSignalGroup(wrap, list, meta, signals) {wrap.hidden = !signals.length;list.rows = signals;}
const sample = {model_name:'Example', observed_at:'2026-12-02T07:00:00Z',
 confirmed_at:'2026-12-02T07:15:00Z', evidence_url:'javascript:alert(1)'};
const lifecycle = {...sample, event_type:'EXPIRATION_CHANGED', old_value:'2026-12-10', new_value:'2026-12-12'};
const expired = {...sample, event_type:'MODEL_REMOVED', observed_at:'2026-12-01T08:00:00Z'};
state.openRouterSignals = [expired, lifecycle, {...sample, event_type:'constructor'},
 {...sample, event_type:'MODEL_ADDED', confirmed_at:'2026-12-02T08:15:00Z'}];
const flags = () => [marketSignalsWrapEl.hidden, marketPriceGroupEl.hidden, openRouterMarketGroupEl.hidden];
renderMarketSignals();
const onlyLifecycle = flags(), lifecycleRows = openRouterMarketListEl.rows;
state.marketSignals = [null, {category:'price'}];
renderMarketSignals();
const both = flags();
state.openRouterSignals = [expired];
renderMarketSignals();
const onlyPrice = flags();
state.marketSignals = [];
renderMarketSignals();
console.log(JSON.stringify({onlyLifecycle, lifecycleRows, both, onlyPrice, empty: flags()}));
"""
    assert run_js(script) == {
        "onlyLifecycle": [False, True, False], "both": [False, False, False],
        "onlyPrice": [False, False, True], "empty": [True, True, True],
        "lifecycleRows": [{"title": "Example · 預定到期改為 2026-12-12（原 2026-12-10）",
                           "detected_at": "2026-12-02T07:00:00Z",
                           "evidence_url": "https://openrouter.ai/api/v1/models"}],
    }


def test_compact_radar_lists_are_scroll_frames_and_render_all_messages():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "assets" / "styles.css").read_text(encoding="utf-8")
    js = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")

    assert 'id="llmRadarList" role="region"' in html
    assert 'id="marketSignalsList" role="region"' in html
    assert ".compact-signal-list" in css
    assert "max-height: 176px" in css
    assert "max-height: 168px" in css
    assert "overflow-y: auto" in css
    assert "scrollbar-gutter: stable" in css
    assert "scrollbar-width: thin" in css
    assert "function renderCompactSignalGroup(wrap, list, meta, signals, emptyMeta" in js
    assert "ordered.forEach((signal) => list.appendChild(buildCompactSignalLink(signal)))" in js
