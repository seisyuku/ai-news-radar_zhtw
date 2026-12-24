"""Bounded, native-material impact score for all already qualified featured events."""
from __future__ import annotations

import re
import math

try:
    from scripts import signal_material
except ModuleNotFoundError:
    import signal_material


MONEY = re.compile(r"(?:US\s*)?\$\s*(\d+(?:\.\d+)?)\s*(billion|bn|million|m)\b", re.I)
CHINESE_MONEY = re.compile(r"(\d+(?:\.\d+)?)\s*(億|万|萬)\s*(?:美[元金]|USD)", re.I)
FINANCE = re.compile(r"\b(?:funding|financing|investment|invests?|offering|stock sale|raises?|raised|secures?|secured)\b|融資|募資|投資|股票發行", re.I)
SUPPLY_ATTACK = re.compile(r"supply.chain|發布鏈|供應鏈|official release|官方發布", re.I)
RELEASE_CHANNEL = re.compile(r"(?<![A-Za-z0-9])(?:PyPI|container|registry|published package|malicious version)(?![A-Za-z0-9])|惡意版本|發布渠道", re.I)
HARM = re.compile(r"\b(?:attack|compromis\w*|malicious|stolen|breach|hacked|exfiltrat\w*)\b|入侵|惡意|竊取|外洩", re.I)
MONITORING = re.compile(r"\b(?:unmonitored|monitoring gap|unobserved traffic)\b|監控缺口|未受監控", re.I)
REALIZED_SAVINGS = re.compile(r"\b(?:annual cost savings|realized savings|saved in operating costs)\b|年度節省成本|已節省成本", re.I)
DEPLOYMENT = re.compile(r"\b(?:deploy\w*|contract|refinery|factory|enterprise rollout)\b|部署|合約|煉油廠", re.I)
PRODUCT = re.compile(r"\b(?:launch\w*|releas\w*|introduc\w*|unveil\w*|open.sourc\w*|redesign|update|integration|platform|tool)\b|推出|發布|開源|改版|更新|平台|工具", re.I)
UNIT_COMPARE = re.compile(r"\b(?:instead of|versus|vs\.?|compared (?:with|to))\b|對比|相較於", re.I)
DOLLAR_VALUE = re.compile(r"\$\s*\d+(?:\.\d+)?")
CENT_VALUE = re.compile(r"\b\d+(?:\.\d+)?\s+cents?\b", re.I)
WORK_UNIT = re.compile(r"\b(?:per|an?|one)\s+(?:hour|video|token|request|image|task)\b|每(?:小時|次|張|百萬)|一小時", re.I)
QUALITY = re.compile(r"\b(?:quality|accuracy|performance|scor\w*|error|benchmark)\b|品質|準確|效能|評測", re.I)
AI_DIRECT = re.compile(r"(?<![A-Za-z])(?:AI|LLM|GPT|Claude|Copilot|LiteLLM|OpenAI|Anthropic|Nvidia|Meta|Qwen)(?![A-Za-z])|\bmodel\b|人工智慧|模型|機器學習", re.I)
OTHER_INDUSTRY = re.compile(r"\b(?:refinery|oil|bank|hospital|factory|manufacturer)\b|煉油廠|銀行|醫院|製造", re.I)
CONTENT_ONLY = re.compile(r"\b(?:clip|trailer|video generated|film|Odyssey)\b|影片片段|電影預告", re.I)
E_DETAIL = re.compile(r"\b(?:because|after|using|uses?|found|affect\w*|caus\w*|result\w*|includ\w*|add\w*|built?|deplo\w*|test\w*|quality|sav\w*|customer\w*|closed|expand\w*|leaked|entered|scor\w*)\b|引入|功能|發現|发现|影響|影响|造成|結果|结果|採用|采用|測試|测试|節省|节省|外洩|外泄|憑證|凭证|渠道", re.I)
FUNDRAISE = re.compile(r"\b(?:fundrais\w*|funding round|financing round|stock offering|stock sale)\b|"
    r"\b(?:announc\w*|clos\w*|secur\w*|rais\w*|receiv\w*|obtain\w*)\b.{0,36}"
    r"\b(?:funding|financing|bank loans?|credit facilit(?:y|ies))\b|\b(?:raises?|raised|secures?|secured)\s+"
    r"(?:(?:an?|another|additional|fresh)\s+)*(?:US\s*)?\$\s*\d|"
    r"融資|融资|募資|募资|募得|股票發行|股票发行|銀行授信|银行授信", re.I)
ACQUISITION_ACTION = re.compile(r"\b(?:acquires|acquired|merges|merged)\b|(?:正式|已)?(?:收購|收购|併購|并购)", re.I)
LIVE_CHANGE = re.compile(
    r"\b(?:now generally available|now available|went live|entered general availability|"
    r"has deployed|has opened|has shipped|began serving|started serving|now operates|"
    r"now serves|now runs)\b|已(?:上[線线]|投入運作|投入运作|正式開放|正式开放|部署|開始提供|开始提供)", re.I)
LIVE_OBJECT = re.compile(r"\b(?:API|GPUs?|capacity|inference|clusters?|platform|models?|customers?|users?)\b|算力|叢集|集群|推理|使用者|用戶|用户|客戶|客户|模型", re.I)
LIVE_HEDGE = re.compile(r"\b(?:plans?|intends?|aims?|hopes?|would|could|might|not|if|expects?|projected|will)\b|計劃|计划|擬|拟|可能|預計|预计|尚未|並未|并未", re.I)
EXPLICIT_SUBJECT = re.compile(r"^\s*(?:(?:the|its)\s+(?:company|startup|developer|team)|it)\s+", re.I)
MODEL_ID = re.compile(r"\b(?:GPT|Claude|Gemini|Grok|Qwen|DeepSeek|Llama|Mistral|Voxtral|GLM|Kimi)"
    r"[\s\-‐‑–]*(?:(?:Opus|Sonnet|Haiku)\s+)?[vVkK]?\d+(?:\.\d+)*"
    r"(?:[\s\-‐‑–]+(?:Astra|Sol|Luna|Pro|Max|Mini|Nano|Flash|Lite|Preview)\b)*", re.I)
MODEL_ACCESS = re.compile(r"\b(?:now (?:generally )?available|generally available|available now)\b"
    r".{0,90}\b(?:API|Copilot|ChatGPT|Codex|Bedrock|Vertex AI|AI Studio|Azure)\b|"
    r"(?:正式|現已|现已).{0,14}(?:開放|开放|上[線线]).{0,50}(?:API|Copilot|ChatGPT|Codex|Bedrock|Vertex AI)", re.I)
