import pytest

from scripts.ai_relevance import article_topic, assess_article, score_ai_relevance


@pytest.mark.parametrize("company,publisher", [
    ("Rocket Doctor AI Inc (AIRDF.PK)", "Reuters"),
    ("Rezolve AI PLC (O5F.F)", "Reuters"),
    ("Themes China Generative AI ETF (DRGN.N)", "Reuters"),
    ("Atlas AI (AIX-A)", "Example Wire"),
    ("Atlas AI （ＡＩＸ）", ""),
])
def test_quote_page_keeps_source_admission_but_leaves_ai_list(company, publisher):
    title = f"{company} | Stock Price & Latest News"
    if publisher:
        title += f" - {publisher}"
    base, result = assess_article(dict(
        site_id="curated_media", source="Example", title="翻譯標題 AI", title_original=title,
        publisher={"name": publisher.upper()}, summary=title.replace(" - ", " ")))
    assert base["is_ai_related"]
    assert not result["is_ai_related"]
    assert result["reason"] == "stock_quote_page"
    assert result["noise"] == ["stock_quote_page"]


@pytest.mark.parametrize("headline,publisher,extra", [
    ("Atlas AI (AIX.N) | Stock Price & Latest News - Wire", "Wire", " Revenue grew 20%."),
    ("Atlas AI (AIX.N) | Stock Price & Latest News - Wire", "Wire", " " * 320 + " EPS fell."),
    ("Atlas AI (AIX.N) | Stock Price & Latest News - Shares fall", "Wire", ""),
    ("Atlas AI (AIX.N) | Stock Price & Latest News - Wire", None, ""),
    ("Atlas AI (AIX.N) | Stock Price & Latest News - Wire", "Wire", None),
    ("Atlas AI (AIX.N) | Stock Price & Latest News: $3B buyout", "Wire", ""),
    ("Atlas AI | Stock Price & Latest News", "Wire", ""),
    ("Atlas AI stock price rises 10% after earnings", "Wire", ""),
])
def test_quote_filter_preserves_news_and_ambiguous_records(headline, publisher, extra):
    result = score_ai_relevance(dict(
        site_id="curated_media", source="Example", title=headline,
        publisher={"name": publisher} if publisher else None,
        summary=headline + extra if extra is not None else ""))
    assert result["is_ai_related"]


@pytest.mark.parametrize("title,summary,expected", [
    ("Seed ASR 2.5 在非串流語音轉文字排名第一", "詞錯誤率降至 1.59%", "benchmark"),
    ("Mistral 5 Flash 和 Nano 在 OpenRouter 半價", "優惠至月底", "model_access"),
    ("Seedance 2.6 首登影像轉影片排行榜第二名", "影片模型上線", "benchmark"),
    ("OpenRouter 在模型頁面新增 Personality 和 MisalignmentBench", "新增兩項基準測試", "benchmark"),
    ("Vercel 打造 WebGPU 函式庫", "讓程式編寫代理程式能偵錯 3D 圖形", "coding_agent"),
    ("OpenRouter 推出 3D Generation API Alpha", "從文字或圖片生成 3D 資產", "generation_api"),
    ("Hy4.1 Flash 可在 OpenCode 免費使用", "開放權重模型", "model_access"),
    ("Mistral 為 Vibe 推出更好的 harness", "程式碼編寫代理", "coding_agent"),
    ("荷蘭法院禁止銷售 Meta 相機眼鏡", "禁止銷售配備相機的眼鏡", None),
    ("OpenRouter 員工餐廳半價", "免費使用咖啡機", None),
    ("Vercel 發表 WebGPU 函式庫", "瀏覽器繪製 3D 圖形", None),
    ("OpenCode 社群聚會", "抽獎活動", None),
    ("模型排行榜", "模型玩具人氣投票", None),
])
def test_article_topics(title, summary, expected):
    assert article_topic(title, summary) == expected


