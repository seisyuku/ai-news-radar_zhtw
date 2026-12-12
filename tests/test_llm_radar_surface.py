from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def test_llm_radar_surface_is_optional_after_today_signals():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'id="llmRadarWrap" hidden' in html
    assert "LLM 發布雷達" in html
    assert html.index('id="briefPicksWrap"') < html.index('id="llmRadarWrap"') < html.index('id="listTitle"')
    assert 'id="marketSignalsWrap"' not in html


def test_compact_radar_lists_are_scroll_frames_and_render_all_messages():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "assets" / "styles.css").read_text(encoding="utf-8")
    js = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")

    assert 'id="llmRadarList" role="region"' in html
    assert ".compact-signal-list" in css
    assert "max-height: 176px" in css
    assert "max-height: 168px" in css
    assert "overflow-y: auto" in css
    assert "scrollbar-gutter: stable" in css
    assert "scrollbar-width: thin" in css
    assert "function renderCompactSignalGroup(wrap, list, meta, signals, emptyMeta" in js
    assert "ordered.forEach((signal) => list.appendChild(buildCompactSignalLink(signal)))" in js