MODEL_RANK = re.compile(r"\b(?:benchmark|index|leaderboard)\b.{0,90}\b(?:ranks?|placed|ranked)\s+"
    r"(?:first|second|third|fourth|fifth|#?\d+)(?![A-Za-z0-9])", re.I)


FACTORY_BRAND = re.compile(r"\bFactory(?:['’]s)?(?=\s+(?:Droid\b|(?:releases?|released|launches?|launched|introduces?|introduced)\s+Droid\b))", re.ASCII)


def _dollars(text):
    amounts = []
    for value, unit in MONEY.findall(text):
        amounts.append(float(value) * (1_000_000_000 if unit.lower() in {"billion", "bn"} else 1_000_000))
    for value, unit in CHINESE_MONEY.findall(text):
        amounts.append(float(value) * (100_000_000 if unit == "億" else 10_000))
    return max(amounts, default=0)


# Bounded purchase assertions mirrored by the reader validator. Keep the old
# article-wide monetary signal for P while the same-transaction amount feeds I.
PURCHASE_HEADLINE = re.compile(r"acquir|acquisition|merger|(?<![A-Za-z])(?:merg(?:es?|ed|ing)\s+with|(?:to |will )?(?:buy|buys|bought)\b)|收購|收购|併購|并购|合併|合并", re.I)
PURCHASE_ENGLISH = re.compile(r"^(.{1,95}?)\s+(?:(?:announced (?:its )?(?:quarterly|annual) earnings(?: today)? and said it\s+)|(?:(?:has )?announced (?:that it |it )?))?(?:(?:has )?((?:completes?|completed|closed) (?:its |the )?(?:(?:acquisition|purchase) of|merger with)|acquired|bought|merged with)|((?:has )?(?:agreed|agrees|will|to) (?:to )?(?:acquire|buy|merge with)|(?:has )?signed (?:a |the )?(?:definitive |binding )?(?:agreement|deal) to (?:acquire|buy|merge with)|is (?:acquiring|buying))|(acquires|buys|merges with))\s+(.+)$", re.I)
PURCHASE_AMOUNT = (
    r"(?:(?:(?:US\s*)?\$|USD\b)\s*(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?(?:\s*(?:billion|bn|b|million|m)\b)?(?![0-9]|[,，.][0-9]|\s*%)|"
    r"(?<![0-9,，.])(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?\s*[億亿萬万]\s*(?:美[元金]|USD)(?![A-Za-z0-9]))")
PURCHASE_CHINESE = re.compile(rf"^(.{{1,100}}?)(?:\s*(?:於|于)?[0-9]{{1,2}}\s*(?:月[0-9]{{1,2}}\s*)?日\s*)?(?:(正式完成|完成|已完成|已經|已经|已)|((?:宣布|宣佈|宣告|同意|簽約|签约)(?:[，,]\s*)?(?:將|将)?|將|将))?\s*(?:砸重金|斥巨資|斥巨资|以(?:全股票|全現金|全现金)交易方式)?\s*(?:(?:斥資|斥资|砸|以)\s*(?:約|约)?\s*({PURCHASE_AMOUNT})\s*(?:(?:全現金|全现金|現金|现金|全股票|股票)(?:交易方式|交易)?\s*)?)?(收購|收购|併購|并购|合併|合并)\s*(.+)$", re.I)
PURCHASE_PRICE = re.compile(rf"\s+(?:for\s+(?:about\s+|approximately\s+)?({PURCHASE_AMOUNT})|in\s+(?:(?:a|an|the)\s+({PURCHASE_AMOUNT})\s+(?:(?:all-stock|all-cash)\s+)?(?:deal|transaction)\b|(?:a|an|the)\s+(?:deal|transaction)\s+(?:valued at|worth)\s+({PURCHASE_AMOUNT})))", re.I)
PURCHASE_PRICE_ZH = re.compile(rf"(?:[，,]\s*(?:(?:此次|這筆|该|該|這項)\s*)?(?:交易|收購|收购|併購|并购)(?:企業價值|企业价值|總價|总价|金額|金额|對價|对价|價值|价值)(?:為|为|達|达|約|约|共)?\s*({PURCHASE_AMOUNT})|[，,]\s*(?:買方|买方)將支付\s*({PURCHASE_AMOUNT}))", re.I)
PURCHASE_SPLIT = re.compile(r"(?:,\s+|，|：|:|！|!|\s+[—–]\s+|\s+-\s+|\s+(?:to bolster|to expand|to strengthen|in bid to|as part of|攻|以強化|以强化)\s+|[…])", re.I)
PURCHASE_UNASSERTED = re.compile(r"[?？]|\b(?:rumou?rs?|reportedly|allegedly|if|whether|may|might|could|would|not|never|denies|denied|in talks|plans? to|considering|proposed|previously|formerly|walks away|cancelled|canceled)\b|傳聞|传闻|據傳|据传|洽談|洽谈|擬|拟|否認|否认|未完成|尚未|取消|曾經|曾经", re.I)
UNRELATED_PRICE = re.compile(r"(?:\s*(?:[（(]?\s*(?:market cap|market capitalization|(?:company |equity |pre-money |post-money )?valuation|in (?:funding|revenue)|of (?:funding|revenue)|IPO proceeds|per share|each share|估值|市值|市場規模|市场规模|募資|募资|營收|营收|每股|(?:to|through)\s+[$0-9]|[-–]\s*[$0-9])))", re.I)
PURCHASE_NAME = re.compile(r"[A-Z][A-Za-z0-9&.'’_-]*(?:[ \t]+(?:[A-Z][A-Za-z0-9&.'’_-]*|&))*$")
PURCHASE_BUYER = re.compile(r"^((?:[A-Z][A-Za-z0-9&.'’_-]*)(?:[ \t]+(?:[A-Z][A-Za-z0-9&.'’_-]*|&))*)$")
PURCHASE_NAME_ZH = re.compile(r"[一-鿿]{2,24}$")
AMBIGUOUS_PARTIES = re.compile(r"\b(?:and|or|by|from|after|before|as|while|at|with|valuation|in|on|two|three|whose|which|who|where|to|including)\b|與|与|以及|跟", re.I)


def _purchase_party(phrase, *, chinese, buyer=False):
    phrase = phrase.strip(" \t，,「」『』\"“”")
    if AMBIGUOUS_PARTIES.search(phrase):
        return ""
    pattern = PURCHASE_BUYER if buyer and not chinese else PURCHASE_NAME
    match = pattern.search(phrase)
    if not match and chinese and re.fullmatch(r"[一-鿿]+", phrase):
        match = PURCHASE_NAME_ZH.fullmatch(phrase)
    return match[0].lower() if match else ""