@pytest.mark.parametrize("title,summary", [
    ("語音轉文字評測排名第一", "詞錯誤率 1.59%"),
    ("New image generation API launches today", "API now available"),
    ("Qwen 4 開放免費使用", "開源模型"),
    ("程式編寫代理程式支援偵錯", "GPU 偵錯"),
    ("OpenAI 推出新的 Gemini API 代理", ""),
])
def test_equal_content_score_across_sources_and_tenure(title, summary):
    rows = [
        score_ai_relevance(dict(title=title, summary=summary, source=name, site_id=site,
                                first_seen_at=stamp, url=url))
        for name, site, url in [
            ("AI Tracker", "curated_media", "https://ai-tracker.rootstudio.io/zh-tw/news/example"),
            ("TechCrunch AI", "curated_media", "https://techcrunch.com/test"),
            ("OpenAI News", "official_ai", "https://openai.com/demo"),
            ("Another Feed", "opmlrss", "https://example.org/news"),
        ] for stamp in ("2020-01-01T00:00:00Z", "2026-12-25T00:00:00Z")]
    assert all(row["is_ai_related"] and row["score"] >= .75 for row in rows)
    assert len({(row["score"], tuple(row["signals"])) for row in rows}) == 1


def test_unrelated_or_excluded_headline_cannot_borrow_summary():
    for title in ["荷蘭法院禁止銷售 Meta 相機眼鏡", "How to use an image generation API",
                  "DeepSeek 與 Qwen 足球賽果預測準確率評比"]:
        result = score_ai_relevance(dict(site_id="curated_media", source="AI Tracker",
                                         title=title, summary="語音轉文字評測排名第一"))
        assert not result["is_ai_related"]


@pytest.mark.parametrize("title,selected", [
    ("Seedance 2.6 登上影像轉影片排行榜第 2 名", True),
    ("影像轉影片排行榜新增評測項目", False),
    ("傳聞 Qwen 4 將開放免費使用", False),
    ("Qwen 4 開放免費使用", True),
])
def test_article_detail_bonus(title, selected):
    result = score_ai_relevance(dict(title=title, site_id="curated_media", source="Example"))
    assert result["is_ai_related"]
    assert (result["score"] >= .75) == selected


def test_benchmark_outcome_distinguished_from_duration():
    for title, selected in [
        ("AI agents miss nearly a third of tasks in benchmark", True),
        ("AI agents benchmark opens for submissions", False),
        ("語音轉文字評測開放 30 分鐘試玩", False),
    ]:
        result = score_ai_relevance(dict(title=title, site_id="curated_media", source="Example"))
        assert result["is_ai_related"]
        assert (result["score"] >= .75) == selected


@pytest.mark.parametrize("title", [
    "AIVA“AI定義汽車”技術解碼，具身智慧SUV AIVA ME7開啟預訂",
    "具身智能 SUV 开启预售，AI 技术全面升级",
    "AI smartphone opens pre-orders with new AI model",
    "AI 智慧眼鏡開放預購，推出新模型",
    "新車亮相，搭載 AI 助理",
    "電動車全系標配 Gemini 語音助理",
    "AI定義汽車，具身智慧SUV技術解碼",
    "新款手机内置大模型与 AI 助手",
    "洗衣機搭載 AI 技術，自動選擇洗程",
    "New electric car with built-in ChatGPT assistant",
    "AI-powered headphones feature adaptive noise cancelling",
])
def test_incidental_device_feature_is_not_ai_engineering(title):
    for site, name in [("opmlrss", "InfoQ CN"), ("curated_media", "TechCrunch AI"),
                       ("official_ai", "OpenAI News")]:
        row = score_ai_relevance(dict(site_id=site, source=name, title=title,
                                      summary="點選檢視原文>"))
        assert not row["is_ai_related"]
        assert row["reason"] == "incidental_ai_feature"


def test_device_engineering_and_nested_terms():
    row = score_ai_relevance(dict(title="具身智慧 SUV 預訂開跑，技術解析", summary="端側推論延遲 30 毫秒"))
    assert row["is_ai_related"]
    assert "具身智慧" in row["signals"] and "具身" not in row["signals"]


@pytest.mark.parametrize("title,summary,signal", [
    ("How Claude Code's creator changed the way he works", "Delegates tasks to independent sessions", "workflow"),
    ("AI Agent 與 WebMCP 協作", "以跨日預約為例說明機制", "integration"),
    ("New text models aim to fool AI detectors", "They rewrite generated text", "detection"),
    ("GLM vs Claude and GPT", "Benchmark inference latency is 350 ms", "comparison"),
    ("Claude API 漏洞", "廠商已修補受影響版本", "security_incident"),
    ("How personal data shapes ChatGPT results", "Search results can change with Memory turned off", "personalization"),
    ("AI agents struggle in study", "Agents failed nearly every task humans completed", "agent_evaluation"),
])
def test_analysis_requires_details_from_supplied_copy(title, summary, signal):
    for site, name in [("curated_media", "The Decoder AI News"), ("opmlrss", "Another Feed")]:
        article = dict(title=title, site_id=site, source=name)
        result = score_ai_relevance(dict(article, summary=summary))
        assert signal in result["signals"] and result["score"] >= .75
        assert score_ai_relevance(dict(article, summary=title))["score"] < .75


