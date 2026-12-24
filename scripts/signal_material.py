"""Native-material qualifications for D+, separate from the legacy matcher.

These bounded cues nominate reading material, not independently verified facts.
They never change general AI classification, source admission or event identity.
"""
from __future__ import annotations

import copy
import re

try:
    from scripts import publisher_governance as legacy, publisher_material as cues, ai_relevance, service_terms
except ModuleNotFoundError:  # direct generator invocation
    import publisher_governance as legacy
    import publisher_material as cues
    import ai_relevance
    import service_terms


try:
    from scripts import product_evidence
except ModuleNotFoundError:
    import product_evidence

INDUSTRY_LABELS = frozenset({"model_release", "ai_product_update", "industry_business",
    "infra_compute", "infrastructure", "developer_tool", "developer_tooling",
    "ai_tech", "agent_workflow"})
GENRE = legacy.rx(r"^(?:how\b|using\b|building\b|scaling\b|see\b|meet\b|turning\b)|"
    r"\b(?:tutorial|walkthrough|showcase|builders? (?:are|using)|"
    r"(?:our|my|we(?:'re| are)).{0,35}portfolio|"
    r"what .{0,30} (?:building|making)|part (?:one|two|three|\d+))\b|"
    r"教學|教程|技巧|攻略|看看|如何|操作指南|心得|使用分享|案例分享|第[一二三123]部分")
OPINION = legacy.rx(r"\b(?:says?|believes?|thinks?|predicts?|warns?|opinion|commentary|interview)\b|"
    r"表示|認為|认为|預言|预言|預測|预测|專訪|专访|觀點|观点")
NEWS_ACTION = legacy.rx(r"\b(?:announc(?:e|es|ed)|launch(?:es|ed)?|introduc(?:e|es|ed)|"
    r"releas(?:e|es|ed)|unveil(?:s|ed)?|roll(?:s|ed)? out|open.sources?|"
    r"acquir(?:e|es|ed)|acquisition|"
    r"partner(?:s|ed|ship)?|deploy(?:s|ed|ment)?|audit|investigation|breach|vulnerability|shutdown)\b|"
    r"發布|发布|發表|发表|推出|開放|开放|上線|上线|更新|新增|收購|收购|"
    r"合作|簽約|签约|部署|停運|停运|漏洞|稽核|調查|调查|揭露")
ATTRIBUTION = legacy.rx(r"\b(?:says?|said|reports?|reveals?|publishes?|discloses?)\b|"
    r"表示|指出|公布|披露|揭露|發表|发表")
MODEL_CONTEXT = legacy.rx(r"\b(?:model|models)\b|模型")
ASSESSMENT = legacy.rx(r"\b(?:align(?:ed|ment)?|capab(?:le|ility|ilities)|outperforms?|"
    r"safety|cybersecurity)\b|對齊|对齐|能力|效能|性能|安全評估|安全评估")
TEST_METHOD = legacy.rx(r"\b(?:test(?:s|ed|ing)?|evalua\w*|experiment\w*|benchmark\w*)\b|"
    r"測試|测试|評估|评估|評測|评测|實驗|实验")
QUANTIFIED = legacy.rx(r"\d+(?:\.\d+)?\s*(?:%|percent|out of|of\s+\d+|分)|"
    r"\d+\s*/\s*\d+|百分之\d+")
EVALUATOR = re.compile(r"\b[A-Z][A-Z0-9-]{2,15}\b")
UNRELEASED = legacy.rx(r"\bunreleased\b|\bunpublished\b|not (?:yet )?(?:released|available)|"
    r"未(?:發[布佈表]|发布|公開|公开)|尚未(?:發[布佈表]|发布|公開|公开)")
FUNDING_COMPLETION = legacy.rx(r"\b(?:raises?|raised|secures?|secured|closes?|closed|"
    r"completes?|completed)\s+(?:(?:a|an|the|its|new)\s+)?(?:\$\s*\d[\d,.]*"
    r"(?:\s*(?:million|billion|m|bn))?(?:\s+(?:funding|financing|investment|round))?|"
    r"(?:seed|series\s+[A-Z])\s+(?:funding\s+)?round|funding|financing|investment|round)\b|"
    r"\binvest(?:s|ed)?\s+\$\s*\d[\d,.]*|"
    r"(?:完成|獲得|获得|募得).{0,25}(?:融資|融资|募資|募资|投資|投资)")
