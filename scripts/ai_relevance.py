#!/usr/bin/env python3
"""Explainable AI relevance scoring for news records."""

from __future__ import annotations

import re
import unicodedata
from typing import Any
from urllib.parse import urlparse

try:
    from .publisher_material import event_promotion, football_prediction_comparison
    from .personnel_changes import detect as personnel_change
except ImportError:
    from publisher_material import event_promotion, football_prediction_comparison
    from personnel_changes import detect as personnel_change

try:
    from .source_scope import platform_event_decision, runtimewire_article_allowed
except ImportError:  # direct script invocation
    from source_scope import platform_event_decision, runtimewire_article_allowed

AI_KEYWORDS = [
    "a.i.",
    "agent view",
    "agent skills",
    "for agents",
    "parallel agent",
    "并行 agent",
    "known agents",
    "hermes-agent",
    "agentmemory",
    "cursor",
    "aigc",
    "llm",
    "gpt",
    "claude",
    "gemini",
    "deepseek",
    "qwen",
    "grok",
    "xai",
    "glm",
    "kimi",
    "openai",
    "anthropic",
    "copilot",
    "codex",
    "mcp",
    "hugging face",
    "huggingface",
    "transformer",
    "prompt",
    "diffusion",
    "多模态",
    "交互模型",
    "变换器",
    "语言模型",
    "视觉语言模型",
    "基础模型",
    "本地模型",
    "具身智能",
    "大模型",
    "人工智能",
    "机器学习",
    "深度学习",
    "智能体",
    "算力",
    "推理",
    "微调",
    # Traditional Chinese / Taiwan usage variants (OpenCC s2twp targets and
    # native zh-TW tech media wording), kept alongside the Simplified forms
    # above so zh-TW sources like iThome/TechNews are not dropped on language.
    "人工智慧",
    "機器學習",
    "深度學習",
    "大型語言模型",
    "語言模型",
    "生成式人工智慧",
    "生成式ai",
    "智慧體",
    "智能體",
    "多模態",
    "基礎模型",
    "視覺語言模型",
    "具身智慧",
    "演算法",
    "微調",
    "神經網路",
]

TECH_KEYWORDS = [
    "robot",
    "robotics",
    "embodied",
    "autonomous",
    "vision",
    "chip",
    "semiconductor",
    "cuda",
    "npu",
    "gpu",
    "cloud",
    "developer",
    "benchmark",
    "dataset",
    "eval",
    "evaluation",
    "sandbox",
    "context",
    "开源",
    "技术",
    "编程",
    "软件",
    "沙箱",
    "上下文",
    "芯片",
    "机器人",
    "具身",
    # Traditional Chinese / Taiwan usage variants.
    "開源",
    "技術",
    "編程",
    "程式設計",
    "軟體",
    "晶片",
    "機器人",
]

NOISE_KEYWORDS = [
    "娱乐",
    "明星",
    "八卦",
    "足球",
    "篮球",
    "彩票",
    "情感",
    "旅游",
    "美食",
]

COMMERCE_NOISE_KEYWORDS = [
    "淘宝",
    "天猫",
    "京东",
    "拼多多",
    "券后",
    "热销总榜",
    "促销",
    "优惠",
    "补贴",
    "下单",
    "首发价",
]

AGGREGATOR_BACKDOOR_EXCLUDED_DOMAINS = [
    "v2ex.com",
]

# feature/tutorial-filter: how-to/tutorial content is not a business-event
# news story regardless of how strong its AI keyword signal is, so this is
# checked as a title-only hard exclusion ahead of other collection-gate rules,
# including curated-media trusted-source handling.
#
# English patterns are anchored to the start of the title (not a bare
# substring match): "how to"/"guide to"/etc. appearing mid-headline is
# usually real news phrased as an action hook ("Here's how to stop Meta's AI
# from using your photos"), not a tutorial. A title that *opens* with one of
# these is reliably a how-to/tutorial piece.
TUTORIAL_TITLE_PATTERNS_EN: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (phrase, re.compile(rf"^{re.escape(phrase)}\b", re.I))
    for phrase in (
        "how to",
        "guide to",
        "tutorial",
        "hands-on",
        "step-by-step",
        "a coding guide",
    )
)

# Bare "教學"/"教学" is dropped: it also means "teaching" as a plain noun
# (e.g. a product-news headline about a free program "助力教師智慧教學"),
# not necessarily "tutorial". Compound forms below are the ones that
# reliably signal a how-to piece; "教程" is unambiguous on its own and kept
# as-is. "手把手"/實作指南 are unambiguous compounds too.
TUTORIAL_TITLE_KEYWORDS_ZH = [
    "使用教學",
    "使用教学",
    "教學文",
    "教学文",
    "入門教學",
    "入门教学",
    "新手教學",
    "新手教学",
    "保姆級",
    "保姆级",
    "教程",
    "手把手",
    "實作指南",
    "实作指南",
]