@pytest.mark.parametrize("title", [
    "GLM-5.4 vs Claude, GPT, Gemini, Grok & DeepSeek (2026)",
    "Chinese Open-Weight AI Models Turned Into Cyberattack Tools: DeepSeek, Kimi, GLM Named",
    "In defense of OpenAI’s anti-capitalist poet AI agents",
    "Why tech made us feel insane this year",
])
def test_commentary_or_title_only_remains_general(title):
    result = score_ai_relevance(dict(title=title, summary=title, site_id="curated_media", source="TechCrunch AI"))
    assert result["is_ai_related"] and result["score"] < .75


@pytest.mark.parametrize("title,summary", [
    ("Google 推出 Antigravity 手機版，可管理 AI 代理", ""),
    ("Claude 支援 Android 手機主畫面小工具", ""),
    ("AI 智慧眼鏡上市引發隱私爭議", ""),
    ("新車搭載自研 AI 模型，發布自動駕駛研究", ""),
    ("AI 手機預購，同步釋出模型權重", ""),
    ("AI 手機搭載語音轉文字模型", "語音辨識評測排名第一"),
    ("Up to 4.5x faster LFM3 on laptops and phones with DFlash2 drafters", ""),
    ("How Cars24 scales conversations and builds faster with OpenAI", ""),
])
def test_device_context_does_not_hide_ai_software_research_or_policy(title, summary):
    result = score_ai_relevance(dict(site_id="curated_media", source="TechCrunch AI",
                                     title=title, summary=summary))
    assert result["is_ai_related"]


@pytest.mark.parametrize("title,summary,signal,score", [
    ("Musk：Grok 4.8 將採用 1.8T 循環模型，聖誕節後不久推出 Beta 版",
     "尚未發布產品或基準測試結果", "model_preview", .75),
    ("使用者回報，Sound 外掛推出後，Codex 和 ChatGPT 現在拒絕創作原創 MIDI 或樂譜",
     "尚無官方聲明", "reported_capability_loss", .77),
    ("OpenRouter 在模型頁面新增 Personality 和 MisalignmentBench",
     "在 Compare 和 Rankings 中新增兩項基準測試", "benchmark_tool_update", .75),
    ("使用者回報 Claude Opus 悄悄移除其工作內容；Anthropic 尚未證實",
     "兩位開發者各自回報", "reported_work_loss", .77),
    ("Qwen plans to launch a 120B MoE model", "", "model_preview", .75),
    ("Users report Gemini can no longer export PDF files", "", "reported_capability_loss", .75),
    ("Developers report Codex silently deleted files", "", "reported_work_loss", .77),
    ("Model pages added two benchmarks", "Compare model rankings", "benchmark_tool_update", .77),
])
def test_specific_updates_across_feeds(title, summary, signal, score):
    for site, source in [("curated_media", "AI Tracker"), ("curated_media", "TechCrunch AI"),
                         ("opmlrss", "Example"), ("official_ai", "OpenAI News")]:
        row = score_ai_relevance(dict(site_id=site, source=source, title=title, summary=summary))
        assert row["is_ai_related"] and row["reason"] == "article_" + signal
        assert signal in row["signals"]
        assert row["score"] == score


@pytest.mark.parametrize("title,summary", [
    ("Grok 將採用全新模型，預計下月推出", "尚未公布細節"),
    ("Qwen 將採用 120B 混合專家模型", "尚未發布"),
    ("使用者回報 Claude 現在很難用", ""),
    ("使用者回報 Claude 拒絕生成檔案", "未提到行為變化"),
    ("使用者回報 Claude 刪除檔案", "按照使用者指示處理"),
    ("模型頁面新增配色", "可以選擇暗色模式"),
    ("影像轉影片排行榜新增評測項目", "活動開放報名"),
])
def test_vague_reports_or_unrelated_changes_get_no_update_bonus(title, summary):
    result = score_ai_relevance(dict(site_id="curated_media", source="AI Tracker", title=title, summary=summary))
    assert result["score"] < .75