FUNDING_TOPIC = legacy.rx(r"\b(?:funding|financing|investment|portfolio)\b|融資|融资|募資|募资|投資|投资")
PRODUCT_ACTION = legacy.rx(r"\b(?:launch(?:es|ed)?|releas(?:e|es|ed)|introduc(?:e|es|ed)|"
    r"unveil(?:s|ed)?|open.sources?|roll(?:s|ed)? out)\b|發布|发布|推出|上線|上线")
TOOL_RELEASE = legacy.rx(r"\b(?:open.sources?|releases?|launches?|introduces?|unveils?)\b")
TOOL_ARTIFACT = legacy.rx(r"\b(?:AI |robot )?(?:data engine|developer tool|software|SDK|framework|"
    r"library|platform|labeling tool)\b|資料引擎|数据引擎|開發工具|开发工具|軟體|软件")
TOOL_OBJECT = re.compile(r"^\s+(?:(?:its|the|a|new|open-source|AI)\s+)*"
    r"(?P<name>[A-Z][A-Za-z0-9._/-]*(?:\s+(?:[A-Z][A-Za-z0-9._/-]*|\d+(?:\.\d+)*)){0,3})")

# The extension requires a versioned proper name as the release object and a
# model noun in its apposition. It is not a growing vendor/model allowlist.
_TOKEN = r"(?:[A-Z][A-Za-z0-9]*(?:[._/-][A-Za-z0-9]+)*|[vV]?\d+(?:\.\d+)*(?:[A-Za-z0-9]+)?)"
_NAME = r"[A-Z][A-Za-z0-9]*(?:[._/-][A-Za-z0-9]+)*(?:[ \t]+" + _TOKEN + r"){0,8}"
RELEASE_OBJECT = re.compile(r"(?:\b(?i:releases?|released|launch(?:es|ed)?|introduces?|introduced|"
    r"announces?|announced)\s+(?:(?i:its|the|a|new|latest|flagship|open-weight)\s+)*|"
    r"(?:發布|发布|發表|发表|推出)\s*(?:全新|新版|模型)?\s*)(?P<name>" + _NAME + r")")
APPOSITIVE_MODEL = legacy.rx(r"^\s*[,，:：—-]?\s*(?:an?\s+)?"
    r"(?:(?:open|small|large|language|AI|vision|speech|audio|video|multimodal|foundation|"
    r"reasoning|generative|local|on-device|端側|端侧|開源|开源|小型|語言|语言)[ -]*)*"
    r"(?:models?\b|模型)")


def native(material):
    field = "title_original" if material.get("title_original") else "title"
    title = legacy.RELATED.split(material.get(field, ""), maxsplit=1)[0][:1600]
    summary = legacy.RELATED.split(material.get("summary", ""), maxsplit=1)[0][:1600]
    return field, title, summary


def evidence(row, material):
    field, title, summary = native(material)
    spans = [{"field": k, "start": 0, "end": len(v), "text": v}
             for k, v in ((field, title), ("summary", summary)) if v]
    urls = list(dict.fromkeys(url for value in [row.get("url"), *(row.get("publisher_links") or [])]
        if (url := legacy.identity.public_url(value)[0])))[:24]
    return spans, urls


def versioned_release(material):
    """Return an asserted full model object; never infer it from a brand alone."""
    _, title, summary = native(material)
    text = title + "\n" + summary
    if (legacy.RUMOR.search(text) or legacy.SPECULATIVE_ACTION.search(text)
            or legacy.RELEASE_HISTORY.search(text) or legacy.DENIAL.search(text)):
        return None
    headline_objects = [re.sub(r"\s+(?:AI|Language|Model|Models)$", "", x.group("name").rstrip())
                        for x in RELEASE_OBJECT.finditer(title) if re.search(r"\d", x.group("name"))]
    for source in (title, summary):
        for clause in cues.CLAUSES.split(source):
            if re.search(r"^\s*(?:did|does|has|have|is|are|will|can|could)\b", clause, re.I):
                continue
            for match in RELEASE_OBJECT.finditer(clause):
                name = match.group("name").rstrip()
                # A trailing descriptor belongs to the model noun, not its ID.
                name = re.sub(r"\s+(?:AI|Language|Model|Models)$", "", name)
                if not re.search(r"\d", name) or len(name) > 120:
                    continue
                if headline_objects and not any(cues.same_name(name, target) for target in headline_objects):
                    continue
                mention = cues.Mention(name, match.start("name"))
                tail = clause[mention.end():]
                apposition = APPOSITIVE_MODEL.search(tail[:160])
                if not apposition:
                    continue
                object_end = mention.end() + apposition.end()
                complete = cues.Mention(clause[mention.start():object_end], mention.start())
                if (cues.model_is_release_object(clause, complete)
                        and not cues.predicate_unasserted(clause,
                            cues.Mention(match.group(), match.start()))):
                    return name
    return None