def _purchase_money(amount):
    value = re.search(r"[0-9][0-9,，]*(?:\.[0-9]+)?", amount)
    unit = 1_000_000_000 if re.search(r"billion|bn|b\b", amount, re.I) else (
        100_000_000 if re.search(r"[億亿]", amount) else 10_000 if re.search(r"[萬万]", amount)
        else 1_000_000 if re.search(r"million|m\b", amount, re.I) else 1)
    return float(re.sub(r"[,，]", "", value[0])) * unit


def _purchase_assertion(clause):
    if PURCHASE_UNASSERTED.search(clause):
        return None
    match = PURCHASE_ENGLISH.match(clause)
    chinese = match is None
    if chinese:
        match = PURCHASE_CHINESE.match(clause)
        if not match:
            return None
        buyer, closed, announced, prefix, action, detail = match.groups()
    else:
        buyer, closed, announced, generic, detail = match.groups()
        prefix = None
        action = closed or announced or generic
    price = (PURCHASE_PRICE_ZH if chinese else PURCHASE_PRICE).search(detail)
    # Keep the parties in the assertion even when the price is unsupported.
    cut = PURCHASE_SPLIT.search(detail)
    target = detail[:min(x.start() for x in (price, cut) if x)] if price or cut else detail
    buyer = _purchase_party(buyer, chinese=chinese, buyer=True)
    target = _purchase_party(target, chinese=chinese)
    if not buyer or not target or buyer == target:
        return None
    values = [_purchase_money(prefix)] if prefix else []
    if price and (not cut or price.start() <= cut.start()) and not UNRELATED_PRICE.match(detail[price.end():]):
        values.append(_purchase_money(next(group for group in price.groups() if group is not None)))
    kind = "merger" if re.search(r"merg|合[併并]", action, re.I) else "acquisition"
    stage = "closed" if closed else "announced" if announced else "asserted"
    return (buyer, target, kind), stage, values


def purchase_consideration(title, summary):
    """Return one asserted USD consideration, with no cross-transaction fallback."""
    headline = _purchase_assertion(title)
    if not headline:
        return 0
    parties, stage, values = headline
    by_stage = {}
    for clause in re.split(r"[。！？!?；;\n]|\.(?=\s|$)", summary):
        claim = _purchase_assertion(clause.strip())
        if claim and claim[0] == parties:
            by_stage.setdefault(claim[1], set()).update(claim[2])
    if stage == "asserted":
        # A terse headline may leave the stage implicit. Contradictory prices
        # or more than one priced stage require better evidence.
        priced = [amounts for amounts in by_stage.values() if amounts]
        if len(priced) > 1:
            return 0
        supporting = priced[0] if priced else set()
    else:
        supporting = by_stage.get(stage, set())
    candidates = set(values) | supporting
    return next(iter(candidates)) if len(candidates) == 1 else 0


def _model_ids(text):
    return {re.sub(r"[^a-z0-9.]", "", match[0].lower()) for match in MODEL_ID.finditer(text)}


ACCESS_PRODUCT = re.compile(r"Gemini(?: Notebook| Tasks)?|ChatGPT(?: Dots)?|Claude(?: Artifacts)?|AWS Marketplace|AWS(?=.{0,12}開放)|AI Factories|Amazon Bedrock|OpenAI|Anthropic|Copilot|SageMaker|Perplexity", re.I)
ACCESS_ACTION = re.compile(r"開放|开放|上線|上线|首度支援|開始支援|免費提供|免费提供|現在都能|推出.{0,35}預覽版|now available|generally available|rolls? out", re.I)
ACCESS_SCOPE = re.compile(r"歐洲經濟區|歐盟|英國|瑞士|[0-9]+\s*個國家|全球.{0,8}(?:網站|用戶|使用者)|免費用戶|付費用戶|\bPlus\b|\bEnterprise\b|自有資料中心|地端部署|本地部署|API|MCP|桌面 App|AWS Marketplace", re.I)
ACCESS_EXTRA = re.compile(r"透過.{1,36}(?:執行|使用|存取)|可處理.{2,25}|公開預覽期間免費|帳號尚未支援|從分享選單|Install as app|AI 代理.{0,35}購買|通過.{1,30}部署", re.I)
ACCESS_DEPLOY = re.compile(r"自有資料中心|地端部署|本地部署|on.premises", re.I)
ACCESS_MODEL = re.compile(r"has released|已發布|已釋出", re.I)
ACCESS_BENCHMARK = re.compile(r"(?:index|benchmark|評測).{0,90}(?:ties with|ranks|排名|並列)", re.I)

RELEASE_AVAILABLE = re.compile(r"開源.{0,40}(?:框架|工具|套件)|開放(?:權重)?模型|開放.{0,16}(?:預覽|測試)|in public preview|open[- ]source (?:AI |agent )?(?:framework|toolkit|library)|open[- ]weight model", re.I)
RELEASE_SHIPPED = re.compile(r"推出|發布|釋出|上線|released?|launched?|can now|now available", re.I)
RELEASE_USE = re.compile(r"供.{1,35}開發者.{0,40}(?:建置|開發|使用)|新增.{1,16}工具呼叫|讓.{0,15}開發人員可|developers can (?:build|run|deploy|install)|can now (?:flag|scan|install|run|deploy)", re.I)


def access_scores(title, summary, axes, model_release):
    i, p, e, c = axes
    if signal_material.ACCESS_BLOCKED.search(title + " " + summary):
        return axes
    if model_release and ACCESS_MODEL.search(summary) and ACCESS_BENCHMARK.search(summary):
        return i, p, 20, c
    # A versioned or named AI release can establish access without a known brand.
    if (c == 20 and RELEASE_AVAILABLE.search(summary) and RELEASE_SHIPPED.search(summary)
            and RELEASE_USE.search(summary.replace(title, ""))
            and re.search(r"[A-Z][A-Za-z]{2,}", title)
            and any(word in summary for word in re.findall(r"[A-Z][A-Za-z]{2,}", title))):
        return max(i, 5), 20, 20, c
    clauses = [title, *re.split(r"[。！？\n]|(?<=\.)\s+", summary)]
    legacy_access = ACCESS_PRODUCT.search(title) and any(
        ACCESS_PRODUCT.search(v) and ACCESS_ACTION.search(v) and ACCESS_SCOPE.search(v) for v in clauses)
    if not legacy_access and not signal_material.named_product_access(title, summary):
        return axes
    extra = summary.replace(title, "")
    detail = ACCESS_EXTRA.search(extra) or any(
        m.group().lower() not in title.lower() for m in ACCESS_SCOPE.finditer(extra))
    return max(i, 15 if ACCESS_DEPLOY.search(title + summary) else 5), 20, max(e, 20 if detail else 10), 20


