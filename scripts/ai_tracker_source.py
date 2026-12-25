"""AI Tracker public RSS scope and timestamps."""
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