def qualify_core(row, material):
    """Keep six core kinds; extend only complete native release-object parsing."""
    result = copy.deepcopy(legacy.qualify(row, material))
    if result["scope"] != "in_scope" or "evidence_conflict" in result["reason_codes"]:
        return result
    if service_change(material) == "pricing":
        spans, urls = evidence(row, material)
        result["core_evidence"] = [e for e in result["core_evidence"] if e["kind"] != "pricing"] + [{
            "kind": "pricing", "status": "supported",
            "basis": "official_primary" if row["source_policy"]["publisher_kind"] == "official" else "editorial_report",
            "spans": spans, "urls": urls}]
        _, title, _ = native(material)
        if re.search(r"(?:chat|聊天).{0,18}(?:work|工作).{0,30}(?:merg|合併|合并)|(?:merg|合併|合并).{0,30}(?:chat|聊天).{0,18}(?:work|工作)", title, re.I):
            result["core_evidence"] = [e for e in result["core_evidence"]
                if not (e["kind"] == "market" and e["status"] == "insufficient")]
        result["reason_codes"] = [r for r in result["reason_codes"] if r not in {"no_core_event", "insufficient_evidence"}]
    released = versioned_release(material)
    _, title, _ = native(material)
    unseen_object = any(re.search(r"\d", match.group("name"))
        and not legacy.b.MODEL_RE.search(match.group("name")) for match in RELEASE_OBJECT.finditer(title))
    if unseen_object and not released:
        for item in result["core_evidence"]:
            if item["kind"] == "model_release" and item["status"] == "supported":
                item.update(status="insufficient", basis="insufficient", spans=[], urls=[])
        if not any(item["status"] == "supported" for item in result["core_evidence"]):
            result["reason_codes"] = ["insufficient_evidence"] if result["core_evidence"] else ["no_core_event"]
    if not released:
        return result
    spans, urls = evidence(row, material)
    supported = {"kind": "model_release", "status": "supported",
        "basis": "official_primary" if row["source_policy"]["publisher_kind"] == "official" else "editorial_report",
        "spans": spans, "urls": urls}
    result["core_evidence"] = [e for e in result["core_evidence"] if e["kind"] != "model_release"] + [supported]
    result["reason_codes"] = [c for c in result["reason_codes"] if c not in {"no_core_event", "insufficient_evidence"}]
    return result


def concrete_tool_release(title, summary):
    """Admit a named shipped tool even when broad relevance calls it research."""
    for action in TOOL_RELEASE.finditer(title):
        if not cues.names(title[:action.start()]):
            continue
        match = TOOL_OBJECT.match(title[action.end():])
        if not match:
            continue
        name = match.group("name")
        for mention in re.finditer(r"(?<![A-Za-z0-9])" + re.escape(name) + r"(?![A-Za-z0-9])",
                                   summary, re.I):
            context = summary[max(0, mention.start() - 55):mention.end() + 55]
            if TOOL_ARTIFACT.search(context):
                return True
    return False


def concrete_funding(title):
    """A funding noun or 'raises concerns' is not a completed transaction."""
    return any(cues.names(title[:action.start()]) for action in FUNDING_COMPLETION.finditer(title))