# Each predicate starts at the end of its named subject. High tiers require
# scope and consequence in that same assertion, in source order.
BUSINESS_DELIVERY = r"(?: (?:(?:began|started) delivering|now supplies|has supplied) (?:inference|compute) capacity under (?:a |its |the )?(?:supply )?contract|已依供應合約交付(?:推理|運算)容量)"
TECH_CHANGE = r"(?: (?:now supports|now runs|has enabled|enabled|added support for) (?:asynchronous tool (?:calls|execution)|parallel tool calls|offline inference)|(?:現已支援|已啟用)(?:非同步工具(?:呼叫|執行)|平行工具呼叫|離線推理))"
ALL_DEPLOYMENTS = r"(?: by default (?:on|in|for) all production deployments|，?並已成為所有生產部署的預設)"
RETIRED_RUNTIME = r"(?:[, ]+and (?:has )?permanently retired the (?:old|previous) runtime|，?且已永久停用舊執行環境)"
OUTAGE = r"(?:(?:['’]s outage| reported an outage that) (?:blocked|stopped|disrupted) (?:inference|API requests) in |的服務中斷已造成(?:推理|API 請求)停擺[，,]影響)"
LOCAL_REGION = r"(?:(?:one|a single|[1-9][0-9]*) regions?\b|一個地區|[1-9][0-9]* 個地區)"
ALL_REGIONS = r"(?:all regions\b|所有地區)"
DATA_LOSS = r"(?:[, ]+and caused (?:permanent|irrecoverable) data loss|，?並造成不可恢復的資料損失)"
SIGNUP = r"(?:[ \t]*在[ \t]*[一-鿿A-Za-z]{2,12}[ \t]*(?:已能|現已|開放|正式開放)註冊(?:使用)?| (?:now accepts registrations|has opened registration) (?:in|for) )"
CHANNEL = r"(?: (?:now runs|is now available) (?:in|on) [A-Za-z0-9 -]{2,40} without (?:installing|downloading) a separate app|[^A-Z.!?;。]{0,155}rather than requiring (?:them|users) to download a separate application)"
UNLOCKED = r"(?: (?:has )?(?:removed|lifted) (?:the |its )?(?:subscription|invitation|paid.plan) requirement for all accounts|已對所有帳戶解除(?:付費|邀請)限制)"
MIGRATED = r"(?: (?:has )?migrated all accounts worldwide(?: to (?:its |the )?new (?:service|platform|channel))?,? and permanently retired the (?:old|previous) access channel|已將全球所有帳戶遷移(?:至新(?:平台|服務|管道))?[，,]?且永久停用舊(?:取得)?管道)"
IMPACT_HEDGE = re.compile(r"[?？]|\b(?:may|might|could|would|rumou?r|denies|denied|allegedly|hypothetical|simulation|drill|whether|except|unless|previously|if|never|not|plans? to|expected to)\b|傳聞|據傳|模擬演練|計畫|預計|否認|尚未|並未|假如|除了|演練|曾經", re.I)
TITLE_SUBJECT = re.compile(r"^(?:The )?([A-Z][A-Za-z0-9_-]{1,45}|「[一-鿿]{2,16}」)")


PRICE_CHANGE = r"(?: (?:has )?(?:cut|reduced) (?:its |the )?(?:subscription |API )?price from \$([0-9]{1,9}(?:\.[0-9]{1,6})?) to \$([0-9]{1,9}(?:\.[0-9]{1,6})?) per (?:month|request|million tokens) for (?:students|developers|subscribers)\b|已將(?:學生|開發者|付費用戶)方案月費由([0-9]{1,9})元降至([0-9]{1,9})元)"
PRODUCT_IMPACT = (
    (40, re.compile(MIGRATED, re.I)), (30, re.compile(UNLOCKED, re.I)),
    (20, re.compile(SIGNUP, re.I)), (20, re.compile(CHANNEL)),
)
OPERATIONAL_IMPACT = (
    (40, re.compile(TECH_CHANGE + ALL_DEPLOYMENTS + RETIRED_RUNTIME, re.I)),
    (40, re.compile(OUTAGE + ALL_REGIONS + DATA_LOSS, re.I)),
    (30, re.compile(TECH_CHANGE + ALL_DEPLOYMENTS, re.I)), (30, re.compile(OUTAGE + ALL_REGIONS, re.I)),
    (20, re.compile(TECH_CHANGE, re.I)), (20, re.compile(OUTAGE + LOCAL_REGION, re.I)),
    (20, re.compile(BUSINESS_DELIVERY, re.I)),
)


def pathway_impact(title, summary):
    if IMPACT_HEDGE.search(title):
        return 0
    product = signal_material.access_subject(title, summary)
    lead = TITLE_SUBJECT.match(title)
    actor = lead[1] if lead and lead[1] not in {"AI", "The", "How", "As", "New", "Report"} else None
    if not product and actor and not signal_material.access_blocked(title, summary) and re.search(
            signal_material.ACCESS_ROLE.pattern + r"[ \t]+" + re.escape(actor) + r"(?![A-Za-z0-9_-])",
            title + "\n" + summary, re.I):
        product = actor
    lines = [line for line in re.split(r"[;；。！？!?\n]|\.(?=\s|$)", title + "\n" + summary)
             if not IMPACT_HEDGE.search(line)]
    price_change = re.compile(PRICE_CHANGE, re.I)
    best = 0
    for subject in dict.fromkeys(name for name in (product, actor) if name):
        anchor = re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(subject) + r"(?![A-Za-z0-9_-])")
        rules = (PRODUCT_IMPACT if subject == product else ()) + (OPERATIONAL_IMPACT if subject == actor else ())
        for line in lines:
            for mention in anchor.finditer(line):
                tail = line[mention.end():]
                if subject == product and (price := price_change.match(tail)):
                    before, after = (float(n) for n in price.groups() if n is not None)
                    if before > after:
                        best = max(20, best)
                for value, predicate in rules:
                    if value > best and predicate.match(tail):
                        best = value
    return best


# Bind large non-acquisition evidence to an asserted action or metric. Keep
# the older article-wide cues for P and for historical policy validation.
EVIDENCE_CLAUSE = re.compile(r"[。！？!?；;\n]|\.(?=\s|$)")
EVIDENCE_ASIDE = re.compile(r"[,，]\s*(?=(?:while|whereas|but|and|separately|meanwhile|according to|after|compared with)\b)|[，,]\s*(?=但|另|而|同時|相比|相較)|\s+(?=(?:while|whereas|but|meanwhile|separately)\b)", re.I)
EVIDENCE_UNASSERTED = re.compile(
    r"\b(?:may|might|could|would|if|whether|not|never|will|plans?|planning|proposed|proposes?|"
    r"expects?|expected|project(?:s|ed|ion|ions)|forecast(?:s|ed)?|estimat(?:e|es|ed)|"
    r"previously|formerly|last year|years? ago|hypothetical|simulations?|drills?|rumou?rs?|"
    r"aims?|target(?:s|ed)?|potential|up to|prevent(?:s|ed|ing)?|risk of|to report)\b"
    r"|尚未|並未|并未|不曾|預計|预计|預估|预估|預測|预测|推估|計畫|计划|擬|拟|可能|據傳|据传"
    r"|演練|演练|為防|為避免|曾經|曾经|去年|往年|最高可|有望", re.I)