# High-precision compound phrases allowed to match anywhere in the title
# (not start-anchored): unlike bare "how to"/"guide to", a two-word phrase
# like "SDK guide" or "coding guide" doesn't occur in ordinary news-hook
# phrasing ("Here's how to..."), so a mid-title hit is still reliably a
# tutorial. This exists specifically to recover product-name-first titles
# such as "Patter SDK Guide to Building a Restaurant Booking Phone Agent
# with... Eval Checks", which the start-anchored "^guide to" above cannot
# reach because "Patter SDK" precedes it.
TUTORIAL_TITLE_KEYWORDS_EN_UNANCHORED = [
    "sdk guide",
    "coding guide",
]

# Known, accepted residuals of the start-anchoring above (decision:
# feature/tutorial-filter task 2) - titles that ARE genuine tutorials but
# don't open with an anchor phrase and don't hit a compound 教學 keyword,
# so they slip through as regular (non-featured, non-badged) items instead
# of being hard-excluded:
#   - "ChatGPT Skills怎麼用？3種建立方式教學、6組好用範例一次看" (教學 only
#     appears mid-title, after the ？, not as one of the compound forms)
#   - a socialdata_x numbered step-by-step tweet with no keyword hit at all
# Both carry no business-event keywords, so they get no badge and never
# reach the featured section - judged low-severity enough to leave as
# ordinary list noise rather than re-widening bare "教學"/"教学" (which
# would resurrect the "助力美國教師智慧教學" business-news false-kill from
# task 2 point 1). See tests/test_ai_relevance.py and
# tests/test_business_events.py for the pinned expected behavior.

UNSAFE_HARD_PATTERNS = [
    re.compile(r"\bcreampie\b", re.I),
    re.compile(r"\bblowjob\b", re.I),
    re.compile(r"\bsuck (?:your|my) (?:dick|cock)\b", re.I),
    re.compile(r"中出|婊子|吸你的鸡鸡|操虚拟女友", re.I),
]

UNSAFE_PROMO_PATTERNS = [
    re.compile(r"\b(?:nsfw|nudes?|porn(?:ography)?)\b", re.I),
    re.compile(r"\buncensored pictures?\b", re.I),
    re.compile(r"\bvirtual girlfriends?\b", re.I),
    re.compile(r"\bknock her up\b", re.I),
    re.compile(r"未经审查的图片|虚拟女友|色情内容|成人内容", re.I),
]

EN_SIGNAL_RE = re.compile(
    r"(?i)(?<![a-z0-9])(ai|aigc|llm|gpt|openai|anthropic|deepseek|qwen|grok|xai|glm|kimi|gemini|claude|robot|robotics|embodied|autonomous|machine learning|artificial intelligence|transformer|diffusion|agent)(?![a-z0-9])"
)
MEANINGFUL_EN_SIGNAL_RE = re.compile(
    r"(?i)(?<![a-z0-9])(ai|aigc|llm|gpt|openai|anthropic|deepseek|qwen|grok|xai|glm|kimi|gemini|claude|robot|robotics|embodied|autonomous|machine learning|artificial intelligence|transformer|diffusion)(?![a-z0-9])"
)
BROAD_AI_TERMS = {"agent", "模型", "推理"}
AI_RELEVANCE_THRESHOLD = 0.65

CURATED_MEDIA_TRUSTED_SOURCE_KEYWORDS = [
    "the decoder ai news",
    "techcrunch ai",
    "claude code releases",
    "epoch ai",
    "aibase",
]
CURATED_MEDIA_RESEARCH_SOURCE_KEYWORDS = [
    "marktechpost research",
]
CURATED_MEDIA_RESEARCH_TERMS = [
    "paper",
    "arxiv",
    "research",
    "benchmark",
    "bench",
    "eval",
    "evaluation",
    "dataset",
    "model",
    "llm",
    "agent",
    "diffusion",
    "transformer",
    "multimodal",
    "reasoning",
    "inference",
    "training",
    "open-source",
    "robot",
    "governance",
]
CURATED_MEDIA_BUSINESS_TERMS = [
    "funding",
    "raises",
    "raised",
    "startup",
    "acquire",
    "acquisition",
    "merger",
    "revenue",
    "enterprise",
    "ipo",
    "valuation",
]

LABEL_KEYWORDS = [
    ("model_release", ["model", "gpt", "claude", "gemini", "deepseek", "llm", "模型", "大模型", "发布", "release"]),
    ("developer_tool", ["copilot", "codex", "mcp", "api", "sdk", "developer", "开发者", "编程", "代码", "coding"]),
    ("agent_workflow", ["agent", "智能体", "workflow", "工作流", "tool use", "function calling"]),
    ("research_paper", ["paper", "arxiv", "research", "benchmark", "eval", "论文", "研究", "评测", "榜单"]),
    ("infra_compute", ["gpu", "npu", "cuda", "chip", "semiconductor", "算力", "芯片", "推理"]),
    ("robotics", ["robot", "robotics", "embodied", "机器人", "具身"]),
    ("industry_business", ["funding", "acquire", "融资", "收购", "估值", "营收", "公司"]),
    ("ai_product_update", ["openai", "anthropic", "google", "perplexity", "cursor", "产品", "上线", "更新"]),
]


