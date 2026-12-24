"""Read material Claude Code changes from one page of official GitHub releases."""

from datetime import datetime, timedelta
import json
import re
from time import monotonic


SOURCE_ID = "claude_code_releases"
SOURCE_NAME = "GitHub 公開版本公告（Claude Code）"
# The original feed label is part of permanent article IDs.
LEGACY_SOURCE_NAME = "Claude Code Releases"
RELEASE_URL_PREFIX = "https://github.com/anthropics/claude-code/releases/tag/"
PAGE_SIZE = 8
API_URL = f"https://api.github.com/repos/anthropics/claude-code/releases?per_page={PAGE_SIZE}"
MAX_BYTES = 1_000_000
MAX_AGE = timedelta(days=7)

_STABLE_TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")
_TITLE_VERSION = re.compile(r"\bclaude\s+code\s+v?([0-9]+\.[0-9]+\.[0-9]+)(?![a-z0-9_.-])", re.I)
_PUBLISHED_AT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
_CHANGE = re.compile(
    r"^(?:added|introduced|enabled|disabled|removed|deprecated|changed|raised|lowered|"
    r"switched|restored|updated|now (?:allows|requires|supports|uses))\b", re.I,
)
_MATERIAL = re.compile(
    r"\b(?:agents?|workflows?|skills?|hooks?|mcp|plugins?|approvals?|permissions?|"
    r"polic(?:y|ies)|trust|sandbox(?:ing)?|authentication|sign.in|oauth|oidc|tools?|"
    r"code review|models?|billing|pricing|spend limit|quotas?|"
    r"bedrock|foundry|compatibility|windows|linux|macos)\b|`/(?:code-review|plugin|tasks)\b", re.I,
)
_ROUTINE = re.compile(
    r"\b(?:typos?|wording|spacing|tooltips?|cosmetic|icons?|colors?|themes?|footers?|"
    r"status (?:text|label|message)|error (?:text|message|code)|"
    r"(?:dependencies|dependency versions?)|(?:notice|warning) that (?:says|shows|tells))\b", re.I,
)
_CRITICAL_FIX = re.compile(
    r"\b(?:CVE-[0-9]{4}-[0-9]+|security vulnerabilit(?:y|ies)|"
    r"(?:authentication|authorization|permission|sandbox) bypass|"
    r"privilege escalation|credential leak|data loss|double billing|overcharging)\b", re.I,
)
_FIX = re.compile(r"^(?:fixed|patched|addressed|resolved)\b", re.I)


def is_release_url(url: str) -> bool:
    return url.startswith(RELEASE_URL_PREFIX) and bool(_STABLE_TAG.fullmatch(url[len(RELEASE_URL_PREFIX):]))


def version_in_title(title: str) -> str | None:
    match = _TITLE_VERSION.search(title)
    return match[1] if match else None


def release_summary(notes: str) -> str:
    """Select up to three material notes, with critical fixes first."""
    critical, features = [], []
    fence = None
    for line in notes.splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            token = marker[1]
            if fence is None:
                fence = token
            elif token.startswith(fence):
                fence = None
            continue
        if fence is not None or not line.startswith(("- ", "* ")):
            continue
        note = " ".join(line[2:].split())
        if len(note) > 320 or _ROUTINE.search(note):
            continue
        material_change = _CHANGE.match(note) and _MATERIAL.search(note)
        critical_fix = _FIX.match(note) and _CRITICAL_FIX.search(note)
        if not (material_change or critical_fix):
            continue
        plain = re.sub(r"\[([^\]]+)\]\((?:https?://)?[^\s)]+\)", r"\1", note).replace("`", "").replace("**", "")
        if not plain.endswith((".", "!", "?")):
            plain += "."
        (critical if critical_fix else features).append(plain)
    return " ".join(list(dict.fromkeys(critical + features))[:3])


def parse_releases(content: bytes, now: datetime) -> list[dict]:
    releases = json.loads(content)
    if not isinstance(releases, list) or len(releases) > PAGE_SIZE:
        raise ValueError("invalid_claude_code_release_page")

    eligible = []
    seen_ids = set()
    seen_tags = set()
    for release in releases:
        if not isinstance(release, dict) or any(type(release.get(flag)) is not bool for flag in ("draft", "prerelease")):
            raise ValueError("invalid_claude_code_release_flags")
        if release["draft"] or release["prerelease"]:
            continue
        release_id, tag = release.get("id"), release.get("tag_name")
        url, published = release.get("html_url"), release.get("published_at")
        notes = release.get("body")
        if (type(release_id) is not int or release_id <= 0 or not isinstance(tag, str)
                or not isinstance(url, str) or not is_release_url(url) or url != RELEASE_URL_PREFIX + tag
                or not isinstance(published, str) or not _PUBLISHED_AT.fullmatch(published)
                or not isinstance(notes, str) and notes is not None):
            raise ValueError("invalid_claude_code_release_fields")
        published_at = datetime.fromisoformat(published)
        if not now - MAX_AGE <= published_at <= now or release_id in seen_ids or tag in seen_tags:
            continue
        seen_ids.add(release_id)
        seen_tags.add(tag)
        summary = release_summary(notes or "")
        if summary:
            eligible.append({"title": f"Claude Code {tag}", "url": url, "published_at": published_at,
                             "summary": summary})
    return sorted(eligible, key=lambda row: row["published_at"], reverse=True)


def fetch_releases(session, now: datetime) -> list[dict]:
    deadline = monotonic() + 16
    response = session.get(API_URL, timeout=(4, 8), stream=True, allow_redirects=False,
                           headers={"Accept": "application/vnd.github+json"})
    try:
        response.raise_for_status()
        mime = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if response.status_code != 200 or mime not in {"application/json", "application/vnd.github+json"}:
            raise ValueError("invalid_claude_code_release_response")
        content = bytearray()
        for chunk in response.iter_content(16_384):
            if monotonic() > deadline:
                raise TimeoutError("claude_code_release_deadline")
            if len(content) + len(chunk) > MAX_BYTES:
                raise ValueError("claude_code_release_response_too_large")
            content.extend(chunk)
        return parse_releases(content, now)
    finally:
        response.close()