EVIDENCE_ACTOR = re.compile(
    r"^(?:[A-Z][A-Za-z0-9_'-]*)(?:[ \t]+[A-Z][A-Za-z0-9_'-]*)*"
    r"|^[一-鿿]{2,16}?(?=\s*(?:已|正式|公布|公告|宣布|發布|发布|更新|投資|投资|部署|揭露|報告|營收|营收|財報|财报|監控|监控|供應|供应))")
EVIDENCE_ACTION = re.compile(
    r"^(?:['’]s\b|(?:has\s+)?(?:report\w*|post(?:s|ed)?|record\w*|announc\w*|publish\w*|"
    r"invest\w*|raise\w*|secur\w*|complet\w*|clos\w*|deploy\w*|delivered|saved|found|"
    r"reveal\w*|confirm\w*|disclos\w*|said|saw|distribut\w*|suffer\w*|launch\w*|release\w*|is missing|annualized revenue|"
    r"operating costs?|revenue|earnings|market share|sales)\b"
    r"|已|正式|公布|公告|宣布|發布|发布|更新|投資|投资|部署|揭露|報告|報告顯示|營收|营收|財報|财报|監控|监控|供應|供应|截至|上市前補交|最新文件|公開遞交|公开递交|第[一二三四0-9]季)")
FINANCIAL_ASSERTION = re.compile(
    r"\b(?:reports?|reported|posts?|posted|releases?|released|publishes?|published|announc\w*|"
    r"miss(?:es|ed)|falls? short|tops?|beats?|files?|filed|quarterly results?|financial results?)\b|"
    r"公告|發布|发布|公布|披露|揭露|財報|财报|季報|季报|年報|年报|業績|业绩|啟動|启动|遞交|递交", re.I)
EVIDENCE_GENERIC_ACTOR = {"the", "a", "an", "ai", "how", "as", "report", "new", "after", "breaking"}
EVIDENCE_COMPANY = r"(?:the company|the startup|the firm|it|該公司|该公司|該企業|该企业)"
BUSINESS_METRIC = r"(?:\b(?:revenue|earnings|operating costs?|market share|sales)\b|營收|营收|營業收入|营业收入|營運成本|运营成本|市佔(?:率)?|市占(?:率)?)"
FINANCIAL_EVENT = re.compile(BUSINESS_METRIC + r"|\b(?:financial results?|quarterly results?|financial report|operating loss|initial public offering)\b|(?<![A-Za-z0-9])(?:IPO|S-1)(?![A-Za-z0-9])|公開遞交申請|公开递交申请|財報|财报|業績|业绩|營業虧損|营业亏损|淨利|净利", re.I)
EVIDENCE_PERCENT = r"[0-9]+(?:\.[0-9]+)?\s*(?:%|percent\b|％)"
EVIDENCE_AMOUNT = PURCHASE_AMOUNT
EVIDENCE_NUMBER = rf"(?:{EVIDENCE_AMOUNT}|{EVIDENCE_PERCENT})"
METRIC_VALUE = re.compile(
    rf"{BUSINESS_METRIC}\s*(?:(?:of|was|were|is|at|by|to|up|down|rose|fell|increased|decreased|grew|"
    rf"climbed|declined|dropped|reached|hit|total(?:ed|led)|stood|stalled|came in at|has|"
    rf"jumped|topped|surpassed|approximately|about|nearly|至|達|达|為|为|約|约|增|減|减|成長|增长|下滑|逾|"
    rf"突破|首度突破|首破|衝上|冲上|升至|降至|[季年]增|[季年]減|[季年]减)\s*){{0,6}}{EVIDENCE_NUMBER}"
    rf"|{EVIDENCE_NUMBER}\s*(?:(?:of|in|的)\s*)?(?:(?:Q[1-4]|FY\s*[0-9]+|quarterly|annual|annualized|AI)\s+){{0,3}}{BUSINESS_METRIC}"
    rf"|{BUSINESS_METRIC}\s*(?:新台幣|新臺幣|人民幣)(?:（[^）]{{1,6}}）)?\s*[0-9]+(?:\.[0-9]+)?\s*[億亿萬万]元?\s*[,，]\s*[季年][增減减]\s*{EVIDENCE_PERCENT}", re.I)
DIRECT_METRIC = re.compile(rf"^(?:(?:its|the company's)\s+(?:annualized |quarterly |annual )?)?{BUSINESS_METRIC}|^{EVIDENCE_COMPANY}(?:\b|\s*已)", re.I)
FISCAL_SUBJECT = re.compile(r"(?:^|[！!，,]\s*)([一-鿿]{2,12})\s+(?=Q[1-4]\b|FY\s*[0-9])")
CJK_METRIC_OWNER = re.compile(r"([A-Z][A-Za-z0-9_-]*)\s*(?:的)?(?:超|逾|近)?[一二兩三四五六七八九十]+分之[一二兩三四五六七八九十]+(?:營收|营收)")
CAPITAL_ACTION = re.compile(
    r"\b(?:launch(?:es|ed)?(?=\s+(?:a\s+)?\$[^.;]{1,32}\bstock (?:offering|sale)\b)|invests?|invested|committed|commits|allocated|allocates|raises?|raised|"
    r"secured|secures|closed|closes|completed|completes|priced|prices)\b"
    r"|(?:已|正式)?(?:投資|投资|投入|斥資|斥资|募集|募得|籌得|筹得|完成|定價|定价)", re.I)
CAPITAL_VALUE = re.compile(
    rf"(?:{CAPITAL_ACTION.pattern})\s*(?:(?:an?|another|additional|fresh|about|roughly|approximately|over|"
    rf"more than|its|the|IPO|investment|funding|financing|round|of|at|約|约|逾|超過|超过|共|近|高達|高达|逾)\s*){{0,9}}"
    rf"({EVIDENCE_AMOUNT})", re.I)
VALUE_CONTEXT = re.compile(
    r"^\s*[\(（]?\s*(?:valuat(?:ion|ed)|market (?:size|cap)|revenue|per (?:share|month|year|customer|token)|"
    r"each share|of (?:another|historical)|估值|市值|市場規模|市场规模|營收|营收|每股|每月)", re.I)