def contains_any_keyword(haystack: str, keywords: list[str]) -> bool:
    h = haystack.lower()
    return any(k in h for k in keywords)


def contains_unsafe_promotional_content(text: str) -> bool:
    """Block explicit adult promotion without hiding a single policy/news mention."""
    if any(pattern.search(text) for pattern in UNSAFE_HARD_PATTERNS):
        return True
    return sum(bool(pattern.search(text)) for pattern in UNSAFE_PROMO_PATTERNS) >= 2


def matched_tutorial_title_signals(title: str) -> list[str]:
    t = (title or "").strip()
    signals = [phrase for phrase, pattern in TUTORIAL_TITLE_PATTERNS_EN if pattern.match(t)]
    signals += matched_keywords(t, TUTORIAL_TITLE_KEYWORDS_ZH)
    signals += matched_keywords(t, TUTORIAL_TITLE_KEYWORDS_EN_UNANCHORED)
    return signals


def is_tutorial_title(title: str) -> bool:
    t = (title or "").strip()
    if any(pattern.match(t) for _, pattern in TUTORIAL_TITLE_PATTERNS_EN):
        return True
    if contains_any_keyword(t, TUTORIAL_TITLE_KEYWORDS_ZH):
        return True
    return contains_any_keyword(t, TUTORIAL_TITLE_KEYWORDS_EN_UNANCHORED)


def matched_keywords(haystack: str, keywords: list[str]) -> list[str]:
    h = haystack.lower()
    return sorted({k for k in keywords if k in h})


def contains_meaningful_ai_signal(haystack: str) -> bool:
    h = haystack.lower()
    if MEANINGFUL_EN_SIGNAL_RE.search(h):
        return True
    return any(k in h for k in AI_KEYWORDS if k not in BROAD_AI_TERMS)


def _label_for_text(text: str, has_tech: bool) -> str:
    for label, keywords in LABEL_KEYWORDS:
        if contains_any_keyword(text, keywords):
            return label
    if has_tech:
        return "ai_tech"
    return "ai_general"


def _result(
    *,
    is_ai_related: bool,
    score: float,
    label: str,
    reason: str,
    signals: list[str] | None = None,
    noise: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "is_ai_related": bool(is_ai_related),
        "score": round(max(0.0, min(1.0, score)), 2),
        "label": label,
        "reason": reason,
        "signals": signals or [],
        "noise": noise or [],
    }


