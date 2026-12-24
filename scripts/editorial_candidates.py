"""Lulu's review queue, derived only from public active event material."""
import re
from urllib.parse import parse_qsl, unquote, urlsplit

try:
    from scripts import brief_events, evidence_policy, publisher_identity, signal_material
except ModuleNotFoundError:
    import brief_events, evidence_policy, publisher_identity, signal_material


# These describe what the text says. None establish the truth of the claim.
ATTRIBUTION = {
    "denial": r"\b(?:denies|denied|refutes?|disputes?|debunks?)\b|否認|澄清不實|駁斥",
    "no_comment": r"declined to comment|refused to comment|拒絕評論|不予置評",
    "negotiation": r"\b(?:in talks|in discussions|negotiat\w*|floats?|exploring a deal)\b|洽談|磋商|談判",
    "anonymous": r"people familiar|anonymous sources?|sources? (?:say|said|told)|知情人士|匿名消息",
    "reported": r"\breportedly\b|according to|citing sources|據報|據傳|消息指出|外媒報導|傳出",
    "speculation": r"\b(?:rumou?rs?|might|could (?:launch|release|acquire|sell|merge)|may launch|expected to)\b|傳聞|可能推出|傳出",
    "proposal": r"\b(?:plans? to|propos\w*|considering)\b|擬議|擬收購|計畫|考慮中",
}
TOPICS = {
    "business": r"\b(?:revenues?|earnings|targets?|valuation|funding|acquir\w*|merger|deals?|IPO|layoffs?|exclusive access)\b|營收|財報|估值|募資|併購|收購|裁員|獨家授權",
    "supply": r"\b(?:shipments?|export controls?|supply chain|embargo|export ban)\b|出貨|供應鏈|出口管制|禁售",
    "product": r"\b(?:launch\w*|releas\w*|unveil\w*|rolls? out|pricing|licens\w*|open weights)\b|推出|發布|上線|調價|授權條款",
    "rights_or_safety": r"\b(?:breach|privacy|data sharing|safeguards?|lawsuit|regulator\w*)\b|資安|隱私|資料分享|訴訟|監管",
}
ACTION = re.compile(r"\b(?:miss\w*|paus\w*|halts?|cuts?|rais\w*|acquir\w*|slowdown|bans?|"
                    r"ships?|breach|layoffs?|deal[s]?|surges?|drops?)\b|收購|併購|裁員|資安事件|外洩|"
                    r"調漲|下滑|激增|暫停|停用|停產|遭駭|遭鎖定|禁令|融資|募資", re.I)
SENSITIVE = re.compile(r"(?i)(?:token|secret|api[_-]?key|password|signature|access_key|sessionid|credential)\s*[=:]|\[redacted-")
BRIDGE = {"news.google.com", "www.google.com", "google.com"}


def matches(patterns, text):
    return [name for name, pattern in patterns.items() if re.search(pattern, text, re.I)]