MONITORED_OBJECT = r"(?:traffic|requests?|calls?|interactions?|workloads?|sessions?|messages?|events?|流量|請求|请求|呼叫|工作負載|工作负载|事件)"
MONITORING_SCOPE = re.compile(
    rf"{EVIDENCE_PERCENT}\s*(?:of\s+)?(?:[\w-]+\s+){{0,5}}{MONITORED_OBJECT}\s*"
    rf"(?:went unmonitored|(?:was|were) unmonitored|remained unmonitored|without monitoring|unobserved|"
    rf"未受監控|未被監控|未受监控|未被监控)"
    rf"|(?:monitoring gap|unmonitored|unobserved traffic|監控缺口|监控缺口|未受監控|未受监控)"
    rf"\s*(?:affect(?:s|ed|ing)?|cover(?:s|ed|ing)?|in|of|for|accounted for|leaving|波及|影響|影响|涵蓋|覆盖|達|达)?"
    rf"\s*{EVIDENCE_PERCENT}(?:\s*(?:of\s+)?(?:[\w-]+\s+){{0,5}}{MONITORED_OBJECT}|(?=\s*(?:[,，]|$)))", re.I)
MONITORING_REFERENCE = re.compile(r"^(?:the (?:audit|report|tool|dashboard)|the AI (?:tool|dashboard)|the monitoring gap|該(?:報告|报告|稽核|工具|缺口))\b|^該(?:報告|报告|稽核|工具|缺口)", re.I)
SAVINGS_VALUE = re.compile(
    rf"(?:\b(?:saved|cut|reduced)\s+(?:about\s+)?({EVIDENCE_AMOUNT})\s+"
    rf"(?:in\s+)?(?:annual\s+)?(?:operating |deployment )?costs?\b"
    rf"|\b(?:realized|delivered|achieved|generated)\s+(?:annual |realized )?(?:cost )?savings of\s+({EVIDENCE_AMOUNT})"
    rf"|\b(?:realized|delivered|achieved|generated)\s+({EVIDENCE_AMOUNT})\s+in (?:annual |realized )?(?:cost )?savings"
    rf"|(?:已|實際|实际)(?:節省|节省)(?:年度)?(?:營運|运营)?成本\s*({EVIDENCE_AMOUNT}))", re.I)
DEPLOYMENT_REFERENCE = re.compile(r"^(?:the|this)\s+(?:deployment|rollout|contract)\b|^(?:該|这|此)(?:部署|合約|合同)", re.I)
DEPLOYMENT_CAUSE = re.compile(r"\b(?:from|because of|through|thanks to) (?:this|the) (?:deployment|rollout|contract)\b|因(?:本|該|该|這次|这次)(?:部署|合約|合同)", re.I)
INCIDENT_REFERENCE = re.compile(r"^(?:the|this)\s+(?:incident|attack|compromise|breach|release)\b|^(?:該|这|此)(?:事件|攻擊|攻击|調查|调查)", re.I)
INCIDENT_CONTINUATION = re.compile(
    r"^(?:its\s|the (?:attackers?|incident|attack|compromis\w*|package|release|registry)\b"
    r"|攻擊者|攻击者|駭客|黑客|該(?:事件|攻擊|攻击|套件|版本|調查|调查))", re.I)
CHANNEL_HARM = re.compile(
    r"\b(?:(?:distributed|published|uploaded|pushed|shipped|served|released)\b.{0,90}\b(?:malicious|compromised|tampered|infected)"
    r"|(?:malicious|compromised|tampered|infected)\b.{0,90}\b(?:was |were )?(?:distributed|published|uploaded|pushed|shipped|served|released)"
    r"|(?:compromised|hacked|breached|tampered with|took control of)\b.{0,80}\b(?:registry|release|package|channel)"
    r"|(?:customers?|users?|credentials?|data|accounts?)\s+(?:were|was)\s+(?:compromised|stolen|exposed))\b"
    r"|(?:惡意|恶意|竊密|窃密).{0,65}(?:上架|發布|发布|散布|推送)|(?:上架|發布|发布|散布|推送).{0,45}(?:惡意|恶意|竊密|窃密)"
    r"|(?:入侵|操控|控制).{0,35}(?:官方發布|官方发布|套件庫|套件库)", re.I)


def _evidence_parts(text):
    return [part.strip() for sentence in EVIDENCE_CLAUSE.split(text)
            for part in EVIDENCE_ASIDE.split(sentence) if part.strip()]


def _same_evidence_actor(part, actor):
    if actor and part.lower().startswith(actor.lower()):
        return bool(EVIDENCE_ACTION.match(part[len(actor):].lstrip()))
    return False


def _amounts(pattern, part):
    for match in pattern.finditer(part):
        amount = next((value for value in match.groups() if value is not None), None)
        if amount and not VALUE_CONTEXT.match(part[match.end():]):
            yield _purchase_money(amount)


def _action_amount(part):
    action = CAPITAL_ACTION.search(part)
    if not action:
        return 0
    match = CAPITAL_VALUE.match(part, action.start())
    return _purchase_money(match[1]) if match and not VALUE_CONTEXT.match(part[match.end():]) else 0


def _capital_action(action):
    action = action.lower()
    if re.match(r"invest|commit|allocat|投[資资入]|斥[資资]", action):
        return "investment"
    if re.match(r"rais|secur|募集|募得|[籌筹]得", action):
        return "raising"
    return "closing"


def _capital_scope(headline_tail, support_tail):
    terms = re.sub(EVIDENCE_AMOUNT, "", headline_tail, flags=re.I).strip(" \t,，")
    supported = re.sub(EVIDENCE_AMOUNT, "", support_tail, flags=re.I).strip(" \t,，")
    # Generic financial nouns do not identify a specific beneficiary or use.
    return bool(len(terms) >= 8 and re.search(r"\b(?:in|for|into)\s+\w|[一-鿿]{4}", terms, re.I)
                and supported.lower().startswith(terms.lower())
                and (len(supported) == len(terms) or not supported[len(terms)].isalnum()))