def _score_base_ai_relevance(record: dict[str, Any]) -> dict[str, Any]:
    """Return an explainable relevance score while preserving the old keep/drop behavior."""
    site_id = str(record.get("site_id") or "")
    title = str(record.get("title") or "")
    source = str(record.get("source") or "")
    site_name = str(record.get("site_name") or "")
    url = str(record.get("url") or "")
    # Keyword matching is substring-based, so only the URL host may participate:
    # full URLs (e.g. Google News base64 paths) randomly contain substrings like
    # "llm"/"gpt" and turn unrelated world news into "AI" items.
    try:
        url_host = (urlparse(url).netloc or "").lower()
    except Exception:
        url_host = ""
    text = f"{title} {source} {site_name} {url_host}".lower()

    ai_signals = matched_keywords(text, AI_KEYWORDS)
    tech_signals = matched_keywords(text, TECH_KEYWORDS)
    noise = matched_keywords(text, NOISE_KEYWORDS) + matched_keywords(text, COMMERCE_NOISE_KEYWORDS)

    if contains_unsafe_promotional_content(text):
        return _result(
            is_ai_related=False,
            score=0.0,
            label="unsafe_content",
            reason="unsafe_promotional_content",
            signals=[],
            noise=["unsafe_promotional_content"],
        )

    if football_prediction_comparison(record.get("title_original") or title):
        return _result(is_ai_related=False, score=0.15, label="source_scope_drop",
                       reason="football_prediction_comparison", signals=ai_signals + tech_signals,
                       noise=["football_prediction_comparison"])

    if event_promotion(title, str(record.get("summary") or "")):
        return _result(is_ai_related=False, score=0.15, label="source_scope_drop",
                       reason="event_ticket_promotion", signals=ai_signals + tech_signals,
                       noise=["event_ticket_promotion"])

    if is_tutorial_title(title):
        return _result(
            is_ai_related=False,
            score=0.15,
            label="tutorial_excluded",
            reason="tutorial_title_pattern",
            signals=ai_signals + tech_signals,
            noise=matched_tutorial_title_signals(title),
        )

    if any(url_host == d or url_host.endswith(f".{d}") for d in AGGREGATOR_BACKDOOR_EXCLUDED_DOMAINS):
        return _result(
            is_ai_related=False,
            score=0.1,
            label="source_scope_drop",
            reason="aggregator_backdoor_domain_excluded",
            signals=ai_signals + tech_signals,
            noise=noise,
        )

    if site_id == "curated_media":
        source_l = source.lower()
        title_l = title.lower()
        trusted_source = contains_any_keyword(source_l, CURATED_MEDIA_TRUSTED_SOURCE_KEYWORDS)
        research_source = contains_any_keyword(source_l, CURATED_MEDIA_RESEARCH_SOURCE_KEYWORDS)
        title_has_ai = contains_meaningful_ai_signal(title_l)
        title_has_broad_ai = contains_any_keyword(title_l, list(BROAD_AI_TERMS)) or EN_SIGNAL_RE.search(title_l) is not None
        title_has_research = contains_any_keyword(title_l, CURATED_MEDIA_RESEARCH_TERMS)

        if research_source and not (title_has_ai or title_has_research):
            return _result(
                is_ai_related=False,
                score=0.22,
                label="source_scope_drop",
                reason="curated_research_source_requires_research_or_ai_title_signal",
                signals=ai_signals + tech_signals,
                noise=noise,
            )

        if not (trusted_source or research_source or title_has_ai or (title_has_broad_ai and bool(tech_signals))):
            return _result(
                is_ai_related=False,
                score=0.28 if title_has_broad_ai else 0.0,
                label="source_scope_drop",
                reason="curated_media_requires_ai_title_or_trusted_ai_feed",
                signals=ai_signals + tech_signals,
                noise=noise,
            )

        if research_source or title_has_research:
            label = "research_paper"
        elif contains_any_keyword(title_l, CURATED_MEDIA_BUSINESS_TERMS):
            label = "industry_business"
        else:
            label = _label_for_text(text, bool(tech_signals))
        score = 0.68 + min(0.12, 0.03 * len(ai_signals)) + min(0.08, 0.02 * len(tech_signals))
        if research_source:
            score = min(score, 0.76)
        if noise and not title_has_ai:
            score -= min(0.16, 0.04 * len(noise))
        return _result(
            is_ai_related=score >= AI_RELEVANCE_THRESHOLD,
            score=score,
            label=label,
            reason="curated_media_source_filter",
            signals=ai_signals + tech_signals or ([source_l] if trusted_source else []),
            noise=noise,
        )

    has_ai = contains_meaningful_ai_signal(text)
    has_broad_ai = contains_any_keyword(text, list(BROAD_AI_TERMS)) or EN_SIGNAL_RE.search(text) is not None
    has_tech = bool(tech_signals)

    if not (has_ai or (has_broad_ai and has_tech)):
        return _result(
            is_ai_related=False,
            score=(0.32 if has_broad_ai else 0.0) + (0.08 if has_tech else 0.0),
            label="not_ai",
            reason="missing_meaningful_ai_signal",
            signals=ai_signals + tech_signals,
            noise=noise,
        )

    if contains_any_keyword(text, COMMERCE_NOISE_KEYWORDS) and not has_ai:
        return _result(
            is_ai_related=False,
            score=0.25,
            label="commerce_noise",
            reason="commerce_noise_without_strong_ai_signal",
            signals=ai_signals + tech_signals,
            noise=noise,
        )

    if contains_any_keyword(text, NOISE_KEYWORDS) and not has_ai:
        return _result(
            is_ai_related=False,
            score=0.25,
            label="noise",
            reason="noise_without_strong_ai_signal",
            signals=ai_signals + tech_signals,
            noise=noise,
        )

    score = (0.52 if has_ai else 0.34) + min(0.18, 0.04 * len(ai_signals)) + min(0.12, 0.03 * len(tech_signals))
    if noise:
        score -= min(0.18, 0.04 * len(noise))
    if has_broad_ai and has_tech and not has_ai:
        score = max(score, AI_RELEVANCE_THRESHOLD)
    if has_ai:
        score = max(score, AI_RELEVANCE_THRESHOLD)

    return _result(
        is_ai_related=True,
        score=score,
        label=_label_for_text(text, has_tech),
        reason="matched_ai_signal" if has_ai else "matched_broad_ai_plus_tech_signal",
        signals=ai_signals + tech_signals,
        noise=noise,
    )


def infoq_technical_signal(title):
    return bool(re.search(r"(?:稀疏|sparse).{0,8}MoE|JiuwenAgentOS|openJiuwen|"
                          r"(?:谷歌|Google).{0,25}TPU|TPU.{0,15}(?:推理|推論|Sync)|"
                          r"JetBrains.{0,40}(?:代码|程式|開發|开发).{0,20}Agent|"
                          r"编[码碼]智能体|代理.{0,16}MCP", title, re.I))