def public_article(ref, annotation):
    policy = annotation["source_policy"]
    qualification = annotation["qualification"]
    if (not policy.get("allow_general") or policy["admission_status"] == "excluded"
            or qualification["scope"] != "in_scope" or evidence_policy.exclusion_reason(ref)):
        return None
    url, host = publisher_identity.public_url(ref.get("url"))
    if not url or SENSITIVE.search(unquote(unquote(url))):
        return None
    parsed = urlsplit(url)
    sensitive_keys = {"auth", "key", "sig", "token", "code", "password", "access_token", "session"}
    query_keys = {key.lower() for key, _ in parse_qsl(parsed.query, keep_blank_values=True)}
    if parsed.port not in (None, 80, 443) or query_keys & sensitive_keys:
        return None
    # Keep only navigable article references. Never publish feed configuration.
    publisher = annotation["publisher"]
    if host in BRIDGE:
        domain = publisher.get("domain")
        if not domain or domain in BRIDGE or publisher["status"] not in {"identified", "reported"}:
            return None
        _, host = publisher_identity.public_url("https://" + domain)
        if not host or host in BRIDGE or host != domain.lower():
            return None
    _, title, summary = signal_material.native(ref["source_material"])
    if not title.strip() or SENSITIVE.search(title):
        return None
    if SENSITIVE.search(summary):
        summary = ""
    text = title + "\n" + summary
    signals = matches(ATTRIBUTION, text)
    topics = matches(TOPICS, title)
    if signal_material.product_evidence.privacy_change(title, summary):
        topics.append("data_use")
    elif signal_material.product_evidence.evidence(title, summary) == "vertical":
        topics.append("product_update")
    if signals and not topics:
        topics = matches(TOPICS, summary[:400])
    core = qualification["core_evidence"]
    if any(e["status"] == "conflict" for e in core):
        signals.append("conflicting_material")
    if publisher["status"] == "conflict":
        signals.append("publisher_conflict")
    limited = (not summary or len(ref["source_material"].get("summary") or "") > 1600
               or summary.endswith(("…", "[…]", "..."))
               or any(e["status"] == "insufficient" for e in core))
    return {
        "article_id": ref["id"], "url": url, "domain": host,
        "published_at": ref.get("published_at"), "title": title, "summary": summary,
        **{k: ref[k] for k in ("source_published_at", "publication_time_basis") if k in ref},
        "publisher_status": publisher["status"], "publisher_kind": policy["publisher_kind"],
        "retrieval": "bridge" if parsed.hostname in BRIDGE else "article",
        "admission": policy["admission_status"], "signals": signals, "topics": topics,
        "core_kinds": [e["kind"] for e in core],
        "material": "limited" if limited else "available",
    }


def build(parent):
    projection = parent["brief_events"]
    governance = parent["publisher_governance"]
    stamp = parent["generated_at"]
    result = {"schema_version": 1, "generated_at": stamp, "window_hours": parent["window_hours"],
              "generation_id": governance.get("generation_id"), "status": "unavailable",
              "total_items": 0, "items": []}
    now = brief_events.parse(stamp)
    if (not now or governance["status"] != "ready" or projection["status"] not in {"ready", "recovered"}
            or governance["generated_at"] != stamp or projection["generated_at"] != stamp
            or governance["brief_generation_id"] != projection["generation_id"]):
        return result
    articles = {a["id"]: a for a in governance["articles"]}
    selected = set(governance["daily_selected_event_ids"])
    seen = set()
    items = []
    events = sorted(projection["events"], key=lambda e: e["brief_event_id"] not in selected)
    for event in events:
        start = brief_events.parse(event["effective_at"])
        end = brief_events.parse(event["expires_at"])
        if not event["eligible"] or not start or not end or not start <= now < end:
            continue
        sources = []
        for ref in event["sources"]:
            if ref["role"] != "active_phase" or ref["phase_id"] != event["active_phase_id"]:
                continue
            source = public_article(ref, articles[ref["id"]])
            if not source or source["url"] in seen:
                continue
            if any(s["url"] == source["url"] for s in sources):
                continue
            sources.append(source)
        if not sources:
            continue
        eid = event["brief_event_id"]
        reasons = set()
        if eid in selected:
            reasons.add("featured")
        for source in sources:
            if source["core_kinds"]:
                reasons.add("core_topic")
            reasons.update(source["topics"])
            if set(source["signals"]) & {"denial", "negotiation", "no_comment", "conflicting_material"}:
                reasons.add("claim_to_check")
        if not reasons:
            continue
        seen.update(s["url"] for s in sources)
        high_value = eid in selected or any(
            set(src["topics"]) & {"business", "supply", "rights_or_safety", "data_use"}
            and (ACTION.search(src["title"]) or src["signals"] or "data_use" in src["topics"])
            for src in sources)
        items.append({
            "event_id": eid, "phase_id": event["active_phase_id"],
            "effective_at": event["effective_at"], "expires_at": event["expires_at"],
            "priority": "Full" if high_value else "Brief",
            "review_reasons": sorted(reasons), "verification": "unverified", "sources": sources,
        })
    items.sort(key=lambda item: (item["priority"] == "Full", item["effective_at"], item["event_id"]), reverse=True)
    result.update(status="ready", total_items=len(items), items=items)
    return result
