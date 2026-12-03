"""Shared scope and conservative overlap rules for the AWS English RSS trial."""
from datetime import timedelta, timezone
import re
from urllib.parse import urlsplit


SITE_ID = "official_ai"
SOURCE_ID = "aws_news_en"
SOURCE_NAME = "AWS News (English)"
FEED_URL = "https://aws.amazon.com/about-aws/whats-new/recent/feed/"
HOME_URL = "https://aws.amazon.com/new/"
_ENGLISH_ARTICLE = re.compile(r"/about-aws/whats-new/\d{4}/(?:0[1-9]|1[0-2])/[a-z0-9][a-z0-9-]*/?")
_SCOPE = re.compile(
    r"^(?:Amazon (?:Bedrock\b|Ergo\b|SageMaker(?: AI)? (?:JumpStart|HyperPod)\b)"
    r"|AWS (?:Greenlight|AI Factories|Agent Registry)\b|Claude Managed Agents for Amazon Bedrock\b"
    r"|Daybreak .* on Amazon Bedrock\b|Reintroducing AWS Amplify\b)", re.I,
)
_DAYBREAK = re.compile(r"\b(?:Daybreak|GPT[- ]6 Cyber)\b", re.I)
_AVAILABILITY = re.compile(
    r"\b(?:available|availability|launch(?:es|ed)?|deploy(?:s|ed|ment)?|preview)\b|引進|引进|上架|上線|上线|開放|开放",
    re.I,
)
_ON_PREMISES = re.compile(r"on[- ]premises?|data cent(?:er|re)s?|地端|本地部署|資料中心|数据中心", re.I)
_WORD = re.compile(r"\w+", re.UNICODE)


def enabled(until, now):
    # This date is exclusive in Taipei.
    return until is not None and now.astimezone(timezone(timedelta(hours=8))).date() < until


def is_trial(record):
    return record.get("site_id") == SITE_ID and record.get("source") == SOURCE_NAME


def announcement_url(value, *, localized=False):
    try:
        url = urlsplit(str(value or ""))
    except ValueError:
        return None
    if url.scheme != "https" or url.netloc != "aws.amazon.com":
        return None
    path = url.path
    if localized and path.startswith("/cn/"):
        path = path[3:]
    if _ENGLISH_ARTICLE.fullmatch(path):
        return f"https://aws.amazon.com{path.rstrip('/')}/"
    return None


def in_scope(title):
    return bool(_SCOPE.match(title.strip("\u200b ")))


def overlaps(candidate, other, candidate_time, other_time):
    official = announcement_url(candidate.get("url"))
    if not official:
        return False
    if official == announcement_url(other.get("url"), localized=True):
        return True
    if not candidate_time or not other_time or abs(candidate_time - other_time) > timedelta(hours=24):
        return False
    candidate_title = candidate.get("title_original") or candidate.get("title") or ""
    title = other.get("title_original") or other.get("title") or ""
    # A syndicated headline can confirm overlap without a shared link.
    words = _WORD.findall(candidate_title.casefold())
    if len(words) >= 6 and words == _WORD.findall(title.casefold()):
        return True
    # Known announcements whose English source and press headlines differ.
    # Require both the subject and what changed, using native text only.
    native = f"{title} {other.get('summary') or ''}"
    if official.endswith("/openai-daybreak-red-6-cyber-blue-6-sol-luna-on-amazon-bedrock/"):
        return bool(_DAYBREAK.search(title) and _AVAILABILITY.search(title) and "bedrock" in native.casefold())
    if official.endswith("/ai-factories-frontiermodels-on-premises/"):
        return bool("ai factories" in native.casefold() and re.search(r"\b(?:Claude|OpenAI)\b", native, re.I)
                    and _ON_PREMISES.search(title))
    return False