def _admission(record: dict[str, Any]) -> dict[str, Any]:
    base = _score_base_ai_relevance(record)
    if (record.get("infoq_technical_feed") is True and record.get("site_id") == "opmlrss"
            and urlparse(str(record.get("url") or "")).hostname in {"infoq.cn", "www.infoq.cn"}
            and base["label"] not in {"unsafe_content", "tutorial_excluded"}
            and infoq_technical_signal(str(record.get("title_original") or record.get("title") or ""))):
        return _result(is_ai_related=True, score=max(base["score"], AI_RELEVANCE_THRESHOLD),
                       label="industry_business", reason="infoq_ai_engineering",
                       signals=base["signals"], noise=base["noise"])
    if not runtimewire_article_allowed(record):
        return _result(is_ai_related=False, score=0, label="source_scope_drop",
                       reason="runtimewire_article_only")
    policy = platform_event_decision(record)
    if policy.applies and not policy.admitted:
        return _result(is_ai_related=False, score=0.15, label="source_scope_drop",
                       reason=policy.reason)
    if policy.admitted and base["label"] not in {"unsafe_content", "tutorial_excluded", "source_scope_drop"}:
        return _result(is_ai_related=True, score=max(AI_RELEVANCE_THRESHOLD, base["score"]),
                       label="industry_business", reason=policy.reason,
                       signals=base["signals"], noise=base["noise"])
    if base["reason"] in {
            "matched_ai_signal", "matched_broad_ai_plus_tech_signal", "missing_meaningful_ai_signal",
            "curated_media_source_filter", "curated_media_requires_ai_title_or_trusted_ai_feed"}:
        title = str(record.get("title_original") or record.get("title") or "")
        summary = str(record.get("summary") or "")
        if personnel_change(title, summary):
            return _result(is_ai_related=True, score=max(AI_RELEVANCE_THRESHOLD, base["score"]),
                           label="industry_business", reason="named_ai_personnel_change",
                           signals=base["signals"], noise=base["noise"])
    return base


# Match subjects to actions in the article, never to its feed name or URL.
TOPICS = {
    "benchmark": (
        r"語音轉文字|語音辨識|影像轉影片|文字轉影片|影片模型|模型頁面|推論模型|語言模型|模型评测|"
        r"\b(?:ASR|LLM|speech to speech|speech recognition|image[ -]to[ -]video|text[ -]to[ -]video)\b|"
        r"機器學習|机器学习|AI 模型|AI (?:models?|agents?)|(?:Claude|GPT|Gemini|Qwen|Llama|DeepSeek|GLM)\b",
        r"評測|评测|基準測試|基准测试|排名|排行榜|詞錯誤率|benchmark|leaderboard|word error rate|index.{0,12}得分",
    ),
    "model_access": (
        r"開放權重|开放权重|開源模型|开源模型|語言模型|语言模型|模型.{0,8}(?:定價|費率)|"
        r"\b(?:Mistral|Hy|Qwen|GLM|DeepSeek|Gemini|Claude|GPT|Grok|Llama)[ -]?\d|"
        r"\b(?:language model|open[ -]weight model|inference API|LLM)\b",
        r"半價|半价|[折降]價|降价|\d\s*折|免費使用|免费使用|調價|漲價|降費|每百萬\s*tokens?|"
        r"收費|收费|price cut|price drop|half[ -]price|free to use|per million tokens|% off",
    ),
    "generation_api": (
        r"3D Generation|生成\s*(?:3D|影片|圖像|音訊)|文生圖|圖生影片|(?:video|image|audio) generation",
        r"(?:推出|發布|发布|新增|開放|上線|launch\w*|introduc\w*).{0,45}API|API.{0,15}(?:推出|發布|開放|上線|available)",
    ),
    "coding_agent": (
        r"程式(?:碼)?(?:編寫|設計)代理|編碼代理|编程智能体|coding agent|程式碼代理",
        r"偵錯|函式庫|執行環境|工具鏈|harness|效能提升|新增支援|debug|runtime|toolchain",
    ),
}
RESULT = re.compile(
    r"得分\s*\d|錯誤率.{0,10}\d|\d+\s*分(?!鐘|钟)|(?:排名|暫居|位居|排行榜.{0,8})第\s*[一二三四五六七八九十\d]+|"
    r"\b(?:miss|fail|solve|pass)(?:es|ed|s)?\s+(?:(?:nearly|about|over)\s+)?"
    r"(?:\d+(?:\.\d+)?%|(?:a|one|two) (?:half|thirds?|quarters?)\b)|"
    r"rank(?:s|ed)?\s+(?:#?\d|first|second|third)|scor(?:e[sd]?|ing)\s+\d", re.I)
CHANGE = re.compile(
    r"推出|發布|发布|新增|開放|上線|支援|重置|重設|停用|現可|now works with|launch(?:es|ed)?|"
    r"introduc(?:es|ed)|releases?|adds? support|rolls? out|deprecat\w+", re.I)
PRODUCT = re.compile(r"(?<![a-z])(?:API|MCP)(?![a-z])|模型|額度|配額|點數|token|agent|代理|model|ChatGPT|Copilot", re.I)
TENTATIVE = re.compile(r"使用者回報|用戶回報|傳聞|據傳|可能推出|將採用|rumou?red|reportedly|might launch", re.I)


