from pathlib import Path

import pytest

from tests.js_bridge import extract_declarations, run_js


ROOT = Path(__file__).resolve().parent.parent
MARKET_DECLARATIONS = ("renderMarketSignals", "openRouterMarketItem",
                       "priceSignalExpiresAt", "MARKET_SIGNAL_WINDOW_MS")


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
    assert 'priceSignalExpiresAt(signal)' in js
    assert 'breakingSignalsWrapEl' not in js
    assert 'sortMode === "importance"' in js
    assert "renderMarketSignals();" in js
    assert "data/llm-radar.json" in loader
    assert "loadLlmRadarData().then" in js
    assert "renderLlmRadar();" in js
    assert "renderCompactSignalGroup(" in js
    assert "buildCompactSignalLink(signal)" in js


def test_old_canary_payload_cannot_reappear_in_price_list():
    script = extract_declarations(*MARKET_DECLARATIONS) + "\n" + """
const stamp = '2026-12-02T07:00:00Z';
Date.now = () => Date.parse('2026-12-02T08:00:00Z');
const state = {marketSignals: [
  {id: 'old-canary', category: 'usage_policy', detected_at: stamp},
  {id: 'old-free', category: 'free_tier', detected_at: stamp},
  {id: 'missing-time', category: 'price'},
  {id: 'invalid-time', category: 'price', detected_at: 'invalid'},
  {id: 'price', category: 'price', detected_at: stamp},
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
    script = extract_declarations(*MARKET_DECLARATIONS) + r"""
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
state.marketSignals = [null, {category:'price', detected_at: sample.observed_at}];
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


@pytest.mark.parametrize("lane", ["price", "lifecycle", "both"])
def test_market_deadlines_match_the_visible_lanes(lane):
    script = extract_declarations(
        "scheduleReaderRefresh", "refreshReaderTime", *MARKET_DECLARATIONS,
        "STALE_DATA_WARN_HOURS", "STALE_DATA_BAD_HOURS",
    ) + r"""
const stamp = '2026-12-03T05:35:47.423904Z';
const boundary = Date.parse(stamp) + 86400000;
let now = boundary - 1, timer = null;
Date.now = () => now;
const document = {hidden: false};
function setTimeout(fn, delay) { timer = {fn, at: now + delay}; return 1; }
function clearTimeout() { timer = null; }
function resolveBriefProjection() { return {}; }
function renderStaleBanner() {}
function renderGovernedViews() {}
const marketSignalsWrapEl = {}, marketPriceGroupEl = {}, marketSignalsListEl = {}, marketSignalsMetaEl = {};
const openRouterMarketGroupEl = {}, openRouterMarketListEl = {}, openRouterMarketMetaEl = {};
function renderCompactSignalGroup(group, _list, _meta, signals) { group.hidden = !signals.length; }
const lane = 'LANE';
const state = {
  llmRadar: [], modelReleases24h: [],
  marketSignals: lane === 'lifecycle' ? [] : [{category: 'price', detected_at: stamp}],
  openRouterSignals: lane === 'price' ? [] : [{
    event_type: 'MODEL_REMOVED', model_name: 'Aion-2.0', observed_at: stamp,
    confirmed_at: '2026-12-03T06:05:52.423904Z',
  }],
};
const read = () => [marketSignalsWrapEl.hidden, marketPriceGroupEl.hidden, openRouterMarketGroupEl.hidden,
  timer ? timer.at - now : null];
function advance(to) {
  now = to;
  if (timer && timer.at <= now) timer.fn();
}
renderMarketSignals();
scheduleReaderRefresh();
const before = read();
advance(boundary);
const exact = read();
advance(boundary + 1);
console.log(JSON.stringify({before, exact, after: read()}));
""".replace("LANE", lane)
    assert run_js(script) == {
        "before": [False, lane == "lifecycle", lane == "price", 2 if lane == "price" else 1],
        "exact": [lane == "lifecycle", lane == "lifecycle", True, None if lane == "lifecycle" else 1],
        "after": [True, True, True, None],
    }