def event_evidence(title, summary, *, finance, purchase):
    """Find high-impact evidence within the named event's own assertions."""
    lead = EVIDENCE_ACTOR.match(title)
    actor = lead[0] if lead and lead[0].lower() not in EVIDENCE_GENERIC_ACTOR else ""
    owner = CJK_METRIC_OWNER.search(title) or FISCAL_SUBJECT.search(title)
    metric_actor = owner[1] if owner else actor
    title_parts = _evidence_parts(title)
    summary_parts = _evidence_parts(summary)
    title_action = CAPITAL_ACTION.search(title) if finance and not purchase else None
    financial_event = not purchase and bool(owner or FINANCIAL_EVENT.search(title)
                                            and (FINANCIAL_ASSERTION.search(title) or METRIC_VALUE.search(title)))
    monitor_event = bool(MONITORING.search(title) or re.search(r"\b(?:audit|monitoring)\b|稽核|監控|监控", title, re.I))
    deployment_event = not purchase and bool(DEPLOYMENT.search(title))
    capital, savings, business, monitored, harm = 0, 0, False, False, False
    incident = False
    deployed = False
    reported = False

    for index, part in enumerate(title_parts + summary_parts):
        headline = index < len(title_parts)
        first_summary = index == len(title_parts)
        same_actor = _same_evidence_actor(part, actor)
        same_reporter = _same_evidence_actor(part, metric_actor)
        follows_reporter = reported
        reported = same_reporter and not headline
        if EVIDENCE_UNASSERTED.search(part):
            incident = deployed = False
            continue
        # A named action with an amount in the headline is authoritative.
        # Without that amount, only a lead summary assertion that explicitly
        # names the same subject, repeats the action, and identifies its scope
        # may furnish it. An intervening amount is not a fallback.
        if title_action and headline and index == 0:
            capital = _action_amount(part)
        elif title_action and not capital and first_summary and same_actor:
            supporting_action = CAPITAL_ACTION.search(part)
            if (supporting_action
                    and _capital_action(title_action[0]) == _capital_action(supporting_action[0])
                    and _capital_scope(title[title_action.end():], part[supporting_action.end():])):
                capital = _action_amount(part)
        if financial_event and (headline or same_reporter or (first_summary or follows_reporter) and DIRECT_METRIC.match(part)):
            business = business or bool(METRIC_VALUE.search(part))
        if monitor_event and (headline or same_actor or first_summary and MONITORING_REFERENCE.match(part)):
            monitored = monitored or bool(MONITORING_SCOPE.search(part))
        if deployment_event and (headline or deployed and (
                DEPLOYMENT_REFERENCE.match(part) or same_actor and DEPLOYMENT_CAUSE.search(part))):
            savings = max(savings, max(_amounts(SAVINGS_VALUE, part), default=0))
        deployed = deployment_event and bool(DEPLOYMENT.search(part)) and (headline or same_actor)
        related_incident = headline or same_actor or incident and INCIDENT_REFERENCE.match(part)
        # An explicit name in an incident introduction can be the object of
        # "responds to". The immediately following channel assertion can use
        # a pronoun or the attackers as its subject.
        introduces = SUPPLY_ATTACK.search(part) and re.search(
            r"\b(?:attack|compromise|breach|incident)\b|攻擊|攻击|入侵|事件", part, re.I)
        named_incident = bool(actor and re.search(
            r"(?<![A-Za-z0-9_-])" + re.escape(actor) + r"(?![A-Za-z0-9_-])", part, re.I))
        continues = incident and bool(INCIDENT_CONTINUATION.match(part))
        if (related_incident or introduces and named_incident or continues) and (introduces or continues):
            harm = harm or bool(RELEASE_CHANNEL.search(part) and CHANNEL_HARM.search(part))
            incident = True
        else:
            incident = False
    return capital, savings, business, monitored, harm


OPERATING_CONTRACT = re.compile('^secure[sd]?\\s+(?:(?:a|an|another|additional|fresh)\\s+)*(?:US\\s*)?\\$\\s*[0-9][0-9,]*(?:\\.[0-9]+)?\\s*(?:bn|billion|million|[mb])?\\s+(?:(?:[a-z-]+ ){0,3}(?:contract|order)|(?:[a-z-]+ ){0,2}(?:purchase|supply|sales|service|licensing|distribution|equipment|power|energy|hardware|software|infrastructure|manufacturing|computing|cloud|chip|gpu|generator|capacity|construction|procurement|customer) (?:deal|agreement))\\b', re.I)
FINANCING_TERM = re.compile('\\b(?:credit|loans?|debts?|equity|bond|financing|finance|investment|funding|fundraising|mortgage|lending|series [a-z]|valuation|seed|banking|venture|convertible|facility|facilities)\\b', re.I)
CHANGE_START = re.compile('^(?:has (?:deployed|opened|shipped)|began serving|started serving|now (?:operates|serves|runs)|(?:is )?now (?:generally )?available|went live|entered general availability)\\b|^已(?:上[線线]|投入運作|投入运作|正式開放|正式开放|部署|開始提供|开始提供)', re.I)
PRODUCT_START = re.compile("^(?:'s |’s )?(?:API|platform|model|cluster|inference service|GPU capacity)\\s+(?:is )?(?:now (?:generally )?available|went live|entered general availability)\\b", re.I)
OBJECT_STOP = re.compile('[,，](?![0-9])|\\b(?:but|while|although|whereas)\\b|(?:但|然而)', re.I)
UNCONFIRMED = re.compile('\\b(?:never|no|none|denies|denied|rumored|rumoured|unconfirmed|allegedly|reportedly|campaign|roadmap|pilot plan|tests? for)\\b|否認|否认|並無|未曾|據稱|传闻|傳聞', re.I)


def operating_contract(title, financing):
    phrase = title[financing.start():]
    return bool(OPERATING_CONTRACT.match(phrase) and not FINANCING_TERM.search(phrase))


def bound_live_change(actor, clause, index):
    text = clause.strip()
    subject = EXPLICIT_SUBJECT.match(text) if index == 0 else None
    if actor and text.lower().startswith(actor.lower()):
        tail = text[len(actor):]
        if not re.match(r"^(?:\s|已|['’]s )", tail, re.I):
            return False
    elif subject:
        tail = text[subject.end():]
    else:
        return False
    assertion = OBJECT_STOP.split(tail.lstrip(), maxsplit=1)[0]
    return bool((CHANGE_START.match(assertion) or PRODUCT_START.match(assertion))
                and LIVE_OBJECT.search(assertion) and not LIVE_HEDGE.search(assertion)
                and not UNCONFIRMED.search(assertion))


