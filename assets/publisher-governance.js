(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.AiRadarGovernance = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";
  const POLICY = "publisher-governance-v1";
  const CURRENT_POLICY = "impact-v6.8-data-use";
  const V67 = "impact-v6.7-product-evidence";
  const V66 = "impact-v6.6-funding-evidence";
  const V65 = "impact-v6.5-rollout-plans";
  const V64 = "impact-v6.4-rollout-identity";
  const ROLLOUT_LEGACY_SELECTION = "impact-v6.5-rollout-legacy-selection";
  const V63 = "impact-v6.3-fallback-ranking";
  const V62 = "impact-v6.2-event-evidence";
  const V61 = "impact-v6.1-transaction-consideration";
  const V6 = "impact-v6-impact-pathways";
  const V52 = "impact-v5.2-product-access";
  const V51 = "impact-v5.1-product-access";
  const V5 = "impact-v5-product-access";
  const V4 = "impact-v4-personnel-capital";
  const kinds = ["earnings", "market", "security", "pricing", "benchmark", "model_release"];
  const ordered = (x) => Array.isArray(x) ? x.map(ordered) : x && typeof x === "object"
    ? Object.fromEntries(Object.keys(x).sort().map((k) => [k, ordered(x[k])])) : x;
  const same = (a, b) => JSON.stringify(ordered(a)) === JSON.stringify(ordered(b));
  const unique = (xs) => Array.isArray(xs) && new Set(xs).size === xs.length;
  const subset = (xs, ys) => Array.isArray(xs) && xs.every((x) => ys.includes(x));
  const setSame = (a, b) => unique(a) && unique(b) && a.length === b.length && subset(a, b);
  const compareIds = (a, b) => {
    const left = Array.from(a), right = Array.from(b);
    for (let i = 0; i < Math.min(left.length, right.length); i++) {
      const delta = left[i].codePointAt(0) - right[i].codePointAt(0);
      if (delta) return delta;
    }
    return left.length - right.length;
  };
  const safeUrl = (s) => { try { const u = new URL(s); return /^https?:$/.test(u.protocol) && !u.username && !u.password && String(s).length <= 2048; } catch { return false; } };
  const permitted = (a, use, revision) => a?.publisher?.schema_version === 1 && a.publisher.status === "identified"
    && a.source_policy?.schema_version === 1 && a.source_policy.policy_id === POLICY
    && a.source_policy.registry_revision === revision
    && ["approved", "limited"].includes(a.source_policy.admission_status) && a.source_policy[`allow_${use}`] === true;
  const supported = (a) => (a?.qualification?.core_evidence || []).filter((e) => e.status === "supported").map((e) => e.kind);
  function allowedKinds(event, a) {
    if (a?.qualification?.core_evidence?.some((e) => e.status === "conflict")) return [];
    const required = { security_disclosure: "security", pricing_change: "pricing", model_release: "model_release",
      speed_tier_release: "model_release", platform_availability: "model_release" }[event.identity?.action];
    return supported(a).filter((kind) => !required || required === kind);
  }
  function sameSubject(event, ref) {
    const subject = event.identity?.subject || "";
    if (!/^(?:model|software|product):/.test(subject)) return true;
    const compact = (s) => String(s).normalize("NFKC").toLowerCase().replace(/[^a-z0-9]/g, "");
    return compact(ref.source_material?.title_original || ref.source_material?.title || "").includes(compact(subject.split(":").slice(1).join(":")));
  }

  function validMaterial(a, ref, selectionPolicy) {
    if (!a || typeof a.id !== "string" || !a.id || a.id.length > 256 || !a.ingress || !a.publisher || !a.source_policy
      || !a.qualification || !["in_scope", "out_of_scope", "unknown"].includes(a.qualification.scope)
      || !Array.isArray(a.qualification.core_evidence) || a.qualification.core_evidence.length > 6) return false;
    const evidenceKinds = [];
    for (const e of a.qualification.core_evidence) {
      if (!kinds.includes(e.kind) || !["supported", "insufficient", "conflict"].includes(e.status)
        || !["official_primary", "technical_primary", "editorial_report", "insufficient"].includes(e.basis)
        || !Array.isArray(e.spans) || e.spans.length > 12 || !Array.isArray(e.urls) || e.urls.length > 24
        || !unique(e.urls) || e.urls.some((u) => !safeUrl(u)) || (e.status === "supported" && !e.spans.length)) return false;
      if (!validSpans(e, ref)) return false;
      evidenceKinds.push(e.kind);
    }
    const s = a.supplement_evidence;
    if (!unique(evidenceKinds) || !s || ![null, "industry_news", "capability_disclosure"].includes(s.kind)
      || !unique(s.qualifiers) || !subset(s.qualifiers, ["provider_claim", "unreleased"])
      || !validSpans(s, ref) || !Array.isArray(ref.source_links) || ref.source_links.length > 24
      || ref.source_links.some((u) => !safeUrl(u)) || typeof ref.source_site_name !== "string") return false;
    if (Object.hasOwn(s, "personnel_impact") && (![V4, V5, V51, V52, V6, V61, V62, V63, V64, V66, V67, CURRENT_POLICY, V65, ROLLOUT_LEGACY_SELECTION].includes(selectionPolicy)
      || s.kind !== "industry_news" || ![15, 20, 30].includes(s.personnel_impact))) return false;
    if (s.kind === null) return !s.spans.length && !s.urls.length && !s.qualifiers.length;
    if (a.qualification.scope !== "in_scope" || !s.spans.length || a.qualification.core_evidence.some((e) => e.status === "conflict")) return false;
    const field = ref.source_material.title_original ? "title_original" : "title";
    const bounded = (text) => Array.from(String(text || "").split(/延伸閱讀|延伸阅读|相關文章|相关文章|read more|related articles/i)[0]).slice(0, 1600).join("");
    const title = bounded(ref.source_material[field]), summary = bounded(ref.source_material.summary);
    const spans = [[field, title], ["summary", summary]].filter(([, text]) => text)
      .map(([field, text]) => ({ field, start: 0, end: Array.from(text).length, text }));
    if (!same(s.spans, spans)) return false;
    if (s.kind === "industry_news" && (s.qualifiers.length || a.qualification.core_evidence.length)) return false;
    if (s.kind === "capability_disclosure") {
      const native = `${title}\n${summary}`;
      const unreleased = /\bunreleased\b|\bunpublished\b|not (?:yet )?(?:released|available)|未(?:發[布佈表]|发布|公開|公开)|尚未(?:發[布佈表]|发布|公開|公开)/i.test(native);
      if (!same(s.qualifiers, unreleased ? ["provider_claim", "unreleased"] : ["provider_claim"])) return false;
    }
    return true;
  }

  function validSpans(e, ref) {
    if (!Array.isArray(e.spans) || e.spans.length > 12 || !unique(e.urls) || e.urls.length > 24
      || e.urls.some((u) => !safeUrl(u) || ![ref.url, ...ref.source_links].includes(u))) return false;
    return e.spans.every((span) => {
      const text = ref.source_material?.[span.field];
      return ["title_original", "title", "summary"].includes(span.field) && typeof text === "string"
        && Number.isSafeInteger(span.start) && Number.isSafeInteger(span.end) && span.start >= 0
        && span.end > span.start && span.end <= 100000 && typeof span.text === "string"
        && Array.from(span.text).length <= 1600
        && Array.from(text).slice(span.start, span.end).join("") === span.text;
    });
  }

  function existingKey(ref) {
    if (ref.publisher?.status !== "identified") return false;
    const pid = ref.publisher.publisher_id;
    return ref.corroboration_key === (["aibase", "kr36", "juya"].includes(pid) ? "cn_aggregator" : `publisher:${pid}`);
  }

  const ACCESS_ROLE = /(?:AI[ \t-]*(?:assistant|agent|tool|model|service|助理|代理|工具|模型|服務)|人工智慧(?:助理|代理|工具|模型)|LLM[ \t-]*(?:assistant|agent|service))/i.source;

  const ACCESS_BLOCKED = /傳聞|據傳|暫不開放|不再支援|否認開放|not yet available|denies launching|預計|將於|即將|計畫|尚未開放|未來.{0,12}(?:開放|預覽)|rumou?r|plans? to|will launch|coming soon|how to|懶人包|總整理|raises? .{0,15}million|募資|融資/i;
  function accessBlocked(title, summary) {
    const text = title + "\n" + summary;
    return ACCESS_BLOCKED.test(text) || /[?？…]|尚未|未開放|未开放|尚不|無法註冊|无法注册|限(?:受邀|邀請)|僅限|候補|候补|邀請碼|邀请码|限量測試|封閉測試|封闭测试|尚待|下(?:月|週|周|季度)|明年|預告|預計|即將|計畫|傳聞|據傳|如果|如何|教學|心得|懶人包|\b(?:if|might|may|could|rumou?rs?|reportedly|plans? to|expected to|will (?:launch|open|roll out|be available)|not|never|denies|waitlist(?:ed)?|waiting list|invite.only|invitation.only|select (?:accounts|users)|next (?:month|week|year)|closed (?:beta|preview)|how to|tutorial)\b/i.test(text);
  }

  function accessSubject(title, summary) {
    if (accessBlocked(title, summary)) return null;
    const boundary = /[。！？!?；;\n]|\.(?=\s|$)/;
    const headlines = title.split(boundary);
    const clauses = headlines.concat(summary.split(boundary));
    const action = /(?<![A-Za-z0-9_-])([A-Z][A-Za-z0-9_-]{1,40}(?:[ \t]+[A-Z][A-Za-z0-9_-]{1,40}){0,2}|「[一-鿿]{2,16}」)(?:[ \t]+(?:comes to|is now available (?:in|on|to)|rolls out (?:in|on|to)|opens? public preview (?:in|on|to))[ \t]+(?:[A-Z][A-Za-z0-9_-]+|(?:all|free|paid|enterprise) (?:users|developers|accounts))|[ \t]*在[ \t]*[一-鿿A-Za-z]{2,12}[ \t]*(?:現已|现已|已能|開放|开放|正式開放|正式开放)(?:註冊|注册|使用|公開預覽|公开预览))/g;
    const role = ACCESS_ROLE;
    for (const clause of clauses) {
      for (const match of clause.matchAll(action)) {
        const name = match[1];
        if (["AI", "The", "It", "This", "Service", "Model", "The Model"].includes(name)) continue;
        // The captured name contains no regex operators.
        const subject = "(?<![A-Za-z0-9_-])" + name + "(?![A-Za-z0-9_-])";
        const headlineSignup = new RegExp(subject + "[ \\t]*(?:開放註冊|开放注册|開放公開預覽|开放公开预览)");
        if (!headlines.includes(clause) && !headlineSignup.test(title)) continue;
        const typed = new RegExp(role + "[ \\t,:：-]*" + subject + "|" + subject
          + "[ \\t,：:-]*(?:(?:is |an? |the )+)?" + role, "i");
        if (clauses.some(line => typed.test(line))) return name;
        const channel = new RegExp("\\b(?:put|bring|brings) " + subject
          + "\\b[^A-Z.!?;]{0,235}\\b(?:run|use|access) (?:the |this )" + role);
        if (clauses.some(line => channel.test(line))) return name;
      }
    }
    return null;
  }

  function namedProductAccess(title, summary) {
    return accessSubject(title, summary) !== null;
  }

  const BUSINESS_DELIVERY = /(?: (?:(?:began|started) delivering|now supplies|has supplied) (?:inference|compute) capacity under (?:a |its |the )?(?:supply )?contract|已依供應合約交付(?:推理|運算)容量)/.source;
  const TECH_CHANGE = /(?: (?:now supports|now runs|has enabled|enabled|added support for) (?:asynchronous tool (?:calls|execution)|parallel tool calls|offline inference)|(?:現已支援|已啟用)(?:非同步工具(?:呼叫|執行)|平行工具呼叫|離線推理))/.source;
  const ALL_DEPLOYMENTS = /(?: by default (?:on|in|for) all production deployments|，?並已成為所有生產部署的預設)/.source;
  const RETIRED_RUNTIME = /(?:[, ]+and (?:has )?permanently retired the (?:old|previous) runtime|，?且已永久停用舊執行環境)/.source;
  const OUTAGE = /(?:(?:['’]s outage| reported an outage that) (?:blocked|stopped|disrupted) (?:inference|API requests) in |的服務中斷已造成(?:推理|API 請求)停擺[，,]影響)/.source;
  const LOCAL_REGION = /(?:(?:one|a single|[1-9][0-9]*) regions?\b|一個地區|[1-9][0-9]* 個地區)/.source;
  const ALL_REGIONS = /(?:all regions\b|所有地區)/.source;
  const DATA_LOSS = /(?:[, ]+and caused (?:permanent|irrecoverable) data loss|，?並造成不可恢復的資料損失)/.source;
  const SIGNUP = /(?:[ \t]*在[ \t]*[一-鿿A-Za-z]{2,12}[ \t]*(?:已能|現已|開放|正式開放)註冊(?:使用)?| (?:now accepts registrations|has opened registration) (?:in|for) )/.source;
  const CHANNEL = /(?: (?:now runs|is now available) (?:in|on) [A-Za-z0-9 -]{2,40} without (?:installing|downloading) a separate app|[^A-Z.!?;。]{0,155}rather than requiring (?:them|users) to download a separate application)/.source;
  const UNLOCKED = /(?: (?:has )?(?:removed|lifted) (?:the |its )?(?:subscription|invitation|paid.plan) requirement for all accounts|已對所有帳戶解除(?:付費|邀請)限制)/.source;
  const MIGRATED = /(?: (?:has )?migrated all accounts worldwide(?: to (?:its |the )?new (?:service|platform|channel))?,? and permanently retired the (?:old|previous) access channel|已將全球所有帳戶遷移(?:至新(?:平台|服務|管道))?[，,]?且永久停用舊(?:取得)?管道)/.source;
  const PRICE_CHANGE = /(?: (?:has )?(?:cut|reduced) (?:its |the )?(?:subscription |API )?price from \$([0-9]{1,9}(?:\.[0-9]{1,6})?) to \$([0-9]{1,9}(?:\.[0-9]{1,6})?) per (?:month|request|million tokens) for (?:students|developers|subscribers)\b|已將(?:學生|開發者|付費用戶)方案月費由([0-9]{1,9})元降至([0-9]{1,9})元)/.source;
  // All predicates start immediately after the named subject.
  const atSubject = pattern => new RegExp("^" + pattern, "i");
  const priceChange = atSubject(PRICE_CHANGE);
  const PRODUCT_IMPACT = [
    [40, atSubject(MIGRATED)], [30, atSubject(UNLOCKED)],
    [20, atSubject(SIGNUP)], [20, new RegExp("^" + CHANNEL)],
  ];
  const OPERATIONAL_IMPACT = [
    [40, atSubject(TECH_CHANGE + ALL_DEPLOYMENTS + RETIRED_RUNTIME)], [40, atSubject(OUTAGE + ALL_REGIONS + DATA_LOSS)],
    [30, atSubject(TECH_CHANGE + ALL_DEPLOYMENTS)], [30, atSubject(OUTAGE + ALL_REGIONS)],
    [20, atSubject(TECH_CHANGE)], [20, atSubject(OUTAGE + LOCAL_REGION)], [20, atSubject(BUSINESS_DELIVERY)],
  ];

  function pathwayImpact(title, summary) {
    const hedge = /[?？]|\b(?:may|might|could|would|rumou?r|denies|denied|allegedly|hypothetical|simulation|drill|whether|except|unless|previously|if|never|not|plans? to|expected to)\b|傳聞|據傳|模擬演練|計畫|預計|否認|尚未|並未|假如|除了|演練|曾經/i;
    if (hedge.test(title)) return 0;
    let product = accessSubject(title, summary);
    const lead = title.match(/^(?:The )?([A-Z][A-Za-z0-9_-]{1,45}|「[一-鿿]{2,16}」)/)?.[1];
    const actor = ["AI", "The", "How", "As", "New", "Report"].includes(lead) ? null : lead;
    if (!product && actor && !accessBlocked(title, summary) && new RegExp(ACCESS_ROLE + "[ \\t]+" + actor + "(?![A-Za-z0-9_-])", "i").test(title + "\n" + summary)) product = actor;
    let best = 0;
    for (const name of new Set([product, actor].filter(Boolean))) {
      const anchor = new RegExp("(?<![A-Za-z0-9_-])" + name + "(?![A-Za-z0-9_-])", "g");
      const rules = (name === product ? PRODUCT_IMPACT : []).concat(name === actor ? OPERATIONAL_IMPACT : []);
      for (const line of (title + "\n" + summary).split(/[;；。！？!?\n]|\.(?=\s|$)/)) {
        if (hedge.test(line)) continue;
        for (const match of line.matchAll(anchor)) {
          const tail = line.slice(match.index + name.length);
          const price = name === product && priceChange.exec(tail);
          if (price) {
            const [before, after] = price.slice(1).filter(n => n !== undefined).map(Number);
            if (before > after) best = Math.max(20, best);
          }
          for (const [value, pattern] of rules) {
            if (value > best && pattern.test(tail)) best = value;
          }
        }
      }
    }
    return best;
  }

  // Keep the same bounded purchase assertions as the backend scorer.
  const PURCHASE_HEADLINE = /acquir|acquisition|merger|(?<![A-Za-z])(?:merg(?:es?|ed|ing)\s+with|(?:to |will )?(?:buy|buys|bought)\b)|收購|收购|併購|并购|合併|合并/i;
  const PURCHASE_ENGLISH = /^(.{1,95}?)\s+(?:(?:announced (?:its )?(?:quarterly|annual) earnings(?: today)? and said it\s+)|(?:(?:has )?announced (?:that it |it )?))?(?:(?:has )?((?:completes?|completed|closed) (?:its |the )?(?:(?:acquisition|purchase) of|merger with)|acquired|bought|merged with)|((?:has )?(?:agreed|agrees|will|to) (?:to )?(?:acquire|buy|merge with)|(?:has )?signed (?:a |the )?(?:definitive |binding )?(?:agreement|deal) to (?:acquire|buy|merge with)|is (?:acquiring|buying))|(acquires|buys|merges with))\s+(.+)$/i;
  const PURCHASE_AMOUNT = /(?:(?:(?:US\s*)?\$|USD\b)\s*(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?(?:\s*(?:billion|bn|b|million|m)\b)?(?![0-9]|[,，.][0-9]|\s*%)|(?<![0-9,，.])(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?\s*[億亿萬万]\s*(?:美[元金]|USD)(?![A-Za-z0-9]))/.source;
  const PURCHASE_CHINESE = new RegExp(String.raw`^(.{1,100}?)(?:\s*(?:於|于)?[0-9]{1,2}\s*(?:月[0-9]{1,2}\s*)?日\s*)?(?:(正式完成|完成|已完成|已經|已经|已)|((?:宣布|宣佈|宣告|同意|簽約|签约)(?:[，,]\s*)?(?:將|将)?|將|将))?\s*(?:砸重金|斥巨資|斥巨资|以(?:全股票|全現金|全现金)交易方式)?\s*(?:(?:斥資|斥资|砸|以)\s*(?:約|约)?\s*(${PURCHASE_AMOUNT})\s*(?:(?:全現金|全现金|現金|现金|全股票|股票)(?:交易方式|交易)?\s*)?)?(收購|收购|併購|并购|合併|合并)\s*(.+)$`, "i");
  const PURCHASE_PRICE = new RegExp(String.raw`\s+(?:for\s+(?:about\s+|approximately\s+)?(${PURCHASE_AMOUNT})|in\s+(?:(?:a|an|the)\s+(${PURCHASE_AMOUNT})\s+(?:(?:all-stock|all-cash)\s+)?(?:deal|transaction)\b|(?:a|an|the)\s+(?:deal|transaction)\s+(?:valued at|worth)\s+(${PURCHASE_AMOUNT})))`, "i");
  const PURCHASE_PRICE_ZH = new RegExp(String.raw`(?:[，,]\s*(?:(?:此次|這筆|该|該|這項)\s*)?(?:交易|收購|收购|併購|并购)(?:企業價值|企业价值|總價|总价|金額|金额|對價|对价|價值|价值)(?:為|为|達|达|約|约|共)?\s*(${PURCHASE_AMOUNT})|[，,]\s*(?:買方|买方)將支付\s*(${PURCHASE_AMOUNT}))`, "i");
  const PURCHASE_SPLIT = /(?:,\s+|，|：|:|！|!|\s+[—–]\s+|\s+-\s+|\s+(?:to bolster|to expand|to strengthen|in bid to|as part of|攻|以強化|以强化)\s+|[…])/i;
  const PURCHASE_UNASSERTED = /[?？]|\b(?:rumou?rs?|reportedly|allegedly|if|whether|may|might|could|would|not|never|denies|denied|in talks|plans? to|considering|proposed|previously|formerly|walks away|cancelled|canceled)\b|傳聞|传闻|據傳|据传|洽談|洽谈|擬|拟|否認|否认|未完成|尚未|取消|曾經|曾经/i;
  const UNRELATED_PRICE = /(?:\s*(?:[（(]?\s*(?:market cap|market capitalization|(?:company |equity |pre-money |post-money )?valuation|in (?:funding|revenue)|of (?:funding|revenue)|IPO proceeds|per share|each share|估值|市值|市場規模|市场规模|募資|募资|營收|营收|每股|(?:to|through)\s+[$0-9]|[-–]\s*[$0-9])))/i;
  const PURCHASE_NAME = /[A-Z][A-Za-z0-9&.'’_-]*(?:[ \t]+(?:[A-Z][A-Za-z0-9&.'’_-]*|&))*$/;
  const PURCHASE_BUYER = /^((?:[A-Z][A-Za-z0-9&.'’_-]*)(?:[ \t]+(?:[A-Z][A-Za-z0-9&.'’_-]*|&))*)$/;
  const PURCHASE_NAME_ZH = /[一-鿿]{2,24}$/;
  const AMBIGUOUS_PARTIES = /\b(?:and|or|by|from|after|before|as|while|at|with|valuation|in|on|two|three|whose|which|who|where|to|including)\b|與|与|以及|跟/i;

  function purchaseParty(phrase, chinese, buyer = false) {
    const name = phrase.replace(/^[ \t，,「」『』"“”]+|[ \t，,「」『』"“”]+$/g, "");
    if (AMBIGUOUS_PARTIES.test(name)) return "";
    const pattern = buyer && !chinese ? PURCHASE_BUYER : PURCHASE_NAME;
    const match = name.match(pattern) || (chinese && /^[一-鿿]+$/.test(name) && name.match(PURCHASE_NAME_ZH));
    return match ? match[0].toLowerCase() : "";
  }

  function purchaseMoney(amount) {
    const value = amount.match(/[0-9][0-9,，]*(?:\.[0-9]+)?/)[0];
    const unit = /billion|bn|b\b/i.test(amount) ? 1e9 : /[億亿]/.test(amount) ? 1e8 : /[萬万]/.test(amount) ? 1e4 : /million|m\b/i.test(amount) ? 1e6 : 1;
    return Number(value.replace(/[,，]/g, "")) * unit;
  }

  function purchaseAssertion(clause) {
    if (PURCHASE_UNASSERTED.test(clause)) return null;
    const english = clause.match(PURCHASE_ENGLISH);
    const match = english || clause.match(PURCHASE_CHINESE);
    if (!match) return null;
    const chinese = !english, [buyerText, closed, announced] = match.slice(1, 4);
    const prefix = chinese ? match[4] : null;
    const action = chinese ? match[5] : closed || announced || match[4];
    const detail = match.at(-1);
    const price = detail.match(chinese ? PURCHASE_PRICE_ZH : PURCHASE_PRICE);
    const cut = detail.match(PURCHASE_SPLIT);
    const targetText = detail.slice(0, Math.min(price?.index ?? detail.length, cut?.index ?? detail.length));
    const buyer = purchaseParty(buyerText, chinese, true), target = purchaseParty(targetText, chinese);
    if (!buyer || !target || buyer === target) return null;
    const amounts = prefix ? [purchaseMoney(prefix)] : [];
    if (price && (!cut || price.index <= cut.index) && !UNRELATED_PRICE.test(detail.slice(price.index + price[0].length))) {
      amounts.push(purchaseMoney(price.slice(1).find(value => value !== undefined)));
    }
    const kind = /merg|合[併并]/i.test(action) ? "merger" : "acquisition";
    return { key: JSON.stringify([buyer, target, kind]), stage: closed ? "closed" : announced ? "announced" : "asserted", amounts };
  }

  function purchaseConsideration(title, summary) {
    const headline = purchaseAssertion(title);
    if (!headline) return 0;
    const byStage = new Map();
    for (const clause of summary.split(/[。！？!?；;\n]|\.(?=\s|$)/)) {
      const claim = purchaseAssertion(clause.trim());
      if (!claim || claim.key !== headline.key) continue;
      const values = byStage.get(claim.stage) || new Set();
      claim.amounts.forEach(value => values.add(value));
      byStage.set(claim.stage, values);
    }
    let supporting = byStage.get(headline.stage);
    if (headline.stage === "asserted") {
      const priced = [...byStage.values()].filter(values => values.size);
      if (priced.length > 1) return 0;
      supporting = priced[0];
    }
    const amounts = new Set(headline.amounts.concat([...(supporting || [])]));
    return amounts.size === 1 ? amounts.values().next().value : 0;
  }


  // Keep the event-attribution predicates in sync with supplement_impact.py.
  const I_EVIDENCE_CLAUSE = new RegExp(String.raw`[。！？!?；;\n]|\.(?=\s|$)`, "");
  const I_EVIDENCE_ASIDE = new RegExp(String.raw`[,，]\s*(?=(?:while|whereas|but|and|separately|meanwhile|according to|after|compared with)\b)|[，,]\s*(?=但|另|而|同時|相比|相較)|\s+(?=(?:while|whereas|but|meanwhile|separately)\b)`, "i");
  const I_EVIDENCE_UNASSERTED = new RegExp(String.raw`\b(?:may|might|could|would|if|whether|not|never|will|plans?|planning|proposed|proposes?|expects?|expected|project(?:s|ed|ion|ions)|forecast(?:s|ed)?|estimat(?:e|es|ed)|previously|formerly|last year|years? ago|hypothetical|simulations?|drills?|rumou?rs?|aims?|target(?:s|ed)?|potential|up to|prevent(?:s|ed|ing)?|risk of|to report)\b|尚未|並未|并未|不曾|預計|预计|預估|预估|預測|预测|推估|計畫|计划|擬|拟|可能|據傳|据传|演練|演练|為防|為避免|曾經|曾经|去年|往年|最高可|有望`, "i");
  const I_EVIDENCE_ACTOR = new RegExp(String.raw`^(?:[A-Z][A-Za-z0-9_'-]*)(?:[ \t]+[A-Z][A-Za-z0-9_'-]*)*|^[一-鿿]{2,16}?(?=\s*(?:已|正式|公布|公告|宣布|發布|发布|更新|投資|投资|部署|揭露|報告|營收|营收|財報|财报|監控|监控|供應|供应))`, "");
  const I_EVIDENCE_ACTION = new RegExp(String.raw`^(?:['’]s\b|(?:has\s+)?(?:report\w*|post(?:s|ed)?|record\w*|announc\w*|publish\w*|invest\w*|raise\w*|secur\w*|complet\w*|clos\w*|deploy\w*|delivered|saved|found|reveal\w*|confirm\w*|disclos\w*|said|saw|distribut\w*|suffer\w*|launch\w*|release\w*|is missing|annualized revenue|operating costs?|revenue|earnings|market share|sales)\b|已|正式|公布|公告|宣布|發布|发布|更新|投資|投资|部署|揭露|報告|報告顯示|營收|营收|財報|财报|監控|监控|供應|供应|截至|上市前補交|最新文件|公開遞交|公开递交|第[一二三四0-9]季)`, "i");
  const I_FINANCIAL_ASSERTION = new RegExp(String.raw`\b(?:reports?|reported|posts?|posted|releases?|released|publishes?|published|announc\w*|miss(?:es|ed)|falls? short|tops?|beats?|files?|filed|quarterly results?|financial results?)\b|公告|發布|发布|公布|披露|揭露|財報|财报|季報|季报|年報|年报|業績|业绩|啟動|启动|遞交|递交`, "i");
  const I_FINANCIAL_EVENT = new RegExp(String.raw`(?:\b(?:revenue|earnings|operating costs?|market share|sales)\b|營收|营收|營業收入|营业收入|營運成本|运营成本|市佔(?:率)?|市占(?:率)?)|\b(?:financial results?|quarterly results?|financial report|operating loss|initial public offering)\b|(?<![A-Za-z0-9])(?:IPO|S-1)(?![A-Za-z0-9])|公開遞交申請|公开递交申请|財報|财报|業績|业绩|營業虧損|营业亏损|淨利|净利`, "i");
  const I_METRIC_VALUE = new RegExp(String.raw`(?:\b(?:revenue|earnings|operating costs?|market share|sales)\b|營收|营收|營業收入|营业收入|營運成本|运营成本|市佔(?:率)?|市占(?:率)?)\s*(?:(?:of|was|were|is|at|by|to|up|down|rose|fell|increased|decreased|grew|climbed|declined|dropped|reached|hit|total(?:ed|led)|stood|stalled|came in at|has|jumped|topped|surpassed|approximately|about|nearly|至|達|达|為|为|約|约|增|減|减|成長|增长|下滑|逾|突破|首度突破|首破|衝上|冲上|升至|降至|[季年]增|[季年]減|[季年]减)\s*){0,6}(?:(?:(?:(?:US\s*)?\$|USD\b)\s*(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?(?:\s*(?:billion|bn|b|million|m)\b)?(?![0-9]|[,，.][0-9]|\s*%)|(?<![0-9,，.])(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?\s*[億亿萬万]\s*(?:美[元金]|USD)(?![A-Za-z0-9]))|[0-9]+(?:\.[0-9]+)?\s*(?:%|percent\b|％))|(?:(?:(?:(?:US\s*)?\$|USD\b)\s*(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?(?:\s*(?:billion|bn|b|million|m)\b)?(?![0-9]|[,，.][0-9]|\s*%)|(?<![0-9,，.])(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?\s*[億亿萬万]\s*(?:美[元金]|USD)(?![A-Za-z0-9]))|[0-9]+(?:\.[0-9]+)?\s*(?:%|percent\b|％))\s*(?:(?:of|in|的)\s*)?(?:(?:Q[1-4]|FY\s*[0-9]+|quarterly|annual|annualized|AI)\s+){0,3}(?:\b(?:revenue|earnings|operating costs?|market share|sales)\b|營收|营收|營業收入|营业收入|營運成本|运营成本|市佔(?:率)?|市占(?:率)?)|(?:\b(?:revenue|earnings|operating costs?|market share|sales)\b|營收|营收|營業收入|营业收入|營運成本|运营成本|市佔(?:率)?|市占(?:率)?)\s*(?:新台幣|新臺幣|人民幣)(?:（[^）]{1,6}）)?\s*[0-9]+(?:\.[0-9]+)?\s*[億亿萬万]元?\s*[,，]\s*[季年][增減减]\s*[0-9]+(?:\.[0-9]+)?\s*(?:%|percent\b|％)`, "i");
  const I_CAPITAL_ACTION = new RegExp(String.raw`\b(?:launch(?:es|ed)?(?=\s+(?:a\s+)?\$[^.;]{1,32}\bstock (?:offering|sale)\b)|invests?|invested|committed|commits|allocated|allocates|raises?|raised|secured|secures|closed|closes|completed|completes|priced|prices)\b|(?:已|正式)?(?:投資|投资|投入|斥資|斥资|募集|募得|籌得|筹得|完成|定價|定价)`, "i");
  const I_CAPITAL_VALUE = new RegExp(String.raw`(?:\b(?:launch(?:es|ed)?(?=\s+(?:a\s+)?\$[^.;]{1,32}\bstock (?:offering|sale)\b)|invests?|invested|committed|commits|allocated|allocates|raises?|raised|secured|secures|closed|closes|completed|completes|priced|prices)\b|(?:已|正式)?(?:投資|投资|投入|斥資|斥资|募集|募得|籌得|筹得|完成|定價|定价))\s*(?:(?:an?|another|additional|fresh|about|roughly|approximately|over|more than|its|the|IPO|investment|funding|financing|round|of|at|約|约|逾|超過|超过|共|近|高達|高达|逾)\s*){0,9}((?:(?:(?:US\s*)?\$|USD\b)\s*(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?(?:\s*(?:billion|bn|b|million|m)\b)?(?![0-9]|[,，.][0-9]|\s*%)|(?<![0-9,，.])(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?\s*[億亿萬万]\s*(?:美[元金]|USD)(?![A-Za-z0-9])))`, "i");
  const I_VALUE_CONTEXT = new RegExp(String.raw`^\s*[\(（]?\s*(?:valuat(?:ion|ed)|market (?:size|cap)|revenue|per (?:share|month|year|customer|token)|each share|of (?:another|historical)|估值|市值|市場規模|市场规模|營收|营收|每股|每月)`, "i");
  const I_MONITORING_SCOPE = new RegExp(String.raw`[0-9]+(?:\.[0-9]+)?\s*(?:%|percent\b|％)\s*(?:of\s+)?(?:[\w-]+\s+){0,5}(?:traffic|requests?|calls?|interactions?|workloads?|sessions?|messages?|events?|流量|請求|请求|呼叫|工作負載|工作负载|事件)\s*(?:went unmonitored|(?:was|were) unmonitored|remained unmonitored|without monitoring|unobserved|未受監控|未被監控|未受监控|未被监控)|(?:monitoring gap|unmonitored|unobserved traffic|監控缺口|监控缺口|未受監控|未受监控)\s*(?:affect(?:s|ed|ing)?|cover(?:s|ed|ing)?|in|of|for|accounted for|leaving|波及|影響|影响|涵蓋|覆盖|達|达)?\s*[0-9]+(?:\.[0-9]+)?\s*(?:%|percent\b|％)(?:\s*(?:of\s+)?(?:[\w-]+\s+){0,5}(?:traffic|requests?|calls?|interactions?|workloads?|sessions?|messages?|events?|流量|請求|请求|呼叫|工作負載|工作负载|事件)|(?=\s*(?:[,，]|$)))`, "i");
  const I_MONITORING_REFERENCE = new RegExp(String.raw`^(?:the (?:audit|report|tool|dashboard)|the AI (?:tool|dashboard)|the monitoring gap|該(?:報告|报告|稽核|工具|缺口))\b|^該(?:報告|报告|稽核|工具|缺口)`, "i");
  const I_SAVINGS_VALUE = new RegExp(String.raw`(?:\b(?:saved|cut|reduced)\s+(?:about\s+)?((?:(?:(?:US\s*)?\$|USD\b)\s*(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?(?:\s*(?:billion|bn|b|million|m)\b)?(?![0-9]|[,，.][0-9]|\s*%)|(?<![0-9,，.])(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?\s*[億亿萬万]\s*(?:美[元金]|USD)(?![A-Za-z0-9])))\s+(?:in\s+)?(?:annual\s+)?(?:operating |deployment )?costs?\b|\b(?:realized|delivered|achieved|generated)\s+(?:annual |realized )?(?:cost )?savings of\s+((?:(?:(?:US\s*)?\$|USD\b)\s*(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?(?:\s*(?:billion|bn|b|million|m)\b)?(?![0-9]|[,，.][0-9]|\s*%)|(?<![0-9,，.])(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?\s*[億亿萬万]\s*(?:美[元金]|USD)(?![A-Za-z0-9])))|\b(?:realized|delivered|achieved|generated)\s+((?:(?:(?:US\s*)?\$|USD\b)\s*(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?(?:\s*(?:billion|bn|b|million|m)\b)?(?![0-9]|[,，.][0-9]|\s*%)|(?<![0-9,，.])(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?\s*[億亿萬万]\s*(?:美[元金]|USD)(?![A-Za-z0-9])))\s+in (?:annual |realized )?(?:cost )?savings|(?:已|實際|实际)(?:節省|节省)(?:年度)?(?:營運|运营)?成本\s*((?:(?:(?:US\s*)?\$|USD\b)\s*(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?(?:\s*(?:billion|bn|b|million|m)\b)?(?![0-9]|[,，.][0-9]|\s*%)|(?<![0-9,，.])(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)(?:\.[0-9]+)?\s*[億亿萬万]\s*(?:美[元金]|USD)(?![A-Za-z0-9]))))`, "i");
  const I_DEPLOYMENT_REFERENCE = new RegExp(String.raw`^(?:the|this)\s+(?:deployment|rollout|contract)\b|^(?:該|这|此)(?:部署|合約|合同)`, "i");
  const I_DEPLOYMENT_CAUSE = new RegExp(String.raw`\b(?:from|because of|through|thanks to) (?:this|the) (?:deployment|rollout|contract)\b|因(?:本|該|该|這次|这次)(?:部署|合約|合同)`, "i");
  const I_INCIDENT_REFERENCE = new RegExp(String.raw`^(?:the|this)\s+(?:incident|attack|compromise|breach|release)\b|^(?:該|这|此)(?:事件|攻擊|攻击|調查|调查)`, "i");
  const I_INCIDENT_CONTINUATION = new RegExp(String.raw`^(?:its\s|the (?:attackers?|incident|attack|compromis\w*|package|release|registry)\b|攻擊者|攻击者|駭客|黑客|該(?:事件|攻擊|攻击|套件|版本|調查|调查))`, "i");
  const I_CHANNEL_HARM = new RegExp(String.raw`\b(?:(?:distributed|published|uploaded|pushed|shipped|served|released)\b.{0,90}\b(?:malicious|compromised|tampered|infected)|(?:malicious|compromised|tampered|infected)\b.{0,90}\b(?:was |were )?(?:distributed|published|uploaded|pushed|shipped|served|released)|(?:compromised|hacked|breached|tampered with|took control of)\b.{0,80}\b(?:registry|release|package|channel)|(?:customers?|users?|credentials?|data|accounts?)\s+(?:were|was)\s+(?:compromised|stolen|exposed))\b|(?:惡意|恶意|竊密|窃密).{0,65}(?:上架|發布|发布|散布|推送)|(?:上架|發布|发布|散布|推送).{0,45}(?:惡意|恶意|竊密|窃密)|(?:入侵|操控|控制).{0,35}(?:官方發布|官方发布|套件庫|套件库)`, "i");
  const I_SUPPLY_ATTACK = new RegExp(String.raw`supply.chain|發布鏈|供應鏈|official release|官方發布`, "i");
  const I_RELEASE_CHANNEL = new RegExp(String.raw`(?<![A-Za-z0-9])(?:PyPI|container|registry|published package|malicious version)(?![A-Za-z0-9])|惡意版本|發布渠道`, "i");
  const I_MONITORING = new RegExp(String.raw`\b(?:unmonitored|monitoring gap|unobserved traffic)\b|監控缺口|未受監控`, "i");
  const I_DEPLOYMENT = new RegExp(String.raw`\b(?:deploy\w*|contract|refinery|factory|enterprise rollout)\b|部署|合約|煉油廠`, "i");
  const I_DIRECT_METRIC = new RegExp(String.raw`^(?:(?:its|the company's)\s+(?:annualized |quarterly |annual )?)?(?:\b(?:revenue|earnings|operating costs?|market share|sales)\b|營收|营收|營業收入|营业收入|營運成本|运营成本|市佔(?:率)?|市占(?:率)?)|^(?:the company|the startup|the firm|it|該公司|该公司|該企業|该企业)(?:\b|\s*已)`, "i");
  const I_CJK_METRIC_OWNER = new RegExp(String.raw`([A-Z][A-Za-z0-9_-]*)\s*(?:的)?(?:超|逾|近)?[一二兩三四五六七八九十]+分之[一二兩三四五六七八九十]+(?:營收|营收)`, "");
  const I_FISCAL_SUBJECT = new RegExp(String.raw`(?:^|[！!，,]\s*)([一-鿿]{2,12})\s+(?=Q[1-4]\b|FY\s*[0-9])`, "");
  const I_GENERIC_ACTORS = new Set(["the", "a", "an", "ai", "how", "as", "report", "new", "after", "breaking"]);
  const I_MONEY = new RegExp(PURCHASE_AMOUNT, "gi");

  function sameEvidenceActor(part, actor) {
    return actor && part.toLowerCase().startsWith(actor.toLowerCase())
      && I_EVIDENCE_ACTION.test(part.slice(actor.length).trimStart());
  }

  function evidenceAmount(pattern, part) {
    const matches = [...part.matchAll(new RegExp(pattern.source, "gi"))];
    return Math.max(0, ...matches.filter(match => !I_VALUE_CONTEXT.test(part.slice(match.index + match[0].length)))
      .map(match => purchaseMoney(match.slice(1).find(value => value !== undefined))));
  }

  function actionAmount(part) {
    const action = part.match(I_CAPITAL_ACTION);
    if (!action) return 0;
    const tail = part.slice(action.index);
    const match = tail.match(I_CAPITAL_VALUE);
    return match?.index === 0 && !I_VALUE_CONTEXT.test(tail.slice(match[0].length)) ? purchaseMoney(match[1]) : 0;
  }

  function capitalAction(action) {
    if (/^invest|^commit|^allocat|^投[資资入]|^斥[資资]/i.test(action)) return "investment";
    if (/^rais|^secur|^募集|^募得|^[籌筹]得/i.test(action)) return "raising";
    return "closing";
  }

  function capitalScope(headlineTail, supportTail) {
    const scope = text => text.replace(I_MONEY, "").replace(/^[ \t,，]+|[ \t,，]+$/g, "").toLowerCase();
    const wanted = scope(headlineTail), actual = scope(supportTail);
    return wanted.length >= 8 && /\b(?:in|for|into)\s+\w|[一-鿿]{4}/i.test(wanted)
      && actual.startsWith(wanted) && !/^[\p{L}\p{N}]/u.test(actual.slice(wanted.length));
  }

  function eventEvidence(title, summary, finance, purchase) {
    const lead = title.match(I_EVIDENCE_ACTOR)?.[0];
    const actor = lead && !I_GENERIC_ACTORS.has(lead.toLowerCase()) ? lead : "";
    const owner = title.match(I_CJK_METRIC_OWNER) || title.match(I_FISCAL_SUBJECT);
    const metricActor = owner?.[1] || actor;
    const parts = text => text.split(I_EVIDENCE_CLAUSE).flatMap(sentence => sentence.split(I_EVIDENCE_ASIDE))
      .map(part => part.trim()).filter(Boolean);
    const headlines = parts(title), source = [...headlines, ...parts(summary)];
    const titleAction = finance && !purchase && title.match(I_CAPITAL_ACTION);
    const financialEvent = !purchase && (owner || I_FINANCIAL_EVENT.test(title)
      && (I_FINANCIAL_ASSERTION.test(title) || I_METRIC_VALUE.test(title)));
    const monitorEvent = I_MONITORING.test(title) || /\b(?:audit|monitoring)\b|稽核|監控|监控/i.test(title);
    const deploymentEvent = !purchase && I_DEPLOYMENT.test(title);
    const actorMention = actor && new RegExp("(?<![A-Za-z0-9_-])" + actor + "(?![A-Za-z0-9_-])", "i");
    let capital = 0, savings = 0, business = false, monitored = false, harm = false;
    let incident = false, deployed = false, reported = false;
    for (const [index, part] of source.entries()) {
      const headline = index < headlines.length, firstSummary = index === headlines.length;
      const sameActor = sameEvidenceActor(part, actor);
      const sameReporter = sameEvidenceActor(part, metricActor), followsReporter = reported;
      reported = sameReporter && !headline;
      if (I_EVIDENCE_UNASSERTED.test(part)) {
        incident = deployed = false;
        continue;
      }
      if (titleAction && headline && index === 0) {
        capital = actionAmount(part);
      } else if (titleAction && !capital && firstSummary && sameActor) {
        const actual = part.match(I_CAPITAL_ACTION);
        if (actual && capitalAction(titleAction[0]) === capitalAction(actual[0])
          && capitalScope(title.slice(titleAction.index + titleAction[0].length), part.slice(actual.index + actual[0].length))) {
          capital = actionAmount(part);
        }
      }
      if (financialEvent && (headline || sameReporter || (firstSummary || followsReporter) && I_DIRECT_METRIC.test(part))) {
        business ||= I_METRIC_VALUE.test(part);
      }
      if (monitorEvent && (headline || sameActor || firstSummary && I_MONITORING_REFERENCE.test(part))) {
        monitored ||= I_MONITORING_SCOPE.test(part);
      }
      if (deploymentEvent && (headline || deployed && (
        I_DEPLOYMENT_REFERENCE.test(part) || sameActor && I_DEPLOYMENT_CAUSE.test(part)))) {
        savings = Math.max(savings, evidenceAmount(I_SAVINGS_VALUE, part));
      }
      deployed = deploymentEvent && I_DEPLOYMENT.test(part) && (headline || sameActor);
      const relatedIncident = headline || sameActor || incident && I_INCIDENT_REFERENCE.test(part);
      const introduces = I_SUPPLY_ATTACK.test(part) && /\b(?:attack|compromise|breach|incident)\b|攻擊|攻击|入侵|事件/i.test(part);
      const continues = incident && I_INCIDENT_CONTINUATION.test(part);
      if ((relatedIncident || introduces && actorMention?.test(part) || continues) && (introduces || continues)) {
        harm ||= I_RELEASE_CHANNEL.test(part) && I_CHANNEL_HARM.test(part);
        incident = true;
      } else {
        incident = false;
      }
    }
    return { capital, savings, business, monitored, harm };
  }

  const OPERATING_CONTRACT = new RegExp("^secure[sd]?\\s+(?:(?:a|an|another|additional|fresh)\\s+)*(?:US\\s*)?\\$\\s*[0-9][0-9,]*(?:\\.[0-9]+)?\\s*(?:bn|billion|million|[mb])?\\s+(?:(?:[a-z-]+ ){0,3}(?:contract|order)|(?:[a-z-]+ ){0,2}(?:purchase|supply|sales|service|licensing|distribution|equipment|power|energy|hardware|software|infrastructure|manufacturing|computing|cloud|chip|gpu|generator|capacity|construction|procurement|customer) (?:deal|agreement))\\b", "i");
  const FINANCING_TERM = new RegExp("\\b(?:credit|loans?|debts?|equity|bond|financing|finance|investment|funding|fundraising|mortgage|lending|series [a-z]|valuation|seed|banking|venture|convertible|facility|facilities)\\b", "i");
  const CHANGE_START = new RegExp("^(?:has (?:deployed|opened|shipped)|began serving|started serving|now (?:operates|serves|runs)|(?:is )?now (?:generally )?available|went live|entered general availability)\\b|^已(?:上[線线]|投入運作|投入运作|正式開放|正式开放|部署|開始提供|开始提供)", "i");
  const PRODUCT_START = new RegExp("^(?:'s |’s )?(?:API|platform|model|cluster|inference service|GPU capacity)\\s+(?:is )?(?:now (?:generally )?available|went live|entered general availability)\\b", "i");
  const OBJECT_STOP = new RegExp("[,，](?![0-9])|\\b(?:but|while|although|whereas)\\b|(?:但|然而)", "i");
  const UNCONFIRMED = new RegExp("\\b(?:never|no|none|denies|denied|rumored|rumoured|unconfirmed|allegedly|reportedly|campaign|roadmap|pilot plan|tests? for)\\b|否認|否认|並無|未曾|據稱|传闻|傳聞", "i");

  function operatingContract(title, financing) {
    const phrase = title.slice(financing.index);
    return OPERATING_CONTRACT.test(phrase) && !FINANCING_TERM.test(phrase);
  }

  function boundLiveChange(actor, clause, index, hedge) {
    const text = clause.trim();
    const subject = index === 0 && text.match(/^(?:(?:the|its)\s+(?:company|startup|developer|team)|it)\s+/i);
    let tail;
    if (actor && text.toLowerCase().startsWith(actor)) {
      tail = text.slice(actor.length);
      if (!/^(?:\s|已|['’]s )/i.test(tail)) return false;
    } else if (subject) tail = text.slice(subject[0].length);
    else return false;
    const assertion = tail.trimStart().split(OBJECT_STOP, 1)[0];
    return (CHANGE_START.test(assertion) || PRODUCT_START.test(assertion))
      && /\b(?:API|GPUs?|capacity|inference|clusters?|platform|models?|customers?|users?)\b|算力|叢集|集群|推理|使用者|用戶|用户|客戶|客户|模型/i.test(assertion)
      && !hedge.test(assertion) && !UNCONFIRMED.test(assertion);
  }

  // Keep native evidence aligned with scripts/product_evidence.py.
  function productEvidence(title, summary, modelRelease = false) {
    const BLOCK = /傳聞|否認|預計|尚未|即將|將於|未來|不再|無法|未開放|傳出|不支援|取消|停止|未推出|尚無|[?？…]|\.\.\.|\b(?:rumou?rs?|may|might|could|plans? to|will|not|never|denies|no longer|coming soon|reportedly)\b/iu;
    const VERTICAL = /^(?:The (?:new )?)?([A-Z][A-Za-z0-9.-]+ for [A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+){0,2}) (?:gets smarter with|adds support for|now supports|adds|gets new) /u;
    const FEATURE = /\b(?:improved|expanded|adds?|new|enhanced) [a-z -]{1,45}(search|data|tools|analysis|screening|reports|workflows)\b/gu;
    const MOBILE = /([A-Za-z][A-Za-z0-9.-]+)\s*推出\s*([A-Za-z][A-Za-z0-9.-]+)\s*(?:手機版|行動版|原生行動應用)/u;
    const CONTROL = /(?:可|能|透過手機)[^。；！？\n]{0,65}(?:核准|拒絕|審查|控制|指派)[^。；！？\n]{0,25}(?:指令|程式碼|變更|代理|任務)/u;
    const MODEL = /(?:launches|releases|introduces) ([A-Za-z][A-Za-z0-9-]+) [A-Za-z]*[0-9]+(?:\.[0-9]+)+/iu;
    const LIVE = /^(?:The (?:smaller |new )?model|It) (?:takes|supports|accepts) [^.;!?\n]{1,80} (?:input|inputs) and is (?:rolling out now across|now available in) ([A-Za-z0-9-]+)(?:'s|’s) apps\b/iu;
    const VERSION = /推出\s*([A-Za-z][A-Za-z0-9-]+)\s*([0-9]+(?:\.[0-9]+)+)(?![0-9.])/u;
    const TERMS = /(?:維持|沿用)(?:原有|既有)?定價|價格不變|免費開放|開放下載/u;
    if (!summary || BLOCK.test(title)) return null;
    const live = modelRelease && title.match(MODEL);
    if (live) {
      const clause = summary.split(",", 1)[0], match = clause.match(LIVE);
      if (match && match[1].toLowerCase() === live[1].toLowerCase() && !BLOCK.test(clause)) return "model";
    }
    if (BLOCK.test(summary)) return null;
    const product = title.match(VERTICAL);
    if (product) {
      const name = product[1].replace(/\./g, "\\.");
      const prefix = summary.match(new RegExp("^(?:Explore (?:the new )?)?" + name + "(?: with [\\w.-]+(?: [\\w.-]+)?)?: "));
      if (prefix && new Set([...summary.slice(prefix[0].length).split(/[.;\n]/)[0].toLowerCase().matchAll(FEATURE)].map(m => m[1])).size >= 2) return "vertical";
    }
    const mobile = title.match(MOBILE);
    if (mobile) {
      const [, vendor, name] = mobile;
      const clause = summary.split(/[。；！？\n]/)[0];
      const subject = new RegExp("^" + vendor.replace(/\./g, "\\.") + "(?![A-Za-z0-9.-]).{0,52}推出.{0,24}(?<![A-Za-z0-9.-])"
        + name.replace(/\./g, "\\.") + "(?![A-Za-z0-9.-])", "u");
      if (!["Android", "iOS"].includes(name) && subject.test(clause)
          && clause.includes("Android") && clause.includes("iOS")
          && CONTROL.test(clause) && /AI\s*代理/.test(clause)) return "mobile:" + vendor.toLowerCase() + ":" + name.toLowerCase();
    }
    const version = modelRelease && title.match(VERSION);
    if (version) {
      const name = version[1], number = version[2].replace(/\./g, "\\.");
      if (new RegExp("推出\\s*" + name + "(?: [A-Za-z]+)?\\s*" + number
        + "(?![0-9.])[^。；\\n]{1,120}(?:能力|推理|視覺|程式設計)[^。；\\n]{0,60}(?:" + TERMS.source + ")", "u").test(summary)) return "model";
    }
    return null;
  }

  function privacyChange(title, summary) {
    const DATA_TITLE = /(?<![A-Za-z0-9])(?:AI|ChatGPT|Claude|Gemini)\s*(?:chats?|conversations?|assistant|agent|對話|聊天|助理|代理)/iu;
    const USE = /(?:ad system|targeted ads|personalized (?:[a-z]+ ){0,4}(?:ads|advertising)|ad targeting|advertising|廣告系統|個人化廣告|廣告投放|cross-service (?:sharing|personalization)|across (?:apps|services)|model training|跨服務(?:共享|分享|串接)|模型訓練)/iu;
    const FLOW = /(?:\b(?:feeds?|sends?|shares?|uses?|passes?|connects?)\b|提供|用於|傳送|分享|匯入|送入|串接)[^。；.!?\n]{0,90}(?:ad system|\bads\b|advertising|ad targeting|廣告|across (?:apps|services)|cross-service (?:sharing|personalization)|(?:train models|model training)|跨服務(?:共享|分享|串接)|模型訓練)/iu;
    const DEFAULT_ON = /(?:data sharing|sharing|personalization|model training) is (?:turned |switched )?(?:on|enabled) by default|(?:資料分享|資料共享|個人化設定|資料分享設定|模型訓練)(?:已|為)?預設(?:為)?(?:開啟|啟用|開放)/iu;
    const CONTROL_OFF = /(?:can|may) (?:turn (?:it|this|sharing) off|opt out|disable (?:it|sharing|this))|(?:可|能)(?:以|自行|手動|隨時|在設定中|選擇){0,3}(?:關閉|停用|退出)/iu;
    const UNCERTAIN = /(?:[?？…]|\.\.\.|尚未|否認|傳聞|計畫|預計|將於|即將|不能|不可|無法|取消|並未|不會|不再|未經|\b(?:will|would|could|might|never|not|denies|plans? to|no longer|reportedly|rumou?rs?|cannot|can['’]t|won['’]t|doesn['’]t|isn['’]t)\b)/iu;
    if (!DATA_TITLE.test(title) || !USE.test(title) || UNCERTAIN.test(title)) return false;
    const clauses = summary.split(/[。！!\n]|[.](?=\s|$)/u);
    const names = title.match(/(?<![A-Za-z0-9])[A-Z][A-Za-z0-9-]{2,}/g) || [];
    return clauses.some((clause, index) => {
      if (!DEFAULT_ON.test(clause) || !CONTROL_OFF.test(clause)) return false;
      const context = clauses.slice(Math.max(0, index - 1), index + 1).join(" ");
      const flow = FLOW.test(clause) ? clause : clauses[index - 1] || "";
      if (!/\b(?:chat[s]?|conversations?|preferences|data|history|messages?)\b|對話|偏好|資料|聊天/iu.test(flow)) return false;
      if (flow !== clause && !/^\s*(?:Data sharing|Sharing|Personalization|Model training|資料分享|資料共享|個人化設定|模型訓練)/iu.test(clause)) return false;
      return !UNCERTAIN.test(context) && FLOW.test(flow) && names.some(name =>
        !["The", "New", "How", "Why", "For", "Ads", "Your", "Chat", "Data"].includes(name)
        && new RegExp("(?<![A-Za-z0-9])" + name + "(?![A-Za-z0-9])").test(flow));
    });
  }

  function productKey(native) {
    const bounded = s => Array.from(String(s || "").split(/延伸閱讀|延伸阅读|相關文章|相关文章|read more|related articles/i)[0]).slice(0, 1600).join("");
    const key = productEvidence(bounded(native?.title_original || native?.title), bounded(native?.summary));
    return key?.startsWith("mobile:") ? key : null;
  }

  function impactScore(native, basis, personnelImpact, modelRelease = false, current = true, access = true, generalAccess = true, namedAccess = true, pathways = true, boundPurchase = true, boundEvidence = true, boundFunding = false, products = true, privacy = true) {
    const bounded = (s) => Array.from(String(s || "").split(/延伸閱讀|延伸阅读|相關文章|相关文章|read more|related articles/i)[0]).slice(0, 1600).join("");
    const title = bounded(native?.title_original || native?.title), summary = bounded(native?.summary);
    if (!title) return { i: 0, p: 0, e: 0, c: 0, total: 0, passes: false };
    const text = `${title}\n${summary}`;
    const dollars = (s) => {
      const values = [...s.matchAll(/(?:US\s*)?\$\s*(\d+(?:\.\d+)?)\s*(billion|bn|million|m)\b/gi)]
        .map((m) => Number(m[1]) * (/^(?:billion|bn)$/i.test(m[2]) ? 1e9 : 1e6));
      for (const m of s.matchAll(/(\d+(?:\.\d+)?)\s*(億|万|萬)\s*(?:美[元金]|USD)/gi))
        values.push(Number(m[1]) * (m[2] === "億" ? 1e8 : 1e4));
      return Math.max(0, ...values);
    };
    const capital = /acquir|acquisition|merger|收購|收购|併購|并购/i.test(title);
    const finance = /\b(?:funding|financing|investment|invests?|offering|stock sale|raises?|raised|secures?|secured)\b|融資|募資|投資|股票發行/i.test(title) || capital;
    const legacyAmount = finance ? dollars(text) : 0;
    const financing = current && title.match(/\b(?:fundrais\w*|funding round|financing round|stock offering|stock sale)\b|\b(?:announc\w*|clos\w*|secur\w*|rais\w*|receiv\w*|obtain\w*)\b.{0,36}\b(?:funding|financing|bank loans?|credit facilit(?:y|ies))\b|\b(?:raises?|raised|secures?|secured)\s+(?:(?:an?|another|additional|fresh)\s+)*(?:US\s*)?\$\s*\d|融資|融资|募資|募资|募得|股票發行|股票发行|銀行授信|银行授信/i);
    const funding = financing && !(boundFunding && operatingContract(title, financing)) && !/\b(?:IPO|initial public offering)\b|首次公開募股|首次公开募股/i.test(title)
      && !/\b(?:acquires|acquired|merges|merged)\b|(?:正式|已)?(?:收購|收购|併購|并购)/i.test(title.slice(0, financing.index));
    const purchase = boundPurchase && !funding && PURCHASE_HEADLINE.test(title);
    let amount = purchase ? purchaseConsideration(title, summary) : legacyAmount;
    let savings = !purchase && /\b(?:annual cost savings|realized savings|saved in operating costs)\b|年度節省成本|已節省成本/i.test(text)
      && /\b(?:deploy\w*|contract|refinery|factory|enterprise rollout)\b|部署|合約|煉油廠/i.test(text) ? dollars(text) : 0;
    const supplyHarm = /supply.chain|發布鏈|供應鏈|official release|官方發布/i.test(text)
      && /(?<![A-Za-z0-9])(?:PyPI|container|registry|published package|malicious version)(?![A-Za-z0-9])|惡意版本|發布渠道/i.test(text)
      && /\b(?:attack|compromis\w*|malicious|stolen|breach|hacked|exfiltrat\w*)\b|入侵|惡意|竊取|外洩/i.test(text);
    let monitoredGap = /\b(?:unmonitored|monitoring gap|unobserved traffic)\b|監控缺口|未受監控/i.test(text)
      && /\d+(?:\.\d+)?\s*%/.test(summary);
    const unitCost = ([...summary.matchAll(/\$\s*\d+(?:\.\d+)?/g)].length
      + [...summary.matchAll(/\b\d+(?:\.\d+)?\s+cents?\b/gi)].length >= 2)
      && /\b(?:instead of|versus|vs\.?|compared (?:with|to))\b|對比|相較於/i.test(summary)
      && /\b(?:per|an?|one)\s+(?:hour|video|token|request|image|task)\b|每(?:小時|次|張|百萬)|一小時/i.test(text)
      && /\b(?:quality|accuracy|performance|scor\w*|error|benchmark)\b|品質|準確|效能|評測/i.test(text);
    const industryTitle = title.replace(/\bFactory(?:['’]s)?(?=\s+(?:Droid\b|(?:releases?|released|launches?|launched|introduces?|introduced)\s+Droid\b))/g, "");
    const deployment = /\b(?:deploy\w*|contract|refinery|factory|enterprise rollout)\b|部署|合約|煉油廠/i.test(industryTitle);
    const content = /\b(?:clip|trailer|video generated|film|Odyssey)\b|影片片段|電影預告/i.test(title);
    const product = /\b(?:launch\w*|releas\w*|introduc\w*|unveil\w*|open.sourc\w*|redesign|update|integration|platform|tool)\b|推出|發布|開源|改版|更新|平台|工具/i.test(title) && !content;
    let quantifiedBusiness = !purchase && /revenue|earnings|operating costs?|market share|營收|营收|營運成本|市佔|市占/i.test(text)
      && (/\d+(?:\.\d+)?\s*%/.test(text) || dollars(text) > 0);
    let impactSupplyHarm = supplyHarm;
    if (boundEvidence) {
      const bound = eventEvidence(title, summary, finance, purchase);
      if (!purchase) amount = bound.capital;
      savings = bound.savings;
      quantifiedBusiness = bound.business;
      monitoredGap = bound.monitored;
      impactSupplyHarm = bound.harm;
    }
    let i = impactSupplyHarm || amount >= 1e9 ? 40 : amount >= 1e8 || savings >= 1e8 || monitoredGap ? 30
      : deployment || unitCost || (finance && amount > 0) ? 15 : product ? 5 : 0;
    if (quantifiedBusiness) i = Math.max(30, i);
    if (basis === "supported_core") i = Math.max(15, i);
    let p = basis === "supported_core" || supplyHarm || (finance && legacyAmount > 0) || product || deployment ? 20 : unitCost ? 10 : 0;
    const titleWords = new Set((title.toLowerCase().match(/[a-z0-9]+/g) || []));
    const newWords = new Set((summary.toLowerCase().match(/[a-z0-9]+/g) || []).filter((w) => w.length > 3 && !titleWords.has(w)));
    const cjkDetail = /[\u3400-\u9fff]/.test(summary) && Array.from(summary).length >= Array.from(title).length + 20 && !summary.includes(title);
    const detail = /\b(?:because|after|using|uses?|found|affect\w*|caus\w*|result\w*|includ\w*|add\w*|built?|deplo\w*|test\w*|quality|sav\w*|customer\w*|closed|expand\w*|leaked|entered|scor\w*)\b|引入|功能|發現|发现|影響|影响|造成|結果|结果|採用|采用|測試|测试|節省|节省|外洩|外泄|憑證|凭证|渠道/i.test(summary);
    const hedge = /\b(?:plans?|intends?|aims?|hopes?|would|could|might|not|if|expects?|projected|will)\b|計劃|计划|擬|拟|可能|預計|预计|尚未|並未|并未/i;
    const clauses = summary.split(/[。;；\n]|(?<=[a-z])\.\s+/);
    let actualChange = false;
    if (funding) {
      const actor = title.split(/\b(?:has |just )?(?:raises?|raised|secures?|secured|closes?|closed|launches?)\b|(?:完成|獲得|获得|募資|募资|融資|融资)/i, 1)[0].trim().toLowerCase();
      actualChange = clauses.some((clause, index) => boundFunding ? boundLiveChange(actor, clause, index, hedge) :
        /\b(?:now generally available|now available|went live|entered general availability|has deployed|has opened|has shipped|began serving|started serving|now operates|now serves|now runs)\b|已(?:上[線线]|投入運作|投入运作|正式開放|正式开放|部署|開始提供|开始提供)/i.test(clause)
        && /\b(?:API|GPUs?|capacity|inference|clusters?|platform|models?|customers?|users?)\b|算力|叢集|集群|推理|使用者|用戶|用户|客戶|客户|模型/i.test(clause)
        && !hedge.test(clause) && ((index === 0 && /^\s*(?:(?:the|its)\s+(?:company|startup|developer|team)|it)\s+/i.test(clause))
          || (actor && clause.trimStart().toLowerCase().startsWith(actor + " "))));
      i = actualChange ? 15 : Math.min(i, 15);
      p = actualChange ? 20 : Math.min(p, 10);
    }
    const modelIds = (s) => [...s.matchAll(/\b(?:GPT|Claude|Gemini|Grok|Qwen|DeepSeek|Llama|Mistral|Voxtral|GLM|Kimi)[\s\-‐‑–]*(?:(?:Opus|Sonnet|Haiku)\s+)?[vVkK]?\d+(?:\.\d+)*(?:[\s\-‐‑–]+(?:Astra|Sol|Luna|Pro|Max|Mini|Nano|Flash|Lite|Preview)\b)*/gi)]
      .map(m => m[0].toLowerCase().replace(/[^a-z0-9.]/g, ""));
    const titleModels = current && modelRelease ? modelIds(title) : [];
    const sameModel = (text) => modelIds(text).some(id => titleModels.includes(id));
    const releaseDetail = titleModels.length && !hedge.test(summary)
      && (clauses.some(clause => sameModel(clause)
        && /\b(?:now (?:generally )?available|generally available|available now)\b.{0,90}\b(?:API|Copilot|ChatGPT|Codex|Bedrock|Vertex AI|AI Studio|Azure)\b|(?:正式|現已|现已).{0,14}(?:開放|开放|上[線线]).{0,50}(?:API|Copilot|ChatGPT|Codex|Bedrock|Vertex AI)/i.test(clause))
        || (sameModel(summary) && /\b(?:benchmark|index|leaderboard)\b.{0,90}\b(?:ranks?|placed|ranked)\s+(?:first|second|third|fourth|fifth|#?\d+)(?![A-Za-z0-9])/i.test(summary)));
    let e = ((newWords.size >= 5 || cjkDetail) && detail || releaseDetail || actualChange) && !content ? 20 : 10;
    if (basis === "industry_news" && [15, 20, 30].includes(personnelImpact)) {
      const total = personnelImpact + 20 + e + 20;
      return { i: personnelImpact, p: 20, e, c: 20, total, passes: total >= 70 };
    }
    let c = content ? 0 : /\b(?:refinery|oil|bank|hospital|factory|manufacturer)\b|煉油廠|銀行|醫院|製造/i.test(industryTitle) && deployment || capital && /(?:AI|OpenAI|Anthropic)[ -]backed|(?:AI|人工智慧).{0,6}(?:支持|支援|投資)/i.test(title) && !/\b(?:model|LLM|inference)\b|模型|推理/i.test(title) ? 10
      : basis === "capability_disclosure" || /(?<![A-Za-z])(?:AI|LLM|GPT|Claude|Copilot|LiteLLM|OpenAI|Anthropic|Nvidia|Meta|Qwen)(?![A-Za-z])|\bmodel\b|人工智慧|模型|機器學習/i.test(text) ? 20 : 0;
    if (c < 20) i = Math.min(15, i);
    if (access && !content && !funding && !capital && !ACCESS_BLOCKED.test(text)) {
      const measuredRelease = modelRelease && /has released|已發布|已釋出/i.test(summary)
        && /(?:index|benchmark|評測).{0,90}(?:ties with|ranks|排名|並列)/i.test(summary);
      const names = title.match(/[A-Z][A-Za-z]{2,}/g) || [];
      const documentedRelease = generalAccess && c === 20 && names.some(name => summary.includes(name))
        && /開源.{0,40}(?:框架|工具|套件)|開放(?:權重)?模型|開放.{0,16}(?:預覽|測試)|in public preview|open[- ]source (?:AI |agent )?(?:framework|toolkit|library)|open[- ]weight model/i.test(summary) && /推出|發布|釋出|上線|released?|launched?|can now|now available/i.test(summary)
        && /供.{1,35}開發者.{0,40}(?:建置|開發|使用)|新增.{1,16}工具呼叫|讓.{0,15}開發人員可|developers can (?:build|run|deploy|install)|can now (?:flag|scan|install|run|deploy)/i.test(summary.split(title).join(""));
      if (documentedRelease && !(namedAccess && measuredRelease)) {
        i = Math.max(i, 5);
        p = 20;
        e = 20;
      }
      const product = /Gemini(?: Notebook| Tasks)?|ChatGPT(?: Dots)?|Claude(?: Artifacts)?|AWS Marketplace|AWS(?=.{0,12}開放)|AI Factories|Amazon Bedrock|OpenAI|Anthropic|Copilot|SageMaker|Perplexity/i, action = /開放|开放|上線|上线|首度支援|開始支援|免費提供|免费提供|現在都能|推出.{0,35}預覽版|now available|generally available|rolls? out/i, scope = /歐洲經濟區|歐盟|英國|瑞士|[0-9]+\s*個國家|全球.{0,8}(?:網站|用戶|使用者)|免費用戶|付費用戶|\bPlus\b|\bEnterprise\b|自有資料中心|地端部署|本地部署|API|MCP|桌面 App|AWS Marketplace/i;
      if (measuredRelease) e = 20;
      const legacyAccess = product.test(title) && [title, ...summary.split(/[。！？\n]|(?<=\.)\s+/)]
        .some(v => product.test(v) && action.test(v) && scope.test(v));
      // The producer handles measured and documented releases before ordinary access.
      const releaseHandled = namedAccess && (measuredRelease || documentedRelease);
      if (!releaseHandled && (legacyAccess || (namedAccess && namedProductAccess(title, summary)))) {
        const extra = summary.split(title).join("");
        if (/透過.{1,36}(?:執行|使用|存取)|可處理.{2,25}|公開預覽期間免費|帳號尚未支援|從分享選單|Install as app|AI 代理.{0,35}購買|通過.{1,30}部署/i.test(extra) || [...extra.matchAll(/歐洲經濟區|歐盟|英國|瑞士|[0-9]+\s*個國家|全球.{0,8}(?:網站|用戶|使用者)|免費用戶|付費用戶|\bPlus\b|\bEnterprise\b|自有資料中心|地端部署|本地部署|API|MCP|桌面 App|AWS Marketplace/gi)].some(m => !title.toLowerCase().includes(m[0].toLowerCase()))) e = 20;
        i = Math.max(i, /自有資料中心|地端部署|本地部署|on.premises/i.test(text) ? 15 : 5);
        p = 20;
        c = 20;
      }
    }
    if (pathways && access && c === 20 && !funding) i = Math.max(i, pathwayImpact(title, summary));
    if (products && access && c === 20 && !funding && !capital && !content) {
      const evidence = productEvidence(title, summary, modelRelease);
      if (privacy && basis === "industry_news" && privacyChange(title, summary)) {
        i = Math.max(i, 5); p = 20; e = 20;
      }
      if (evidence) e = 20;
      if (evidence === "vertical") { i = Math.max(i, 5); p = 20; }
    }
    const total = i + p + e + c;
    return { i, p, e, c, total, passes: total >= 70 && (i >= 30 || p === 20) };
  }

  // Same bounded default selection as the producer. Filtering is deliberately
  // left to the reader; the overlay retains all candidates.
  function rank(impact, selectionClass, effective, now = Date.now()) {
    const age = Math.max(0, (now - Date.parse(effective)) / 3600000);
    const value = (impact.total + (selectionClass === "core" ? 3 : 0)) * 2 ** -Math.sqrt(age / 48) / 103;
    return Math.round(value * 10000) / 10000;
  }

  function selectionTier(impact) {
    if (impact?.passes) return "primary";
    return impact?.total >= 65 && impact.e === 20 && impact.p === 20 ? "fallback" : null;
  }

  function selectionPool(decisions, mixed = true) {
    const eligible = decisions.filter(d => d.featured_eligible);
    const primary = eligible.filter(d => selectionTier(d.supplement_impact) === "primary");
    const fallback = eligible.filter(d => selectionTier(d.supplement_impact) === "fallback");
    if (mixed && primary.length < 3) return primary.concat(fallback);
    return primary.length ? primary : fallback;
  }

  function selectIds(decisions, limit = 20, target = 5, mixed = true, boundPurchase = true, boundEvidence = true, protectFallback = false, dedupeLegacyRollout = false, products = true) {
    const selected = [], counts = new Map();
    const rest = selectionPool(decisions, mixed);
    const primaries = rest.filter(d => d.supplement_impact.passes).length;
    if (mixed) target = Math.min(target, Math.max(primaries, Math.min(3, primaries + 2)));
    const newlyAdmitted = d => {
      if (!protectFallback || !mixed || d.supplement_impact.passes || !d.featured_primary_item.source_material || !d.eligibility_basis) return false;
      const previous = impactScore(d.featured_primary_item.source_material, d.eligibility_basis, null,
        d.featured_business_events?.includes("model_release"), true, false, true, true, true, boundPurchase, boundEvidence);
      return !selectionTier(previous) && !same(previous, d.supplement_impact);
    };
    if (rest.length && selectionTier(rest[0].supplement_impact) === "fallback") target = Math.min(target, 2);
    const key = d => d.featured_primary_item.corroboration_key || `publisher:${d.featured_primary_item.publisher.publisher_id}`;
    const seenRollouts = new Set();
    while (rest.length && selected.length < Math.min(limit, target)) {
      rest.sort((a,b) => Number(b.supplement_impact.passes) - Number(a.supplement_impact.passes)
        || Number(newlyAdmitted(a)) - Number(newlyAdmitted(b)) || (-a.featured_score + .03 * (counts.get(key(a)) || 0))
        - (-b.featured_score + .03 * (counts.get(key(b)) || 0)) || compareIds(a.brief_event_id,b.brief_event_id));
      const d=rest.shift();
      const native = d.featured_primary_item.source_material;
      const title = native?.title_original || native?.title || "";
      const product = title.match(/ChatGPT Dots|Gemini Tasks/i)?.[0]?.toLowerCase();
      if (dedupeLegacyRollout && mixed && product && /歐洲經濟區|歐盟|英國|瑞士/.test(title) && /開放|上線|擴大/.test(title)) {
        if (seenRollouts.has(product)) continue;
        seenRollouts.add(product);
      }
      const productId = products && productKey(native);
      if (productId && seenRollouts.has(productId)) continue;
      if (productId) seenRollouts.add(productId);
      selected.push(d.brief_event_id); counts.set(key(d),(counts.get(key(d)) || 0)+1);
    }
    return selected;
  }

  const MIXED_POLICIES = [V5, V51, V52, V6, V61, V62, V63, V64, V66, V67, CURRENT_POLICY, V65, ROLLOUT_LEGACY_SELECTION];
  const BOUND_PURCHASE_POLICIES = [V61, V62, V63, V64, V66, V67, CURRENT_POLICY, V65, ROLLOUT_LEGACY_SELECTION];
  const BOUND_EVIDENCE_POLICIES = [V62, V63, V64, V66, V67, CURRENT_POLICY, V65, ROLLOUT_LEGACY_SELECTION];

  function impactForPolicy(native, basis, personnel, modelRelease, policy) {
    const access = MIXED_POLICIES.includes(policy);
    return impactScore(native, basis, personnel, modelRelease, access || policy === V4, access,
      [V51, V52, V6, V61, V62, V63, V64, V66, V67, CURRENT_POLICY, V65, ROLLOUT_LEGACY_SELECTION].includes(policy),
      [V52, V6, V61, V62, V63, V64, V66, V67, CURRENT_POLICY, V65, ROLLOUT_LEGACY_SELECTION].includes(policy),
      [V6, V61, V62, V63, V64, V66, V67, CURRENT_POLICY, V65, ROLLOUT_LEGACY_SELECTION].includes(policy),
      BOUND_PURCHASE_POLICIES.includes(policy), BOUND_EVIDENCE_POLICIES.includes(policy), [V66, V67, CURRENT_POLICY].includes(policy), [V67, CURRENT_POLICY].includes(policy), policy === CURRENT_POLICY);
  }

  function selectForPolicy(decisions, policy) {
    return selectIds(decisions, 20, 5, MIXED_POLICIES.includes(policy),
      BOUND_PURCHASE_POLICIES.includes(policy), BOUND_EVIDENCE_POLICIES.includes(policy), ![V63, V64, V66, V67, CURRENT_POLICY, V65, ROLLOUT_LEGACY_SELECTION].includes(policy), ![V64, V66, V67, CURRENT_POLICY, V65].includes(policy), [V67, CURRENT_POLICY].includes(policy));
  }

  function valid(parent, now = Date.now()) {
    try {
      const g = parent?.publisher_governance, p = parent?.brief_events;
      if (!g || !p || g.record_type !== "publisher_governance_projection" || g.schema_version !== 2
        || !["impact-v3-empty-fallback", V4, V5, V51, V52, V6, V61, V62, V63, V64, V66, V67, CURRENT_POLICY, V65, ROLLOUT_LEGACY_SELECTION].includes(g.selection_policy) || g.default_visible_limit !== 5
        || g.policy_id !== POLICY || g.status !== "ready" || !/^[0-9a-f]{64}$/.test(g.registry_revision || "")
        || !/^pg2_[0-9a-f]{24}$/.test(g.generation_id || "") || !/^bg1_[0-9a-f]{24}$/.test(p.generation_id || "")
        || !/^[0-9a-f]{64}$/.test(p.state_revision || "") || !["ready", "recovered"].includes(p.status)
        || p.record_type !== "brief_event_projection" || p.history_complete !== false
        || p.matcher_version !== "brief-event-v1" || p.schema_version !== 1
        || !Number.isFinite(Date.parse(g.generated_at)) || Date.parse(g.generated_at) > now + 300000
        || g.generated_at !== parent.generated_at || g.generated_at !== p.generated_at
        || g.brief_generation_id !== p.generation_id || g.brief_state_revision !== p.state_revision
        || !Array.isArray(g.articles) || g.articles.length > 100000 || !Array.isArray(g.events) || g.events.length > 10000
        || !Array.isArray(p.events) || p.events.length > 10000 || !unique(p.selected_event_ids)
        || !g.diagnostics || !Array.isArray(g.diagnostics.errors) || g.diagnostics.errors.length
        || new TextEncoder().encode(JSON.stringify(g)).length > 8388608
        || new TextEncoder().encode(JSON.stringify(p)).length > 8388608) return false;
      const articles = new Map(g.articles.map((a) => [a.id, a]));
      const events = new Map(p.events.map((e) => [e.brief_event_id, e]));
      const decisions = new Map(g.events.map((e) => [e.brief_event_id, e]));
      if (articles.size !== g.articles.length || events.size !== p.events.length || decisions.size !== g.events.length
        || !setSame([...events.keys()], [...decisions.keys()])) return false;
      const refIds = new Set(), eligible = [];
      for (const [eid, event] of events) {
        const d = decisions.get(eid);
        if (!/^be1_[0-9a-f]{24}$/.test(eid) || !/^bp1_[0-9a-f]{24}$/.test(event.active_phase_id || "")
          || d.active_phase_id !== event.active_phase_id || !Array.isArray(event.sources) || !unique(event.member_article_ids)
          || !Array.isArray(event.business_events) || typeof d.featured_eligible !== "boolean"
          || !unique(d.support_article_ids) || !unique(d.qualified_corroboration_keys)
          || !Number.isSafeInteger(d.qualified_source_count) || d.qualified_source_count < 0) return false;
        const refs = new Map(event.sources.map((r) => [r.id, r]));
        if (refs.size !== event.sources.length || !setSame([...refs.keys()], event.member_article_ids) || !refs.has(event.primary_item?.id)) return false;
        for (const [rid, ref] of refs) {
          const a = articles.get(rid), sp = a?.source_policy;
          refIds.add(rid);
          if (!validMaterial(a, ref, g.selection_policy) || sp.schema_version !== 1 || sp.policy_id !== POLICY || sp.registry_revision !== g.registry_revision
            || !["approved", "limited", "unreviewed", "excluded"].includes(sp.admission_status)
            || !Number.isSafeInteger(sp.source_tier_rank) || sp.source_tier_rank < 0 || sp.source_tier_rank > 9
            || ["allow_general", "allow_featured", "allow_radar"].some((k) => typeof sp[k] !== "boolean")
            || !["active_phase", "past_phase", "context_unknown"].includes(ref.role)
            || !/^bp1_[0-9a-f]{24}$/.test(ref.phase_id || "") || !safeUrl(ref.url)
            || ["ingress", "publisher", "source_policy"].some((k) => !same(ref[k], a[k]))
            || (sp.admission_status === "unreviewed" && (sp.source_tier !== "watchlist" || sp.source_tier_rank !== 6 || sp.allow_featured || sp.allow_radar))
            || (sp.admission_status === "excluded" && (sp.allow_general || sp.allow_featured || sp.allow_radar))) return false;
        }
        const core = [], supplements = [];
        const inWindow = event.eligible === true && Date.parse(event.effective_at) <= Date.parse(g.generated_at)
          && Date.parse(g.generated_at) < Date.parse(event.expires_at);
        for (const [rid, ref] of refs) {
          const a = articles.get(rid);
          if (!inWindow || ref.role !== "active_phase" || ref.phase_id !== event.active_phase_id || !existingKey(ref)
            || !permitted(a, "featured", g.registry_revision)) continue;
          if (a.qualification.scope === "in_scope" && allowedKinds(event, a).length && sameSubject(event, ref)) core.push(rid);
          else if (event.identity?.action === "article" && a.supplement_evidence.kind) supplements.push(rid);
        }
        const expectedSupport = core.length ? core : supplements;
        if (!setSame(d.support_article_ids, expectedSupport) || d.featured_eligible !== Boolean(expectedSupport.length)
          || !Array.isArray(d.support_scores) || !unique(d.support_scores.map((s) => s.article_id))
          || !setSame(d.support_scores.map((s) => s.article_id), expectedSupport)
          || d.support_scores.some((s) => typeof s.score !== "number" || !Number.isFinite(s.score) || s.score < 0 || s.score > 1)) return false;
        const keys = new Set();
        for (const rid of d.support_article_ids) {
          const ref = refs.get(rid), a = articles.get(rid);
          if (!ref || !event.member_article_ids.includes(rid) || ref.role !== "active_phase" || ref.phase_id !== event.active_phase_id
            || !permitted(a, "featured", g.registry_revision) || a.qualification.scope !== "in_scope"
            || (core.length && (!allowedKinds(event, a).length || !sameSubject(event, ref)))) return false;
          if (ref.corroboration_key) keys.add(ref.corroboration_key);
        }
        if (keys.size !== d.qualified_source_count || !setSame([...keys], d.qualified_corroboration_keys)) return false;
        if (d.featured_eligible) {
          const primary = d.featured_primary_item, rid = d.featured_primary_article_id;
          if (event.eligible !== true || !(Date.parse(event.effective_at) <= Date.parse(g.generated_at)
            && Date.parse(g.generated_at) < Date.parse(event.expires_at)) || !Number.isFinite(Date.parse(event.expires_at))
            || Date.parse(event.expires_at) - Date.parse(event.effective_at) !== 86400000
            || !d.support_article_ids.includes(rid) || primary?.id !== rid || !safeUrl(primary.url)
            || typeof primary.title !== "string" || primary.title.length > 20000
            || !same(primary, { ...refs.get(rid), business_events: d.featured_business_events })
            || typeof d.featured_score !== "number" || !Number.isFinite(d.featured_score) || d.featured_score < 0 || d.featured_score > 1
            || !unique(d.featured_business_events) || !unique(d.disclosure_flags)) return false;
          const scores = new Map(d.support_scores.map((s) => [s.article_id, s.score]));
          const ranked = [...expectedSupport].sort((a, b) => scores.get(b) - scores.get(a)
            || articles.get(a).source_policy.source_tier_rank - articles.get(b).source_policy.source_tier_rank || compareIds(a, b));
          const s = articles.get(rid).supplement_evidence;
          const impact = d.supplement_impact;
          if (!same(impact, impactForPolicy(primary.source_material, d.eligibility_basis, s.personnel_impact,
            core.length > 0 && allowedKinds(event, articles.get(rid)).includes("model_release"), g.selection_policy))
            || d.selection_tier !== selectionTier(impact)) return false;
          for (const id of expectedSupport) {
            const evidence = articles.get(id).supplement_evidence;
            const basis = core.length ? "supported_core" : evidence.kind;
            const modelRelease = core.length > 0 && allowedKinds(event, articles.get(id)).includes("model_release");
            const expectedScore = rank(impactForPolicy(refs.get(id).source_material, basis,
              evidence.personnel_impact, modelRelease, g.selection_policy), d.selection_class,
              event.effective_at, Date.parse(g.generated_at));
            if (scores.get(id) !== expectedScore) return false;
          }
          if (ranked[0] !== rid || d.featured_score !== scores.get(rid)
            || d.selection_class !== (core.length ? "core" : "supplement")
            || d.eligibility_basis !== (core.length ? "supported_core" : s.kind)
            || !same(d.featured_business_events, core.length ? allowedKinds(event, articles.get(rid)) : [])
            || !same(d.disclosure_flags, core.length ? [] : s.qualifiers)
            || !same(primary.business_events, d.featured_business_events)) return false;
          if (d.featured_news_summary !== null) {
            if (typeof d.featured_news_summary !== "string" || d.featured_news_summary.length > 2000
              || d.summary_article_id !== rid || event.primary_item.id !== rid || event.news_summary !== d.featured_news_summary) return false;
          } else if (d.summary_article_id !== null) return false;
          eligible.push(eid);
        } else if (["selection_tier", "selection_class", "eligibility_basis", "featured_primary_article_id", "featured_primary_item", "featured_score", "featured_news_summary", "summary_article_id", "supplement_impact"].some((k) => d[k] !== null) || d.featured_business_events?.length !== 0 || d.disclosure_flags?.length !== 0) return false;
      }
      return setSame([...refIds], [...articles.keys()]) && setSame(eligible, g.featured_event_ids)
        && unique(g.daily_selected_event_ids) && g.daily_selected_event_ids.length <= 20
        && subset(g.daily_selected_event_ids, eligible) && same(g.daily_selected_event_ids, p.selected_event_ids)
        && same(g.daily_selected_event_ids, selectForPolicy(g.events, g.selection_policy));
    } catch { return false; }
  }

  function view(event, d) {
    const refs = event.sources.filter((r) => d.support_article_ids.includes(r.id)), primary = d.featured_primary_item;
    const out = { ...event, primary_item: primary, title: primary.title, url: primary.url, primary_url: primary.url,
      source: primary.source || "", source_name: primary.source_name || "", sources: refs, items: refs, all_sources: event.sources,
      source_count: refs.length, corroboration_count: d.qualified_source_count, duplicate_count: Math.max(1, d.qualified_source_count),
      score: d.featured_score, importance: d.featured_score, importance_score: d.featured_score,
      business_events: d.featured_business_events, publisher_qualified: true,
      selection_class: d.selection_class, signal_label: d.selection_class === "core" ? "核心事件" : "產業動態",
      disclosure_flags: d.disclosure_flags, supplement_impact: d.supplement_impact,
      selection_tier: d.selection_tier,
      governance_publisher_key: primary.corroboration_key || `publisher:${primary.publisher.publisher_id}` };
    Object.keys(out).filter((k) => k.startsWith("news_summary")).forEach((k) => delete out[k]);
    const bonus = d.selection_class === "core" ? 3 : 0;
    out.importance_breakdown = {impact:d.supplement_impact.total, core_bonus:bonus,
      freshness:d.supplement_impact.total + bonus ? Math.round(d.featured_score * 103 / (d.supplement_impact.total + bonus) * 10000) / 10000 : 0};
    if (d.featured_news_summary) out.news_summary = d.featured_news_summary;
    return out;
  }

  function metaMatches(meta, g) {
    return meta && ["schema_version", "selection_policy", "default_visible_limit", "policy_id", "registry_revision", "generated_at", "brief_generation_id", "brief_state_revision", "generation_id", "status"].every((k) => meta[k] === g[k]);
  }

  function validDaily(daily, parent) {
    const g = parent.publisher_governance, p = parent.brief_events;
    if (!metaMatches(daily?.publisher_governance_meta, g) || !Array.isArray(daily.items)
      || daily.total_items !== daily.items.length || !same(daily.items.map((e) => e.brief_event_id), g.daily_selected_event_ids)
      || daily.brief_event_meta?.generation_id !== p.generation_id || daily.brief_event_meta?.generated_at !== p.generated_at
      || !same(daily.brief_event_meta?.selected_event_ids, p.selected_event_ids)
      || daily.selection_diagnostics?.selected_count !== daily.items.length
      || daily.selection_diagnostics?.score_gate !== null
      || daily.selection_diagnostics?.selection_policy !== g.selection_policy
      || daily.selection_diagnostics?.default_visible_limit !== 5
      || daily.selection_diagnostics?.core_count !== selectionPool(g.events, MIXED_POLICIES.includes(g.selection_policy)).filter((d) => d.selection_class === "core").length
      || daily.selection_diagnostics?.supplement_candidate_count !== g.events.filter((d) => d.featured_eligible && d.selection_class === "supplement").length) return false;
    const decisions = new Map(g.events.map((d) => [d.brief_event_id, d]));
    const events = new Map(p.events.map((e) => [e.brief_event_id, e]));
    return daily.items.every((item) => {
      const wanted = view(events.get(item.brief_event_id), decisions.get(item.brief_event_id));
      return ["primary_item", "title", "url", "business_events", "score", "corroboration_count", "news_summary", "selection_class", "selection_tier", "signal_label", "disclosure_flags", "supplement_impact"].every((k) => same(item[k], wanted[k]));
    });
  }

  function update(state, now = Date.now()) {
    const parent = state.storiesMerged, incoming = parent?.publisher_governance;
    const signals = [state.latestGovernanceMeta, state.dailyBrief?.publisher_governance_meta, state.llmRadarGovernanceMeta, state.allGovernanceMeta].filter(Boolean);
    const previous = state.publisherGovernanceWatermark;
    const observations = [...signals, ...(incoming ? [incoming] : [])].filter((m) => Number.isFinite(Date.parse(m.generated_at)) && /^[0-9a-f]{64}$/.test(m.registry_revision || ""));
    let watermark = previous;
    for (const m of observations) {
      const time = Date.parse(m.generated_at);
      if (!watermark || time > watermark.time) watermark = { time, revision: m.registry_revision, conflict: false };
      else if (time === watermark.time && m.registry_revision !== watermark.revision) watermark = { ...watermark, conflict: true };
    }
    state.publisherGovernanceWatermark = watermark;
    const candidate = incoming ? parent : state.publisherGovernanceCache?.parent;
    const acceptable = () => {
      const g = candidate.publisher_governance;
      return valid(candidate, now) && (!watermark || (Date.parse(g.generated_at) >= watermark.time && !watermark.conflict && g.registry_revision === watermark.revision))
        && metaMatches(state.latestGovernanceMeta, g) && (!state.generatedAt || state.generatedAt === g.generated_at)
        && (!state.dailyBrief || validDaily(state.dailyBrief, candidate))
        && signals.every((s) => metaMatches(s, g));
    };
    if (!candidate || incoming?.status === "unavailable" || signals.some((s) => s.status !== "ready")
      || watermark?.conflict || (!incoming && parent?.brief_events) || !acceptable()) {
      state.publisherGovernanceCache = null;
    } else if (incoming) {
      const accepted = JSON.parse(JSON.stringify({
        generated_at: parent.generated_at, brief_events: parent.brief_events, publisher_governance: incoming,
      }));
      const decisions = new Map(accepted.publisher_governance.events.map(d => [d.brief_event_id, d]));
      state.publisherGovernanceCache = { parent: accepted, decisions, cached: false };
    } else {
      state.publisherGovernanceCache.cached = true;
    }
  }

  function currentBundle(state, now) {
    const bundle = state.publisherGovernanceCache;
    return bundle && Date.parse(bundle.parent.generated_at) <= now + 300000 ? bundle : null;
  }

  function read(state, now = Date.now()) {
    const bundle = currentBundle(state, now);
    if (!bundle) return { projection: null, governance: null, cached: false };
    const { parent, decisions, cached } = bundle;
    const g = parent.publisher_governance, p = parent.brief_events;
    const active = p.events.filter((e) => decisions.get(e.brief_event_id).featured_eligible
      && Date.parse(e.effective_at) <= now && now < Date.parse(e.expires_at));
    // Decide globally before reader filters. An unavailable incoming bundle
    // may reuse primary news, but must not activate fallback from cache.
    const eligible = active.map(e => decisions.get(e.brief_event_id));
    const mixed = MIXED_POLICIES.includes(g.selection_policy);
    const chosen = new Set(selectForPolicy(eligible, g.selection_policy));
    const pool = selectionPool(eligible, mixed).filter(d => !mixed || d.selection_tier === "primary" || chosen.has(d.brief_event_id));
    const selectedProducts = new Set([V67, CURRENT_POLICY].includes(g.selection_policy)
      ? pool.filter(d => chosen.has(d.brief_event_id)).map(d => productKey(d.featured_primary_item.source_material)).filter(Boolean) : []);
    const ids = new Set(pool.filter(d => (!cached || d.selection_tier === "primary")
      && (chosen.has(d.brief_event_id) || !selectedProducts.has(productKey(d.featured_primary_item.source_material))))
      .map(d => d.brief_event_id));
    const events = active.filter(e => ids.has(e.brief_event_id)).map((e) => view(e, decisions.get(e.brief_event_id)));
    return { projection: { ...p, events }, governance: g, cached };
  }

  function readRadarEvents(events, meta, state, now = Date.now()) {
    const g = currentBundle(state, now)?.parent.publisher_governance;
    if (!g || !metaMatches(meta, g)) return [];
    return (Array.isArray(events) ? events : []).filter((e) => {
      const when = Date.parse(e.effective_at || e.published_at || e.first_seen_at);
      const tracking = e.source_policy?.scope_id === "llm_stats";
      return permitted(e, "radar", g.registry_revision) && Number.isFinite(when) && when <= now && now < when + 86400000
        && (tracking || (e.qualification?.scope === "in_scope" && supported(e).includes("model_release")));
    });
  }

  const officialMaterialUrls = new Map([
    ["aws_license", "https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-ergo-1-0-license.html"],
    ["openai_changelog", "https://developers.openai.com/api/docs/changelog"],
    ["openai_deprecations", "https://developers.openai.com/api/docs/deprecations"],
  ]);

  function readOfficialMaterial(state, now = Date.now()) {
    const matches = new Map();
    const bundle = currentBundle(state, now);
    const report = state.storiesMerged?.official_material;
    if (!bundle || bundle.cached || !report) return matches;
    const { brief_events: projection, publisher_governance: governance } = bundle.parent;
    const checked = Date.parse(report.checked_at);
    if (report.schema_version !== 1 || report.record_type !== "official_material_projection"
      || report.generated_at !== governance.generated_at
      || report.brief_generation_id !== projection.generation_id || report.brief_state_revision !== projection.state_revision
      || report.publisher_generation_id !== governance.generation_id || report.registry_revision !== governance.registry_revision
      || !Number.isFinite(checked) || checked < Date.parse(report.generated_at) || checked > now
      || !Array.isArray(report.items) || report.items.length > 10000) return matches;
    const byId = new Map(projection.events.filter(event => event.eligible).map(event => [event.brief_event_id, event]));
    for (const item of report.items) {
      if (!item || !officialMaterialUrls.has(item.source) || officialMaterialUrls.get(item.source) !== item.url
        || typeof item.label !== "string" || !item.label || item.label.length > 100
        || typeof item.detail !== "string" || !item.detail || item.detail.length > 500
        || !/^[a-f0-9]{64}$/.test(item.sha256 || "") || !/^[a-f0-9]{40}$/.test(item.article_id || "")) continue;
      const event = byId.get(item.event_id);
      const expiry = Date.parse(item.expires_at);
      if (!event || event.active_phase_id !== item.phase_id || event.expires_at !== item.expires_at
        || !event.member_article_ids.includes(item.article_id)
        || !event.sources.some(ref => ref.id === item.article_id && ref.role === "active_phase"
          && ref.phase_id === item.phase_id && ref.source_policy.allow_general)
        || !(Date.parse(event.effective_at) <= checked && checked <= now && now < expiry)) continue;
      const entries = matches.get(item.article_id) || [];
      if (!entries.some(entry => entry.url === item.url)) matches.set(item.article_id, [...entries, item]);
    }
    return matches;
  }
  // Earlier app assets call these combined entry points during rendering.
  function resolve(state, now = Date.now()) {
    update(state, now);
    return read(state, now);
  }

  function radarEvents(events, meta, state, now = Date.now()) {
    update(state, now);
    return readRadarEvents(events, meta, state, now);
  }

  return { valid, update, read, readRadarEvents, readOfficialMaterial, resolve, view, metaMatches, radarEvents, rank, impactScore, purchaseConsideration, selectionTier, selectionPool, selectIds };
});
