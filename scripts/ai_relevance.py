#!/usr/bin/env python3
"""Explainable AI relevance scoring for news records."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

try:
    from . import ai_tracker_source
except ImportError:  # direct script execution
    import ai_tracker_source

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

SOURCE_PRIORS = {
    "official_ai": 0.35,
    "curated_media": 0.18,
    "opmlrss": 0.15,
    "xapi": 0.15,
    "socialdata_x": 0.15,
    "tw_media": 0.15,
    "kr36_ai": 0.1,
    "juya_daily": 0.1,
    "llm_stats_models": 0.1,
    "llm_rumors": 0.1,
    "runtimewire": 0.1,
}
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
    source_prior = SOURCE_PRIORS.get(site_id, 0.0)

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
                score=source_prior + (0.28 if title_has_broad_ai else 0.0),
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
        base = 0.58 if trusted_source else 0.5
        score = source_prior + base + min(0.12, 0.03 * len(ai_signals)) + min(0.08, 0.02 * len(tech_signals))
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
            score=source_prior + (0.32 if has_broad_ai else 0.0) + (0.08 if has_tech else 0.0),
            label="not_ai",
            reason="missing_meaningful_ai_signal",
            signals=ai_signals + tech_signals,
            noise=noise,
        )

    if contains_any_keyword(text, COMMERCE_NOISE_KEYWORDS) and not has_ai:
        return _result(
            is_ai_related=False,
            score=0.25 + source_prior,
            label="commerce_noise",
            reason="commerce_noise_without_strong_ai_signal",
            signals=ai_signals + tech_signals,
            noise=noise,
        )

    if contains_any_keyword(text, NOISE_KEYWORDS) and not has_ai:
        return _result(
            is_ai_related=False,
            score=0.25 + source_prior,
            label="noise",
            reason="noise_without_strong_ai_signal",
            signals=ai_signals + tech_signals,
            noise=noise,
        )

    score = source_prior + (0.52 if has_ai else 0.34) + min(0.18, 0.04 * len(ai_signals)) + min(0.12, 0.03 * len(tech_signals))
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


def score_ai_relevance(record: dict[str, Any]) -> dict[str, Any]:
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
    if ai_tracker_source.ENABLED and ai_tracker_source.is_tracker(record):
        ingress = record.get("ingress") or {}
        if ingress.get("feed_url") == ai_tracker_source.RSS:
            topic = ai_tracker_source.supplement({
                **record, "source_id": ingress.get("source_id"),
                "title": record.get("title_original") or record.get("title") or "",
                "summary": (record.get("summary") or "")[:320],
            }, base)
            if topic:
                return _result(is_ai_related=True, score=AI_RELEVANCE_THRESHOLD,
                               label=_label_for_text(record.get("title", ""), False),
                               reason="ai_tracker_" + topic, signals=[topic])
    return base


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