def article_topic(title, summary):
    # At least one half must be in the headline. A passing mention in a
    # roundup's body should not qualify an unrelated headline.
    for topic, (subject, action) in TOPICS.items():
        if ((re.search(subject, title, re.I) and re.search(action, title + " " + summary, re.I))
                or (re.search(action, title, re.I) and re.search(subject, summary, re.I))):
            return topic
    if (re.search(r"\d+(?:\.\d+)?\s*[兆億亿萬万]\s*[個个]?[參参][數数]", title)
            and "模型" in title and re.search(r"預訓練|预训练|活躍參數|活跃参数", summary)):
        return "model_scale"
    # Require a headline about the model/run and a concrete testing condition.
    if re.search(r"\b(?:models?|chatbot|\d+(?:\.\d+)?\s*(?:B|GB))\b|模型|"
                 r"runs? on.{0,24}(?:graphics cards?|GPU)|單卡運行|单卡运行", title, re.I):
        text = title + " " + summary
        model = re.search(
            r"\b(?:coding|language|reasoning|decision|speech-to-text|chat|open-weights?|"
            r"\d+(?:\.\d+)?-billion-parameter(?: open)?|\d+(?:\.\d+)?[bm]) models?\b|"
            r"程式碼模型|語言模型|语言模型|推理模型|推論模型|\d+(?:\.\d+)?[BM] ?模型", text, re.I)
        tested = re.search(r"\b(?:tested|benchmarked|timed|measured|(?:I|we) (?:ran|gave))\b|"
                           r"實測|实测|測速|测速", text, re.I)
        condition = re.search(r"\b(?:graphics cards?|GPU|VRAM|tokens?/s|[a-z]+-bench)\b|"
                              r"\bagainst\b.{0,80}\b(?:speech|audio|coding tasks|exam questions)\b|"
                              r"顯示卡|顯卡|显卡|單卡|单卡|每秒生成", text, re.I)
        if model and tested and condition:
            return "model_test"
    return None


CONSUMER_DEVICE = re.compile(
    r"汽車|汽车|新車|新车|車款|车款|車型|车型|電動車|电动车|轎車|轿车|休旅車|座艙|座舱|"
    r"手機|手机|耳機|耳机|眼鏡|眼镜|電視|电视|家電|家电|冰箱|洗衣機|洗衣机|手錶|手表|筆電|笔记本电脑|"
    r"SUV|(?<![a-z0-9])(?:cars?|sedans?|EV|vehicles?|smartphones?|phones?|laptops?|smartwatches|"
    r"smartwatch|headphones?|earbuds|smart glasses|TVs?|refrigerators?)(?![a-z0-9])", re.I)
DEVICE_FEATURE = re.compile(
    r"搭載|搭载|配備|配备|內建|内置|加持|標配|标配|首搭|"
    r"亮相|上市|預訂|预订|預購|预购|預售|预售|開賣|开售|首賣|搶購|抢购|"
    r"AI\s*(?:功能|定義|定义|賦能|赋能|手機|手机|眼鏡|眼镜|汽車|汽车)|"
    r"(?:擁有|拥有|帶有|带有|具備|具备|有|支援|支持|導入|引入|接入|整合|新增).{0,12}(?:AI\s*(?:功能|助理|助手)|語音助手|語音助理|语音助手)|"
    r"\b(?:with|gets?|adds?|features?|featuring)\s+(?:an? |new |built.in )*(?:AI|ChatGPT|Gemini|Copilot)\b|"
    r"\b(?:powered by|equipped with|built.in|pre[- ]?orders?|goes on sale|AI.powered|AI.enabled)\b", re.I)
TECHNICAL_DETAIL = re.compile(
    r"(?:推理|推論|推断|辨識|识别|偵測|检测|inference|recognition).{0,22}"
    r"\d+(?:\.\d+)?\s*(?:%|毫秒|ms\b|tokens?/s)|"
    r"模型架構|模型架构|訓練資料|训练数据|模型量化|模型蒸餾|模型蒸馏|"
    r"model architecture|model quantization|training data|"
    r"(?:開源|开源|釋出|公開|发布|推出|releases?|open.sourc\w*).{0,24}"
    r"(?:模型權重|模型权重|資料集|数据集|model weights|dataset|推論引擎|推理引擎)", re.I)


def is_device_feature_only(title, text, topic):
    """Distinguish a consumer product feature from a change to AI itself."""
    if not (CONSUMER_DEVICE.search(title) and DEVICE_FEATURE.search(title)):
        return False
    if re.search(r"手機版|手机版|行動版|移動版|mobile app|隱私|隐私|privacy|收購|收购|"
                 r"自研.{0,10}模型|端[側侧]多模[態态]|自動駕駛|自动驾驶|autonomous driving", title, re.I):
        return False
    if TECHNICAL_DETAIL.search(text) or (topic == "benchmark" and RESULT.search(text)):
        return False
    if topic in {"model_access", "generation_api"} or analysis_signal(title, text):
        return False
    return True