def score(native, basis, personnel_impact=None, *, model_release=False, access=True, bound_evidence=True, bound_funding=False, products=True, privacy=True):
    """Score a qualified article from its bounded native material."""
    _, title, summary = signal_material.native(native)
    text = title + "\n" + summary
    if not title:
        return {"i": 0, "p": 0, "e": 0, "c": 0, "total": 0, "passes": False}

    capital = bool(re.search(r"acquir|acquisition|merger|收購|收购|併購|并购", title, re.I))
    finance = bool(FINANCE.search(title)) or capital
    legacy_amount = _dollars(text) if finance else 0
    financing = FUNDRAISE.search(title)
    funding = bool(financing and not ACQUISITION_ACTION.search(title, 0, financing.start())
                   and not re.search(r"\b(?:IPO|initial public offering)\b|首次公開募股|首次公开募股", title, re.I))
    if funding and bound_funding and operating_contract(title, financing):
        funding = False
    purchase = bool(PURCHASE_HEADLINE.search(title) and not funding)
    amount = purchase_consideration(title, summary) if purchase else legacy_amount
    realized_savings = _dollars(text) if not purchase and REALIZED_SAVINGS.search(text) and DEPLOYMENT.search(text) else 0
    supply_harm = bool(SUPPLY_ATTACK.search(text) and RELEASE_CHANNEL.search(text) and HARM.search(text))
    monitored_gap = bool(MONITORING.search(text) and re.search(r"\d+(?:\.\d+)?\s*%", summary))
    unit_cost = bool(len(DOLLAR_VALUE.findall(summary)) + len(CENT_VALUE.findall(summary)) >= 2
                     and UNIT_COMPARE.search(summary)
                     and WORK_UNIT.search(text) and QUALITY.search(text))
    industry_title = FACTORY_BRAND.sub("", title)
    deployment = bool(DEPLOYMENT.search(industry_title))
    product = bool(PRODUCT.search(title) and not CONTENT_ONLY.search(title))

    quantified_business = bool(not purchase and re.search(r"revenue|earnings|operating costs?|market share|營收|营收|營運成本|市佔|市占", text, re.I)
                               and (re.search(r"\d+(?:\.\d+)?\s*%", text) or _dollars(text) > 0))
    impact_supply_harm = supply_harm
    if bound_evidence:
        capital_amount, realized_savings, quantified_business, monitored_gap, impact_supply_harm = event_evidence(
            title, summary, finance=finance, purchase=purchase)
        if not purchase:
            amount = capital_amount

    if impact_supply_harm or amount >= 1_000_000_000:
        impact = 40
    elif amount >= 100_000_000 or realized_savings >= 100_000_000 or monitored_gap:
        impact = 30
    elif deployment or unit_cost or (finance and amount > 0):
        impact = 15
    elif product and not CONTENT_ONLY.search(title):
        impact = 5
    else:
        impact = 0

    if quantified_business:
        impact = max(30, impact)
    if basis == "supported_core":
        impact = max(15, impact)

    if basis == "supported_core" or supply_harm or (finance and legacy_amount > 0) or product or deployment:
        proximity = 20
    elif unit_cost:
        proximity = 10
    else:
        proximity = 0

    # A repeated headline supplies an actor and action, but not a second
    # checkable mechanism, affected party, or outcome.
    title_words = set(re.findall(r"[a-z0-9]+", title.lower()))
    new_words = {w for w in re.findall(r"[a-z0-9]+", summary.lower()) if len(w) > 3} - title_words
    cjk_detail = bool(re.search(r"[\u3400-\u9fff]", summary) and len(summary) >= len(title) + 20
                      and title not in summary)
    actual_change = False
    if funding:
        actor = re.split(r"\b(?:has |just )?(?:raises?|raised|secures?|secured|closes?|closed|launches?)\b|"
                         r"(?:完成|獲得|获得|募資|募资|融資|融资)", title, maxsplit=1, flags=re.I)[0].strip()
        clauses = signal_material.cues.CLAUSES.split(summary)
        if bound_funding:
            actual_change = any(bound_live_change(actor, clause, index) for index, clause in enumerate(clauses))
        else:
            actual_change = any(LIVE_CHANGE.search(clause) and LIVE_OBJECT.search(clause)
                and not LIVE_HEDGE.search(clause)
                and (index == 0 and EXPLICIT_SUBJECT.search(clause)
                     or actor and clause.lstrip().lower().startswith(actor.lower() + " "))
                for index, clause in enumerate(clauses))
        impact = 15 if actual_change else min(impact, 15)
        proximity = 20 if actual_change else min(proximity, 10)
    model_ids = _model_ids(title) if model_release else set()
    release_detail = bool(model_ids and not LIVE_HEDGE.search(summary)
        and (any(model_ids & _model_ids(clause) and MODEL_ACCESS.search(clause)
                 for clause in signal_material.cues.CLAUSES.split(summary))
             or model_ids & _model_ids(summary) and MODEL_RANK.search(summary)))
    detailed = ((len(new_words) >= 5 or cjk_detail) and E_DETAIL.search(summary) or release_detail or actual_change
                ) and not CONTENT_ONLY.search(title)
    evidence = 20 if detailed else 10 if title else 0

    if basis == "industry_news" and personnel_impact in (15, 20, 30):
        total = personnel_impact + 20 + evidence + 20
        return {"i": personnel_impact, "p": 20, "e": evidence, "c": 20,
                "total": total, "passes": total >= 70}

    if CONTENT_ONLY.search(title):
        centrality = 0
    elif (OTHER_INDUSTRY.search(industry_title) and deployment) or (capital and re.search(r"(?:AI|OpenAI|Anthropic)[ -]backed|(?:AI|人工智慧).{0,6}(?:支持|支援|投資)", title, re.I) and not re.search(r"\b(?:model|LLM|inference)\b|模型|推理", title, re.I)):
        centrality = 10
    elif basis == "capability_disclosure" or AI_DIRECT.search(text):
        centrality = 20
    else:
        centrality = 0
    if centrality < 20:
        impact = min(15, impact)
    if access and not funding and not capital and not CONTENT_ONLY.search(title):
        impact, proximity, evidence, centrality = access_scores(
            title, summary, (impact, proximity, evidence, centrality), model_release)
    if access and centrality == 20 and not funding:
        impact = max(impact, pathway_impact(title, summary))
    if products and access and centrality == 20 and not (funding or capital or CONTENT_ONLY.search(title)):
        detail = signal_material.product_evidence.evidence(title, summary, model_release)
        if privacy and basis == "industry_news" and signal_material.product_evidence.privacy_change(title, summary):
            impact, proximity, evidence = max(impact, 5), 20, 20
        if detail:
            evidence = 20
            if detail == "vertical":
                impact, proximity = max(impact, 5), 20
    total = impact + proximity + evidence + centrality
    return {"i": impact, "p": proximity, "e": evidence, "c": centrality,
            "total": total, "passes": total >= 70 and (impact >= 30 or proximity == 20)}


def freshness(age_hours):
    """Faster early decay, with the same 48-hour half-value point."""
    return 2 ** -math.sqrt(max(0.0, age_hours) / 48.0)


def rank(impact, selection_class, effective, now):
    value = (impact["total"] + (3 if selection_class == "core" else 0)) * freshness((now - effective).total_seconds() / 3600) / 103
    return round(value, 4)
