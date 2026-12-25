from tests.js_bridge import extract_declarations, run_js


def test_selected_shows_every_group_and_article_without_expand_controls():
    code = extract_declarations("SOURCE_ITEM_INITIAL_LIMIT", "SITE_GROUP_INITIAL_LIMIT",
                                "SITE_SOURCE_GROUP_INITIAL_LIMIT", "buildSourceGroupNode",
                                "buildSiteGroupNode", "addLoadMoreButton", "renderSiteGroups")
    result = run_js(code + """
    const state = {siteGroupsExpanded:false}, fmtNumber = String, subgroupSummary = () => "";
    let buttons, cards;
    function node(tag) {
      if (tag === "button") buttons++;
      return {append(){},appendChild(){},addEventListener(){}};
    }
    const document = {createElement:node,createDocumentFragment:node,dispatchEvent(){}};
    const newsListEl = node(), CustomEvent = class {};
    const renderItemNode = () => { cards++; return node(); };
    const groupedSites = () => Array.from({length:5}, (_, i) => [i, {
      sourceGroups:Array.from({length:5}, () => ({items:Array(6).fill({})}))
    }]);
    console.log(JSON.stringify(["selected","ai","all","selected"].map(mode=>{
      state.mode = mode; buttons = cards = 0; renderSiteGroups([]); return [cards, buttons];
    })));
    """)
    assert result == [[150, 0], [48, 21], [48, 21], [150, 0]]