def service_change(material):
    """Use only original, subject-focused clauses; translations are never proof."""
    _, title, summary = native(material)
    # A quota shared by ChatGPT and Codex must retain both products. Reject
    # rival-company clauses instead of dropping every multi-product clause.
    companies = list(legacy.COMPANY.finditer(title))
    products = list(legacy.PRODUCT.finditer(title))
    scoped = []
    for clause in cues.CLAUSES.split(summary):
        mentions = list(legacy.COMPANY.finditer(clause)) if companies else list(legacy.PRODUCT.finditer(clause))
        target = companies[0].group() if companies else products[0].group() if products else None
        if target and mentions and not any(cues.same_name(x.group(), target) for x in mentions):
            continue
        clause_products = list(legacy.PRODUCT.finditer(clause))
        if products and clause_products and not any(cues.same_name(x.group(), products[0].group()) for x in clause_products):
            continue
        scoped.append(clause)
    scoped_summary = "\n".join(scoped)
    focused = title + "\n" + scoped_summary
    product = (legacy.PRODUCT.search(focused) or cues.models(focused, legacy.b.MODEL_RE)
               or (companies and service_terms.MODEL_OBJECT.search(focused)))
    return service_terms.classify(title, scoped_summary, product=bool(product))


def research_report(title, summary):
    """The tips are research stimuli, not instructions addressed to the reader."""
    return bool(re.search(r"\btips\b.{0,65}\bcan train\b.{0,25}\bmodels?\b", title, re.I)
        and MODEL_CONTEXT.search(summary) and legacy.COMPANY.search(summary)
        and re.search(r"\b(?:training data|datasets?)\b", summary, re.I)
        and re.search(r"\b(?:sabotag\w*|deceiv\w*|bypass\w*)\b", summary, re.I))


def genre_noise(title, summary):
    return bool(GENRE.search(title) or (re.search(r"\btips\b", title, re.I)
                                      and not research_report(title, summary)))


ACCESS_BLOCKED = re.compile(r"傳聞|據傳|暫不開放|不再支援|否認開放|not yet available|denies launching|預計|將於|即將|計畫|尚未開放|未來.{0,12}(?:開放|預覽)|rumou?r|plans? to|will launch|coming soon|how to|懶人包|總整理|raises? .{0,15}million|募資|融資", re.I)

# Both material admission and the impact scorer use the same native assertion.
ACCESS_SUBJECT = re.compile(
    r"(?<![A-Za-z0-9_-])([A-Z][A-Za-z0-9_-]{1,40}(?:[ \t]+[A-Z][A-Za-z0-9_-]{1,40}){0,2}|「[一-鿿]{2,16}」)"
    r"(?:[ \t]+(?:comes to|is now available (?:in|on|to)|rolls out (?:in|on|to)|opens? public preview (?:in|on|to))"
    r"[ \t]+(?:[A-Z][A-Za-z0-9_-]+|(?:all|free|paid|enterprise) (?:users|developers|accounts))"
    r"|[ \t]*在[ \t]*[一-鿿A-Za-z]{2,12}[ \t]*"
    r"(?:現已|现已|已能|開放|开放|正式開放|正式开放)(?:註冊|注册|使用|公開預覽|公开预览))")
ACCESS_ROLE = re.compile(r"(?:AI[ \t-]*(?:assistant|agent|tool|model|service|助理|代理|工具|模型|服務)|人工智慧(?:助理|代理|工具|模型)|LLM[ \t-]*(?:assistant|agent|service))", re.I)
ACCESS_UNASSERTED = re.compile(r"[?？]|尚未|未開放|未开放|尚不|無法註冊|无法注册|限(?:受邀|邀請)|僅限|候補|候补|邀請碼|邀请码|限量測試|封閉測試|封闭测试|尚待|下(?:月|週|周|季度)|明年|預告|預計|即將|計畫|傳聞|據傳|如果|如何|教學|心得|懶人包|\b(?:if|might|may|could|rumou?rs?|reportedly|plans? to|expected to|will (?:launch|open|roll out|be available)|not|never|denies|waitlist(?:ed)?|waiting list|invite.only|invitation.only|select (?:accounts|users)|next (?:month|week|year)|closed (?:beta|preview)|how to|tutorial)\b", re.I)


def access_blocked(title, summary):
    text = title + "\n" + summary
    return bool(ACCESS_UNASSERTED.search(text) or ACCESS_BLOCKED.search(text))