def analysis_signal(title, text):
    """Require both a subject and substantive detail in the supplied copy."""
    def match(pattern, value=text):
        return re.search(pattern, value, re.I)

    if (match(r"workflow|how .{1,90}works?\b|工作流程|工作方式|開發流程|开发流程", title)
            and match(r"code reviews?|independent sessions|auto mode|task delegation|"
                      r"程式碼審查|代码审查|平行任務|並行任務|任務分派|任务分配")):
        return "workflow"
    if (match(r"MCP|API|協定|协议|protocol", title)
            and match(r"協作|协作|互動|交互|interoperab|integrat")
            and match(r"案例|為例|为例|情境|流程|case study|walkthrough|example")):
        return "integration"
    if (match(r"AI detectors?|AI 偵測|AI 检测|生成內容偵測|生成内容检测", title)
            and match(r"rewrit|watermark|改寫|改写|浮水印|水印|辨識生成")):
        return "detection"
    if (match(r"personal data|個人資料|个人信息|個人化|personaliz", title)
            and match(r"search results|搜尋結果|搜索结果")
            and match(r"turned off|temporary chat|關閉|关闭|暫時聊天")):
        return "personalization"
    if (match(r"AI agents?|AI 代理|智能体", title)
            and match(r"study|researchers|研究團隊|研究人员")
            and match(r"failed (?:almost|nearly) every|幾乎全部失敗|几乎全部失败")
            and match(r"humans? (?:completed|succeeded)|人類完成|人类完成")):
        return "agent_evaluation"
    if (match(r"\bvs\.? |比較|对比|對比|compar(?:e|ison)|head.to.head", title)
            and match(r"tokens?|推理|推論|延遲|延迟|latency|benchmark|評測|评测|準確率|准确率")
            and match(r"\$\s*\d|\d+(?:\.\d+)?\s*(?:%|ms\b|毫秒|美元|tokens?/s)|每百萬.{0,20}\d")):
        return "comparison"
    if (match(r"漏洞|外洩|泄露|資安|攻击|攻擊|vulnerabilit|breach|cyberattack", title)
            and match(r"CVE-\d{4}-\d+|修補|修复|受影響版本|受影响版本|affected versions?|patched|"
                      r"\d[\d,]*\s*(?:accounts|users|個帳號|名用戶|名用户)")):
        return "security_incident"
    return None


def concrete_update(title, text):
    """Identify specific changes without treating a report as a confirmed release."""
    def match(pattern, value=text):
        return re.search(pattern, value, re.I)

    if (match(r"模型頁面|模型页面|模型比較|模型对比|模型評測|模型评测|model (?:pages?|comparison|rankings?)", title)
            and match(r"新增|加入|納入|纳入|adds?\b|added|integrat\w+", title)
            and match(r"基準測試|基准测试|評測指標|评测指标|benchmarks?|evaluation metrics?")
            and match(r"(?:比較|排名|排行|對比|对比|compare|rankings?)|[a-z]+bench\b")):
        return "benchmark_tool_update"

    if not match(r"Claude|GPT|Gemini|Grok|Qwen|DeepSeek|Llama|Mistral|Codex|Copilot|"
                 r"AI\s*(?:代理|助手|助理|模型|agents?|models?)|語言模型|语言模型|大模型|\bLLMs?\b", title):
        return None
    if (match(r"將採用|将采用|預告|預計|预计|will (?:use|adopt)|plans? to", title)
            and match(r"\d+(?:\.\d+)?\s*(?:[BT](?![a-z])|億|亿|兆|billion|trillion)")
            and match(r"循環模型|循环模型|稀疏|混合專家|混合专家|\b(?:MoE|recurrent|looped|transformer)\b")
            and match(r"推出|發布|发布|上線|上线|beta|launch|release", title)):
        return "model_preview"

    if not match(r"使用者回報|用戶回報|用户反馈|用户报告|開發者回報|开发者反馈|"
                 r"(?:users?|developers?) (?:report|say|claim)|reports? of", title):
        return None
    if (match(r"悄悄|擅自|未告知|未經允許|未经允许|未經授權|意外|silently|without (?:warning|permission)|unexpectedly")
            and match(r"(?:刪除|删除|移除|覆寫|覆盖|delet\w*|remov\w*|overwr\w*).{0,30}"
                      r"(?:工作內容|工作内容|檔案|文件|程式碼|代码|資料|数据|files?|code|work\b|data\b)")):
        return "reported_work_loss"
    if (match(r"現在|现在|原本|更新後|更新后|推出後|推出后|不再|now\b|no longer|after (?:an? |the )?update")
            and match(r"(?:拒絕|拒绝|無法|无法|不再|refus\w*|cannot|can't|no longer).{0,20}"
                      r"(?:創作|创作|生成|匯出|导出|讀取|读取|編輯|编辑|執行|执行|generat\w*|export|read|edit|run|creat\w*)"
                      r".{0,24}(?:檔案|文件|程式|代码|音樂|音乐|樂譜|乐谱|圖片|图片|圖像|图像|影片|视频|"
                      r"\b(?:MIDI|PDF|CSV|JSON|files?|code|scripts?|music|images?|videos?)\b)")):
        return "reported_capability_loss"
    return None


STOCK_QUOTE_TITLE = re.compile(
    r".*\S\s+\([A-Z0-9][A-Z0-9.-]{0,19}\)\s*\|\s*Stock Price & Latest News"
    r"(?:\s+[-–—]\s+(?P<publisher>[^|]+))?", re.I)


