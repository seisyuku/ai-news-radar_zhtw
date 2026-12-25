"""Resolve legacy AIBase URLs for archive identity and deduplication."""

import re
from urllib.parse import urlsplit


def aibase_article_key(url: str) -> str | None:
    """Match publisher IDs across old www and current news language URLs."""
    parsed = urlsplit(str(url or ""))
    if parsed.hostname not in {"aibase.com", "www.aibase.com", "news.aibase.com"}:
        return None
    match = re.fullmatch(r"/(?:zh|tw|en|zh-tw|zh-TW|zh_tw)?/?news/(\d+)/?", parsed.path)
    return match.group(1) if match else None
