(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.AiRadarGovernance = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";
  const POLICY = "publisher-governance-v1";
  const CURRENT_POLICY = "impact-v5.1-product-access";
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
    if (Object.hasOwn(s, "personnel_impact") && (![V4, V5, CURRENT_POLICY].includes(selectionPolicy)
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

  function impactScore(native, basis, personnelImpact, modelRelease = false, current = true, access = true, generalAccess = true) {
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
    const amount = finance ? dollars(text) : 0;
    const savings = /\b(?:annual cost savings|realized savings|saved in operating costs)\b|年度節省成本|已節省成本/i.test(text)
      && /\b(?:deploy\w*|contract|refinery|factory|enterprise rollout)\b|部署|合約|煉油廠/i.test(text) ? dollars(text) : 0;
    const supplyHarm = /supply.chain|發布鏈|供應鏈|official release|官方發布/i.test(text)
      && /(?<![A-Za-z0-9])(?:PyPI|container|registry|published package|malicious version)(?![A-Za-z0-9])|惡意版本|發布渠道/i.test(text)
      && /\b(?:attack|compromis\w*|malicious|stolen|breach|hacked|exfiltrat\w*)\b|入侵|惡意|竊取|外洩/i.test(text);
    const monitoredGap = /\b(?:unmonitored|monitoring gap|unobserved traffic)\b|監控缺口|未受監控/i.test(text)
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
    let i = supplyHarm || amount >= 1e9 ? 40 : amount >= 1e8 || savings >= 1e8 || monitoredGap ? 30
      : deployment || unitCost || (finance && amount > 0) ? 15 : product ? 5 : 0;
    if (/revenue|earnings|operating costs?|market share|營收|营收|營運成本|市佔|市占/i.test(text) && (/\d+(?:\.\d+)?\s*%/.test(text) || dollars(text) > 0)) i = Math.max(30, i);
    if (basis === "supported_core") i = Math.max(15, i);
    let p = basis === "supported_core" || supplyHarm || (finance && amount > 0) || product || deployment ? 20 : unitCost ? 10 : 0;
    const titleWords = new Set((title.toLowerCase().match(/[a-z0-9]+/g) || []));
    const newWords = new Set((summary.toLowerCase().match(/[a-z0-9]+/g) || []).filter((w) => w.length > 3 && !titleWords.has(w)));
    const cjkDetail = /[\u3400-\u9fff]/.test(summary) && Array.from(summary).length >= Array.from(title).length + 20 && !summary.includes(title);
    const detail = /\b(?:because|after|using|uses?|found|affect\w*|caus\w*|result\w*|includ\w*|add\w*|built?|deplo\w*|test\w*|quality|sav\w*|customer\w*|closed|expand\w*|leaked|entered|scor\w*)\b|引入|功能|發現|发现|影響|影响|造成|結果|结果|採用|采用|測試|测试|節省|节省|外洩|外泄|憑證|凭证|渠道/i.test(summary);
    const financing = current && title.match(/\b(?:fundrais\w*|funding round|financing round|stock offering|stock sale)\b|\b(?:announc\w*|clos\w*|secur\w*|rais\w*|receiv\w*|obtain\w*)\b.{0,36}\b(?:funding|financing|bank loans?|credit facilit(?:y|ies))\b|\b(?:raises?|raised|secures?|secured)\s+(?:(?:an?|another|additional|fresh)\s+)*(?:US\s*)?\$\s*\d|融資|融资|募資|募资|募得|股票發行|股票发行|銀行授信|银行授信/i);
    const funding = financing && !/\b(?:IPO|initial public offering)\b|首次公開募股|首次公开募股/i.test(title)
      && !/\b(?:acquires|acquired|merges|merged)\b|(?:正式|已)?(?:收購|收购|併購|并购)/i.test(title.slice(0, financing.index));
    const hedge = /\b(?:plans?|intends?|aims?|hopes?|would|could|might|not|if|expects?|projected|will)\b|計劃|计划|擬|拟|可能|預計|预计|尚未|並未|并未/i;
    const clauses = summary.split(/[。;；\n]|(?<=[a-z])\.\s+/);
    let actualChange = false;
    if (funding) {
      const actor = title.split(/\b(?:has |just )?(?:raises?|raised|secures?|secured|closes?|closed|launches?)\b|(?:完成|獲得|获得|募資|募资|融資|融资)/i, 1)[0].trim().toLowerCase();
      actualChange = clauses.some((clause, index) =>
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
    if (access && !content && !funding && !capital && !/傳聞|據傳|暫不開放|不再支援|否認開放|not yet available|denies launching|預計|將於|即將|計畫|尚未開放|未來.{0,12}(?:開放|預覽)|rumou?r|plans? to|will launch|coming soon|how to|懶人包|總整理|raises? .{0,15}million|募資|融資/i.test(text)) {
      const names = title.match(/[A-Z][A-Za-z]{2,}/g) || [];
      if (generalAccess && c === 20 && names.some(name => summary.includes(name))
        && /開源.{0,40}(?:框架|工具|套件)|開放(?:權重)?模型|開放.{0,16}(?:預覽|測試)|in public preview|open[- ]source (?:AI |agent )?(?:framework|toolkit|library)|open[- ]weight model/i.test(summary) && /推出|發布|釋出|上線|released?|launched?|can now|now available/i.test(summary)
        && /供.{1,35}開發者.{0,40}(?:建置|開發|使用)|新增.{1,16}工具呼叫|讓.{0,15}開發人員可|developers can (?:build|run|deploy|install)|can now (?:flag|scan|install|run|deploy)/i.test(summary.split(title).join(""))) {
        i = Math.max(i, 5);
        p = 20;
        e = 20;
      }
      const product = /Gemini(?: Notebook| Tasks)?|ChatGPT(?: Dots)?|Claude(?: Artifacts)?|AWS Marketplace|AWS(?=.{0,12}開放)|AI Factories|Amazon Bedrock|OpenAI|Anthropic|Copilot|SageMaker|Perplexity/i, action = /開放|开放|上線|上线|首度支援|開始支援|免費提供|免费提供|現在都能|推出.{0,35}預覽版|now available|generally available|rolls? out/i, scope = /歐洲經濟區|歐盟|英國|瑞士|[0-9]+\s*個國家|全球.{0,8}(?:網站|用戶|使用者)|免費用戶|付費用戶|\bPlus\b|\bEnterprise\b|自有資料中心|地端部署|本地部署|API|MCP|桌面 App|AWS Marketplace/i;
      if (modelRelease && /has released|已發布|已釋出/i.test(summary) && /(?:index|benchmark|評測).{0,90}(?:ties with|ranks|排名|並列)/i.test(summary)) e = 20;
      if (product.test(title) && [title, ...summary.split(/[。！？\n]|(?<=\.)\s+/)].some(v => product.test(v) && action.test(v) && scope.test(v))) {
        const extra = summary.split(title).join("");
        if (/透過.{1,36}(?:執行|使用|存取)|可處理.{2,25}|公開預覽期間免費|帳號尚未支援|從分享選單|Install as app|AI 代理.{0,35}購買|通過.{1,30}部署/i.test(extra) || [...extra.matchAll(/歐洲經濟區|歐盟|英國|瑞士|[0-9]+\s*個國家|全球.{0,8}(?:網站|用戶|使用者)|免費用戶|付費用戶|\bPlus\b|\bEnterprise\b|自有資料中心|地端部署|本地部署|API|MCP|桌面 App|AWS Marketplace/gi)].some(m => !title.toLowerCase().includes(m[0].toLowerCase()))) e = 20;
        i = Math.max(i, /自有資料中心|地端部署|本地部署|on.premises/i.test(text) ? 15 : 5);
        p = 20;
        c = 20;
      }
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

  function selectIds(decisions, limit = 20, target = 5, mixed = true) {
    const selected = [], counts = new Map();
    const rest = selectionPool(decisions, mixed);
    const primaries = rest.filter(d => d.supplement_impact.passes).length;
    if (mixed) target = Math.min(target, Math.max(primaries, Math.min(3, primaries + 2)));
    const newlyAdmitted = d => {
      if (!mixed || d.supplement_impact.passes || !d.featured_primary_item.source_material || !d.eligibility_basis) return false;
      const previous = impactScore(d.featured_primary_item.source_material, d.eligibility_basis, null,
        d.featured_business_events?.includes("model_release"), true, false);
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
      if (mixed && product && /歐洲經濟區|歐盟|英國|瑞士/.test(title) && /開放|上線|擴大/.test(title)) {
        if (seenRollouts.has(product)) continue;
        seenRollouts.add(product);
      }
      selected.push(d.brief_event_id); counts.set(key(d),(counts.get(key(d)) || 0)+1);
    }
    return selected;
  }

  function valid(parent, now = Date.now()) {
    try {
      const g = parent?.publisher_governance, p = parent?.brief_events;
      if (!g || !p || g.record_type !== "publisher_governance_projection" || g.schema_version !== 2
        || !["impact-v3-empty-fallback", V4, V5, CURRENT_POLICY].includes(g.selection_policy) || g.default_visible_limit !== 5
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
          const access = [V5, CURRENT_POLICY].includes(g.selection_policy);
          const current = access || g.selection_policy === V4;
          if (!same(impact, impactScore(primary.source_material, d.eligibility_basis, s.personnel_impact,
            core.length > 0 && allowedKinds(event, articles.get(rid)).includes("model_release"), current, access, g.selection_policy === CURRENT_POLICY))
            || d.selection_tier !== selectionTier(impact)) return false;
          for (const id of expectedSupport) {
            const evidence = articles.get(id).supplement_evidence;
            const basis = core.length ? "supported_core" : evidence.kind;
            const modelRelease = core.length > 0 && allowedKinds(event, articles.get(id)).includes("model_release");
            const expectedScore = rank(impactScore(refs.get(id).source_material, basis, evidence.personnel_impact, modelRelease, current, access, g.selection_policy === CURRENT_POLICY), d.selection_class, event.effective_at, Date.parse(g.generated_at));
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
        && same(g.daily_selected_event_ids, selectIds(g.events, 20, 5, [V5, CURRENT_POLICY].includes(g.selection_policy)));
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
      || daily.selection_diagnostics?.core_count !== selectionPool(g.events, [V5, CURRENT_POLICY].includes(g.selection_policy)).filter((d) => d.selection_class === "core").length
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
    const mixed = [V5, CURRENT_POLICY].includes(g.selection_policy);
    const chosen = new Set(selectIds(eligible, 20, 5, mixed));
    const pool = selectionPool(eligible, mixed).filter(d => !mixed || d.selection_tier === "primary" || chosen.has(d.brief_event_id));
    const ids = new Set(pool.filter(d => !cached || d.selection_tier === "primary").map(d => d.brief_event_id));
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

  return { valid, update, read, readRadarEvents, readOfficialMaterial, resolve, view, metaMatches, radarEvents, rank, impactScore, selectionTier, selectionPool, selectIds };
});