def is_stock_quote_page(title: str, summary: str, publisher: str) -> bool:
    """Only discard a quote template when the entire summary echoes it."""
    title = unicodedata.normalize("NFKC", title).strip()
    match = STOCK_QUOTE_TITLE.fullmatch(title)
    if not match or not summary:
        return False
    suffix = match["publisher"]
    if suffix and (not isinstance(publisher, str)
                   or suffix.casefold() != unicodedata.normalize("NFKC", publisher).strip().casefold()):
        return False
    # Feed summaries often omit the dash before the publisher.
    def words(text):
        return re.findall(r"[^\W_]+", text.casefold())

    return words(title) == words(unicodedata.normalize("NFKC", summary))


def assess_article(record):
    """Return the source admission result and the common article assessment."""
    base = _admission(record)
    if not base["is_ai_related"] and base["reason"] not in {
            "curated_media_requires_ai_title_or_trusted_ai_feed", "missing_meaningful_ai_signal"}:
        return base, base
    title = str(record.get("title_original") or record.get("title") or "")
    summary = str(record.get("summary") or "")
    publisher = record.get("publisher")
    name = publisher.get("name", "") if isinstance(publisher, dict) else ""
    if is_stock_quote_page(title, summary, name):
        return base, _result(is_ai_related=False, score=0.15, label="commerce_noise",
                             reason="stock_quote_page", noise=["stock_quote_page"])
    summary = summary[:320]
    topic = article_topic(title, summary)
    text = title + " " + summary
    if is_device_feature_only(title, text, topic):
        return base, _result(is_ai_related=False, score=0.15, label="commerce_noise",
                             reason="incidental_ai_feature", noise=["incidental_ai_feature"])
    update = concrete_update(title, text)
    if not base["is_ai_related"] and not (topic or update):
        return base, base

    ai = matched_keywords(title, AI_KEYWORDS)
    tech = matched_keywords(title, TECH_KEYWORDS)
    noise = matched_keywords(title, NOISE_KEYWORDS + COMMERCE_NOISE_KEYWORDS)
    if re.search(r"(?<![a-z0-9])AI(?![a-z0-9])", title, re.I):
        ai.append("ai")
    # Nested terms such as 具身智慧 and 具身 describe one signal.
    terms = set(ai + tech)
    signals = sorted(k for k in terms if not any(k != other and k in other for other in terms))
    ai = [k for k in ai if k in signals]
    tech = [k for k in tech if k in signals and k not in ai]
    # One score for every admitted publisher. Count the subject once even
    # when the headline repeats the same keyword or lists many model names.
    score = AI_RELEVANCE_THRESHOLD
    if ai or topic or update:
        score += .04
    score += .02 * min(2, max(0, len(ai) - 1)) + .02 * min(2, len(tech))
    if topic and topic not in signals:
        signals.append(topic)
    if update:
        signals.append(update)
        score += .06
    elif not TENTATIVE.search(title):
        detail = analysis_signal(title, text) if ai or topic else None
        if detail:
            signals.append(detail)
            score += .06
        elif topic == "benchmark":
            if RESULT.search(text):
                score += .06
        elif topic in {"model_access", "generation_api"}:
            score += .06
        elif topic == "coding_agent":
            if re.search(r"偵錯|debug|提升.{0,12}\d|從\s*\d+\s*分", text, re.I):
                score += .06
        elif ai and CHANGE.search(title) and PRODUCT.search(title):
            score += .06
        elif ai and re.search(r"\b(?:new|latest) (?:AI |language )?model\b|新一代.{0,12}模型", title, re.I):
            score += .06
        elif ai and re.search(r"\d[\d,.]*\s*(?:%|個漏洞|個高風險|million|billion)", title, re.I):
            score += .04
    if ai and re.search(r"(?:^|[^\w])(?:requires?|waive|bans?)\b|強制|禁止|終止", title, re.I):
        score += .04
    score = max(AI_RELEVANCE_THRESHOLD, score - min(.16, .04 * len(noise)))
    return base, _result(is_ai_related=True, score=score, label=(
        base["label"] if base["is_ai_related"] else _label_for_text(title.lower(), bool(tech))),
        reason="article_" + (update or topic) if update or topic else base["reason"], signals=signals, noise=noise)


def score_ai_relevance(record: dict[str, Any]) -> dict[str, Any]:
    return assess_article(record)[1]


def is_ai_related_record(record: dict[str, Any]) -> bool:
    return bool(score_ai_relevance(record)["is_ai_related"])


def add_ai_relevance_fields(record: dict[str, Any]) -> dict[str, Any]:
    relevance = score_ai_relevance(record)
    out = dict(record)
    out["ai_is_related"] = relevance["is_ai_related"]
    out["ai_score"] = relevance["score"]
    out["ai_label"] = relevance["label"]
    out["ai_relevance_reason"] = relevance["reason"]
    out["ai_signals"] = relevance["signals"]
    out["ai_noise"] = relevance["noise"]
    return out
