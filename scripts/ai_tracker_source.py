"""AI Tracker public RSS scope and reviewed topic exceptions."""
import re
from email.utils import parsedate_to_datetime
from datetime import timezone

ENABLED = True
ROOT = "https://ai-tracker.rootstudio.io/zh-tw/news/"
RSS = ROOT + "feed.xml"
ARTICLE = re.compile(re.escape(ROOT) + r"[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9-]+/?")

FEED = {"source_id": "ai_tracker", "title": "AI Tracker", "xml_url": RSS,
        "html_url": ROOT.rstrip("/"), "max_entries": 30}


def is_tracker(row):
    return row.get("site_id") == "curated_media" and row.get("source") == FEED["title"]


def published_at(entry):
    try:
        value = parsedate_to_datetime(entry.get("published") or entry.get("pubDate") or "")
        return value.astimezone(timezone.utc) if value.tzinfo else None
    except (TypeError, ValueError, IndexError, OverflowError):
        return None


# Match a subject and an event together. A publisher name alone is insufficient.
TOPICS = {
    "benchmark": (
        r"語音轉文字|語音辨識|影像轉影片|文字轉影片|\bASR\b|影片模型|模型頁面|推論模型|語言模型",
        r"評測|基準測試|排名|排行榜|詞錯誤率|benchmark",
    ),
    "model_access": (
        r"開放權重|開源模型|語言模型|推論模型|模型.{0,8}(?:定價|費率)|\b(?:Mistral|Hy|Qwen|GLM|DeepSeek)[ -]?\d",
        r"半價|[折降]價|\d\s*折|免費使用|調價|漲價|降費|每百萬\s*tokens?",
    ),
    "generation_api": (
        r"3D Generation|生成\s*(?:3D|影片|圖像|音訊)|文生圖|圖生影片",
        r"(?:推出|發布|新增|開放|上線).{0,45}API|API.{0,15}(?:推出|發布|開放|上線)",
    ),
    "coding_agent": (
        r"程式(?:碼)?(?:編寫|設計)代理|編碼代理|coding agent|程式碼代理",
        r"偵錯|函式庫|執行環境|工具鏈|harness|效能提升|新增支援",
    ),
}


def tracker_topic(title, summary):
    text = f"{title} {summary}"
    for topic, (subject, event) in TOPICS.items():
        if re.search(subject, text, re.I) and re.search(event, text, re.I):
            return topic
    return None


def supplement(item, base):
    if (base["is_ai_related"] or item["site_id"] != "curated_media"
            or item.get("source_id") != "ai_tracker" or not ARTICLE.fullmatch(item.get("url") or "")
            or base["reason"] != "curated_media_requires_ai_title_or_trusted_ai_feed"):
        return None
    return tracker_topic(item["title"], item["summary"])