def access_subject(title, summary):
    """Match a named rollout and bind the AI role to its subject in native text."""
    if access_blocked(title, summary):
        return None
    boundary = r"[。！？!?；;\n]|\.(?=\s|$)"
    headlines = re.split(boundary, title)
    clauses = headlines + re.split(boundary, summary)
    for clause in clauses:
        for match in ACCESS_SUBJECT.finditer(clause):
            name = match[1]
            if name in {"AI", "The", "It", "This", "Service", "Model", "The Model"}:
                continue
            subject = r"(?<![A-Za-z0-9_-])" + re.escape(name) + r"(?![A-Za-z0-9_-])"
            # A summary can supply the market when the headline names the signup.
            headline_signup = subject + r"[ \t]*(?:開放註冊|开放注册|開放公開預覽|开放公开预览)"
            if clause not in headlines and not re.search(headline_signup, title):
                continue
            role = ACCESS_ROLE.pattern
            typed = re.compile(r"(?:" + role + r")[ \t,:：-]*" + subject
                               + r"|" + subject + r"[ \t,：:-]*(?:(?:is |an? |the )+)?(?:" + role + r")", re.I)
            if any(typed.search(line) for line in clauses):
                return name
            # An expansion can restate the same product and its app-based use.
            channel = re.compile(r"\b(?:put|bring|brings) " + subject
                                 + r"\b[^A-Z.!?;]{0,235}"
                                 + r"\b(?:run|use|access) (?:the |this )" + role)
            if any(channel.search(line) for line in clauses):
                return name
    return None


def named_product_access(title, summary):
    return access_subject(title, summary) is not None


def supplement(row, material, qualification, *, products=True, privacy=True):
    """Specific news or attributed measured disclosure, not a seventh core kind."""
    result = {"kind": None, "spans": [], "urls": [], "qualifiers": []}
    _, title, summary = native(material)
    text = title + "\n" + summary
    if (qualification["scope"] != "in_scope" or not title
            or any(e["status"] == "conflict" for e in qualification["core_evidence"])
            or legacy.PROMO.search(title) or legacy.ADVICE.search(title) or genre_noise(title, summary)
            or legacy.RUMOR.search(text) or legacy.SPECULATIVE_ACTION.search(text)):
        return result
    relevance = ai_relevance.score_ai_relevance({**row, **material})
    if not relevance["is_ai_related"] or relevance["score"] < ai_relevance.AI_RELEVANCE_THRESHOLD:
        return result
    personnel = ai_relevance.personnel_change(title, summary)
    # A "says" headline is not automatically opinion. Retained test/method,
    # evaluator and measured results must accompany the attributed model claim.
    measured_test = any(TEST_METHOD.search(clause) and QUANTIFIED.search(clause)
        and (EVALUATOR.search(clause) or legacy.BENCH.search(clause))
        for clause in cues.CLAUSES.split(summary))
    disclosure = (legacy.COMPANY.search(title) and ATTRIBUTION.search(title)
        and MODEL_CONTEXT.search(title) and ASSESSMENT.search(title)
        and measured_test)
    if personnel and not qualification["core_evidence"]:
        result.update(kind="industry_news", personnel_impact=personnel.impact)
    elif disclosure:
        result.update(kind="capability_disclosure", qualifiers=["provider_claim"])
        if UNRELEASED.search(text):
            result["qualifiers"].append("unreleased")
    elif ((relevance["label"] in INDUSTRY_LABELS and NEWS_ACTION.search(title))
          or (privacy and product_evidence.privacy_change(title, summary))
          or (products and product_evidence.evidence(title, summary) == "vertical")
          or named_product_access(title, summary)
          or service_change(material) == "policy" or research_report(title, summary)
          or concrete_funding(title)
          or (relevance["label"] == "research_paper" and concrete_tool_release(title, summary))):
        if (OPINION.search(title) or legacy.DENIAL.search(text)
                or (FUNDING_TOPIC.search(title) and not concrete_funding(title)
                    and not PRODUCT_ACTION.search(title))
                # Failed core evidence cannot be relabelled as generic news.
                or qualification["core_evidence"]):
            return result
        result["kind"] = "industry_news"
    else:
        return result
    result["spans"], result["urls"] = evidence(row, material)
    return result
