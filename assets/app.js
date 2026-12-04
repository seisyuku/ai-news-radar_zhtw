// Captured synchronously at parse time (works for defer'd scripts too, as
// long as it happens before any await yields control) - this is the single
// source of truth for the footer version tag. Deliberately not a second
// hardcoded string: if a visitor's browser has an old app.js cached, this
// reads that old script tag's own ?v=, so the footer honestly shows the
// stale version instead of quietly claiming to be current.
const APP_SCRIPT_EL = document.currentScript;

const state = {
  itemsAi: [],
  modelReleases24h: [],
  itemsAll: [],
  itemsAllRaw: [],
  statsAi: [],
  totalAi: 0,
  totalRaw: 0,
  totalAllMode: 0,
  allDedup: true,
  allDataLoaded: false,
  allDataUrl: "data/latest-24h-all.json",
  allDataPromise: null,
  allModeRequestId: 0,
  allModeError: null,
  siteFilter: "",
  query: "",
  mode: "selected",
  sourceStatus: null,
  sourceStatusError: null,
  generatedAt: null,
  dailyBrief: null,
  storiesMerged: null,
  officialMaterial: new Map(),
  storiesDataUrl: "data/stories-merged.json",
  activeSection: "hot",
  briefView: "hot",
  briefExpanded: false,
  sourceTypeFilter: "",
  signalLevelFilter: "",
  businessEventFilter: "",
  marketSignals: [],
  openRouterSignals: [],
  marketSignalsGeneratedAt: null,
  llmRadar: [],
  llmRadarGeneratedAt: null,
  siteGroupsExpanded: false,
};

const statsEl = document.getElementById("stats");
const siteSelectEl = document.getElementById("siteSelect");
const sitePillsEl = document.getElementById("sitePills");
const newsListEl = document.getElementById("newsList");
const updatedAtEl = document.getElementById("updatedAt");
const staleBannerEl = document.getElementById("staleBanner");
const searchInputEl = document.getElementById("searchInput");
const resultCountEl = document.getElementById("resultCount");
const listTitleEl = document.getElementById("listTitle");
const itemTpl = document.getElementById("itemTpl");
const modeSelectedBtnEl = document.getElementById("modeSelectedBtn");
const modeAiBtnEl = document.getElementById("modeAiBtn");
const modeAllBtnEl = document.getElementById("modeAllBtn");
const allDedupeWrapEl = document.getElementById("allDedupeWrap");
const allDedupeToggleEl = document.getElementById("allDedupeToggle");
const allDedupeLabelEl = document.getElementById("allDedupeLabel");
const sourceHealthEl = document.getElementById("sourceHealth");
const sourceHealthDetailsEl = document.getElementById("sourceHealthDetails");
const sourceStatusTableEl = document.getElementById("sourceStatusTable");
const sectionSelectEl = document.getElementById("sectionSelect");
const sourceTypeSelectEl = document.getElementById("sourceTypeSelect");
const signalLevelSelectEl = document.getElementById("signalLevelSelect");
const businessEventSelectEl = document.getElementById("businessEventSelect");
const clearFiltersBtnEl = document.getElementById("clearFiltersBtn");

const coverageStripEl = document.getElementById("coverageStrip");
const briefPicksListEl = document.getElementById("briefPicksList");
const briefPicksMetaEl = document.getElementById("briefPicksMeta");
const briefPicksWrapEl = document.getElementById("briefPicksWrap");
const briefViewToggleEl = document.getElementById("briefViewToggle");
const briefHotBtnEl = document.getElementById("briefHotBtn");
const briefTimelineBtnEl = document.getElementById("briefTimelineBtn");
const sectionTabsEl = document.getElementById("sectionTabs");
const sectionSummaryEl = document.getElementById("sectionSummary");
const topStoriesTitleEl = document.getElementById("topStoriesTitle");
const viewAllAiBtnEl = document.getElementById("viewAllAiBtn");
const marketSignalsWrapEl = document.getElementById("marketSignalsWrap");
const marketSignalsListEl = document.getElementById("marketSignalsList");
const marketSignalsMetaEl = document.getElementById("marketSignalsMeta");
const marketPriceGroupEl = document.getElementById("marketPriceGroup");
const openRouterMarketGroupEl = document.getElementById("openRouterMarketGroup");
const openRouterMarketListEl = document.getElementById("openRouterMarketList");
const openRouterMarketMetaEl = document.getElementById("openRouterMarketMeta");
const llmRadarWrapEl = document.getElementById("llmRadarWrap");
const llmRadarListEl = document.getElementById("llmRadarList");
const llmRadarMetaEl = document.getElementById("llmRadarMeta");
const officialMaterialDialog = document.getElementById("officialMaterialDialog");

const SOURCE_KINDS = {
  official_ai: { label: "官方", tone: "official" },
  arc_prize: { label: "評測第三方", tone: "research" },
  curated_media: { label: "指定來源", tone: "aihub" },
  opmlrss: { label: "OPML", tone: "newsletter" },
  // feature/source-kinds-gap-fix-0721: these three are active in
  // scripts/update_news.py's collect_all() task list but were never added
  // here, so sourceKind() fell through to its "來源"/"default" placeholder
  // for every card from them. tone values are new, unused strings (no
  // matching .category.kind-*/.source-chip.kind-* CSS rule exists for
  // them) - they render with the plain default badge look rather than a
  // color that's already claimed by another source type.
  tw_media: { label: "台灣媒體", tone: "regional" },
  kr36_ai: { label: "36Kr", tone: "watchlist" },
  juya_daily: { label: "橘鴉日報", tone: "watchlist" },
  llm_stats_models: { label: "模型查漏", tone: "watchlist" },
  llm_rumors: { label: "模型分析", tone: "watchlist" },
  runtimewire: { label: "次級AI媒體", tone: "aihub" },
};

const SECTION_DEFS = [
  { id: "hot", label: "總覽", short: "總覽", description: "過去 24 小時收錄的新聞總覽" },
  { id: "models", label: "模型", short: "模型", description: "模型發布、能力升級、評測與開源權重" },
  { id: "products", label: "產品", short: "產品", description: "AI 應用、Agent、生成工具和使用者產品更新" },
  { id: "devtools", label: "開發者", short: "開發者", description: "程式設計工具、API、開源專案、推理與工程實踐" },
  { id: "industry", label: "產業", short: "產業", description: "公司戰略、融資收購、監管、晶片與產業變化" },
  { id: "research", label: "研究", short: "研究", description: "論文、基準、方法、資料集與研究團隊動態" },
  { id: "security", label: "資安", short: "資安", description: "AI 漏洞、攻擊與外洩、防禦產品及安全研究" },
];

const SECTION_BY_ID = Object.fromEntries(SECTION_DEFS.map((section) => [section.id, section]));

// feature/business-signal: category codes match scripts/update_news.py's
// BUSINESS_EVENT_KEYWORDS keys exactly. Tones reuse existing tone-* CSS
// classes (see itemTagTone/story-importance) instead of introducing new ones.
const BUSINESS_EVENT_LABELS = {
  earnings: { label: "財報", tone: "industry" },
  market: { label: "市佔", tone: "industry" },
  security: { label: "資安", tone: "strong" },
  pricing: { label: "價格", tone: "products" },
  benchmark: { label: "評測", tone: "research" },
  model_release: { label: "模型發布", tone: "models" },
};

// feature/model-release-badge: a business-event badge is a verified,
// higher-precision signal than the plainer content-classification tags from
// itemTagLabels() (section membership only). When both would appear in the
// same card's tag row and say near enough the same thing, the event badge
// wins and the content tag is dropped instead of showing both ("模型發布"
// event badge vs. "模型發布" content tag for the same models-section item).
// "模型" is itemTagLabels()'s echo of the currently active section tab
// (sectionBadgeLabel) - it shows up here too whenever someone is browsing
// the 模型 tab, which reads as the same word repeated next to "模型發布".
const TAG_SYNONYM_SUPPRESS = {
  model_release: ["模型發布", "模型"],
  security: ["資安"],
};

function businessEventBadges(events) {
  return (Array.isArray(events) ? events : [])
    .map((code) => BUSINESS_EVENT_LABELS[code])
    .filter(Boolean);
}

// Shared tag row for cards that show both business-event badges and
// content-classification tags. Exact-text duplicates and defined near-synonyms
// (TAG_SYNONYM_SUPPRESS) are deduped so the row never repeats the same idea
// twice.
function buildIntelTagRow(item, row) {
  const events = rowBusinessEvents(row);
  const shownLabels = new Set(events.map((badge) => badge.label));
  const suppressed = new Set();
  Object.entries(BUSINESS_EVENT_LABELS).forEach(([code, badge]) => {
    if (shownLabels.has(badge.label)) {
      (TAG_SYNONYM_SUPPRESS[code] || []).forEach((syn) => suppressed.add(syn));
    }
  });

  const tags = document.createElement("div");
  tags.className = "intel-tags";
  events.forEach((badge) => tags.appendChild(businessEventChip(badge)));
  itemTagLabels(item, row)
    .filter((label) => !shownLabels.has(label) && !suppressed.has(label))
    .forEach((label) => tags.appendChild(itemTagChip(label)));
  return tags;
}

// Union of the story-level business_events (all merged sources) and the
// primary item's own business_events (covers fallback rows built directly
// from raw items rather than merged story objects).
function storyBusinessEvents(story) {
  const storyEvents = Array.isArray(story?.business_events) ? story.business_events : [];
  const itemEvents = Array.isArray(story?.primary_item?.business_events) ? story.primary_item.business_events : [];
  return businessEventBadges(Array.from(new Set([...storyEvents, ...itemEvents])));
}

function businessEventChip(badge) {
  const chip = document.createElement("span");
  chip.className = `signal-tag tone-${badge.tone}`;
  chip.textContent = badge.label;
  return chip;
}

// Works for both story-backed rows (row.story set by storyToBriefRow) and the
// no-story fallback rows built straight from raw items (rankedFallbackRows).
function rowBusinessEvents(row) {
  if (row?.story) return storyBusinessEvents(row.story);
  return businessEventBadges(row?.item?.business_events);
}

function fmtNumber(n) {
  return new Intl.NumberFormat("zh-TW").format(n || 0);
}

const UNSAFE_HARD_PATTERNS = [
  /\bcreampie\b/i,
  /\bblowjob\b/i,
  /\bsuck (?:your|my) (?:dick|cock)\b/i,
  /中出|婊子|吸你的鸡鸡|吸你的雞雞|操虚拟女友|操虛擬女友/i,
];

const UNSAFE_PROMO_PATTERNS = [
  /\b(?:nsfw|nudes?|porn(?:ography)?)\b/i,
  /\buncensored pictures?\b/i,
  /\bvirtual girlfriends?\b/i,
  /\bknock her up\b/i,
  /未经审查的图片|未經審查的圖片|虚拟女友|虛擬女友|色情内容|色情內容|成人内容|成人內容/i,
];

function contentSafetyText(record) {
  return [
    record?.title,
    record?.title_zh,
    record?.title_en,
    record?.title_original,
    record?.source,
    record?.source_name,
  ].filter(Boolean).join(" ");
}

function isUnsafeContent(record) {
  const text = contentSafetyText(record);
  if (!text) return false;
  if (UNSAFE_HARD_PATTERNS.some((pattern) => pattern.test(text))) return true;
  return UNSAFE_PROMO_PATTERNS.filter((pattern) => pattern.test(text)).length >= 2;
}

function safeItems(items) {
  return (Array.isArray(items) ? items : []).filter((item) => !isUnsafeContent(item));
}

function isUnsafeStory(story) {
  const refs = [
    story,
    story?.primary_item,
    ...(Array.isArray(story?.sources) ? story.sources : []),
    ...(Array.isArray(story?.items) ? story.items : []),
  ].filter(Boolean);
  return refs.some((ref) => isUnsafeContent(ref));
}

function fmtTime(iso) {
  if (!iso) return "時間未知";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "時間未知";
  return new Intl.DateTimeFormat("zh-TW", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(d);
}

function fmtArticleTime(item, iso = item.published_at || item.first_seen_at) {
  const label = item.published_at && iso === item.published_at ? "發布於" : "首次收錄";
  return `${label} ${fmtTime(iso)}`;
}

function fmtDate(iso) {
  if (!iso) return "未知日期";
  const d = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("zh-TW", {
    month: "2-digit",
    day: "2-digit",
  }).format(d);
}

// feature/stale-banner: thresholds in hours. Kept as named constants (not
// inlined) so a future retune only touches this one spot.
const STALE_DATA_WARN_HOURS = 2;
const STALE_DATA_BAD_HOURS = 6;
const MARKET_SIGNAL_WINDOW_MS = 24 * 60 * 60 * 1000;

// generated_at is an ISO 8601 string with an explicit UTC "Z" suffix (see
// scripts/update_news.py's payload assembly), and Date.now() is UTC epoch ms
// by definition - subtracting the two is timezone-safe regardless of the
// viewer's local clock, no manual offset math needed.
function renderStaleBanner() {
  if (!staleBannerEl) return;
  const generatedAt = state.generatedAt;
  const generatedMs = generatedAt ? new Date(generatedAt).getTime() : NaN;
  if (!generatedAt || Number.isNaN(generatedMs)) {
    staleBannerEl.hidden = true;
    return;
  }
  const ageHours = (Date.now() - generatedMs) / 3600000;
  if (ageHours < STALE_DATA_WARN_HOURS) {
    staleBannerEl.hidden = true;
    staleBannerEl.textContent = "";
    staleBannerEl.className = "stale-banner";
    return;
  }
  const tier = ageHours >= STALE_DATA_BAD_HOURS ? "bad" : "warn";
  const roundedHours = Math.floor(ageHours);
  staleBannerEl.hidden = false;
  staleBannerEl.className = `stale-banner ${tier}`;
  staleBannerEl.textContent = `資料已 ${roundedHours} 小時未更新，可能為排程異常`;
}

function setStats() {
  statsEl.innerHTML = "";
  const items = safeItems(state.itemsAi);
  const aiCount = displayItemCount(items);
  const selectedCount = displayItemCount(items.filter(isHighPriorityItem));
  const featuredCount = briefStories().length;
  const status = state.sourceStatus;
  const totalSites = Array.isArray(status?.sites) ? status.sites.length : 0;
  const okSites = Number(status?.successful_sites || 0);
  const health = status ? `${fmtNumber(okSites)}/${fmtNumber(totalSites)} 正常` : (state.sourceStatusError ? "異常" : "載入中");
  const cards = [
    ["AI 新聞", `${fmtNumber(aiCount)} 篇`],
    ["精選新聞", `${fmtNumber(selectedCount)} 篇`],
    ["重點新聞", `${fmtNumber(featuredCount)} 則`],
    ["抓取來源", health],
  ];
  statsEl.setAttribute("aria-label",
    `全站過去 24 小時：AI 新聞 ${fmtNumber(aiCount)} 篇，精選新聞 ${fmtNumber(selectedCount)} 篇，重點新聞 ${fmtNumber(featuredCount)} 則，抓取來源 ${health}。全站數量不受下方篩選影響。`);
  statsEl.title = "全站數量不受下方篩選影響；精選新聞與重點新聞採不同入選條件。";
  const prefix = document.createElement("div");
  prefix.className = "stat-prefix";
  prefix.textContent = "過去 24 小時（全站）：";
  statsEl.appendChild(prefix);
  cards.forEach(([label, value]) => {
    const node = document.createElement("div");
    node.className = "stat";
    node.innerHTML = `<div class="k">${label}</div><div class="v">${value}</div>`;
    statsEl.appendChild(node);
  });
}

function failedSourceCount(status = state.sourceStatus) {
  const failedSites = Array.isArray(status?.failed_sites) ? status.failed_sites.length : 0;
  const rss = status?.rss_opml || {};
  const failedFeeds = Array.isArray(rss.failed_feeds) ? rss.failed_feeds.length : 0;
  return failedSites + failedFeeds;
}

function readerSiteId(itemOrSiteId) {
  const siteId = typeof itemOrSiteId === "string"
    ? itemOrSiteId
    : (itemOrSiteId?.site_id || "");
  return siteId === "aibase" ? "curated_media" : siteId;
}

function readerSiteName(item) {
  return readerSiteId(item) === "curated_media" && item?.site_id === "aibase"
    ? "指定來源"
    : (item?.site_name || readerSiteId(item));
}

function sourceDisplayName(item) {
  const publisher = item?.publisher;
  if (publisher?.schema_version === 1) {
    if (["identified", "reported"].includes(publisher.status) && typeof publisher.name === "string" && publisher.name.trim()) return publisher.name.trim();
    if (publisher.status === "conflict") return "來源資訊衝突";
    if (publisher.status === "unknown") {
      try {
        const article = new URL(item?.url || "");
        const host = article.hostname.toLowerCase();
        if (host === "github.com") return "發布者待辨識";
        if (["http:", "https:"].includes(article.protocol) && !article.username && !article.password
          && host && host !== "news.google.com" && host === publisher.domain?.toLowerCase()) {
          const ingress = item?.ingress;
          const policy = item?.source_policy;
          if (ingress?.kind === "public_feed" && ingress.site_id === item?.site_id
            && typeof ingress.source_id === "string" && ingress.source_id
            && ingress.source_id === policy?.scope_id && policy?.policy_id === "publisher-governance-v1"
            && policy.admission_status === "unreviewed" && typeof ingress.name === "string"
            && ingress.name.trim() && ingress.name === item?.source) {
            try {
              const feed = new URL(ingress.feed_url || "");
              if (["http:", "https:"].includes(feed.protocol) && !feed.username && !feed.password
                && feed.hostname.toLowerCase() === host) return ingress.name.trim();
            } catch { /* keep the verified article host below */ }
          }
          return host;
        }
      } catch { /* malformed URL: keep the unknown label */ }
      return "發布者待辨識";
    }
  }
  const source = String(item?.source || item?.source_name || "").trim();
  return source.toLowerCase() === "aibase" ? "AIBASE" : (source || readerSiteName(item));
}


// Presentation-only levels for the general list. Never use these for scoring
// or featured-event selection; feed transports are not publisher identities.
const READER_SOURCE_LEVELS = {
  original: { label: "一手來源", rank: 1, tone: "official" },
  media: { label: "專業媒體", rank: 2, tone: "aihub" },
  aggregate: { label: "聚合／二次整理", rank: 3, tone: "aggregate" },
  other: { label: "其他與觀察來源", rank: 4, tone: "watchlist" },
};

const READER_PUBLISHERS = [
  ["OpenAI", "original", ["openai.com"], ["OpenAI News", "OpenAI Skills"]],
  ["Anthropic", "original", ["anthropic.com"], ["Anthropic News"]],
  ["Google", "original", ["blog.google", "deepmind.google", "cloud.google.com"], ["Google DeepMind", "Google AI Blog", "Google Gemini Blog", "Google Cloud Blog"]],
  ["Microsoft", "original", ["microsoft.com"], ["Microsoft Blog"]],
  ["NVIDIA", "original", ["nvidia.com"], ["NVIDIA Blog"]],
  ["AWS", "original", ["aws.amazon.com"], ["AWS News"]],
  ["Hugging Face", "original", ["huggingface.co"], ["Hugging Face Blog"]],
  ["GitHub", "original", ["github.blog", "blog.github.com"], ["GitHub AI & ML", "GitHub Changelog"]],
  ["Thinking Machines Lab", "original", ["thinkingmachines.ai"], []],
  ["ARC Prize", "original", ["arcprize.org"], []],
  ["Tencent", "original", ["tencent.com"], ["Tencent Newsroom"]],
  ["Meta", "original", ["ai.meta.com", "about.fb.com"], []],
  ["DeepSeek", "original", ["deepseek.com"], []],
  ["xAI", "original", ["x.ai"], []],
  ["LMArena", "original", ["lmarena.ai", "arena.ai"], ["LMArena Blog"]],
  ["Epoch AI", "original", ["epoch.ai"], []],
  ["Reuters", "media", ["reuters.com"], ["Reuters AI"]],
  ["Bloomberg", "media", ["bloomberg.com"], []],
  ["The Verge", "media", ["theverge.com"], []],
  ["TechCrunch", "media", ["techcrunch.com"], ["TechCrunch AI"]],
  ["The Decoder", "media", ["the-decoder.com"], ["The Decoder AI News"]],
  ["MarkTechPost", "media", ["marktechpost.com"], ["MarkTechPost Research"]],
  ["VentureBeat", "media", ["venturebeat.com"], ["VentureBeat AI"]],
  ["Artificial Intelligence News", "media", ["artificialintelligence-news.com"], []],
  ["CNBC", "media", ["cnbc.com"], ["CNBC Technology"]],
  ["The Information", "media", ["theinformation.com"], []],
  ["iThome", "media", ["ithome.com.tw"], ["iThome AI"]],
  ["TechNews 科技新報", "media", ["technews.tw"], ["TechNews", "科技新報"]],
  ["數位時代", "media", ["bnext.com.tw"], ["Business Next"]],
  ["AIBASE", "aggregate", ["aibase.com"], ["AIbase基地"]],
  ["站長之家", "aggregate", ["chinaz.com"], ["Chinaz"]],
];

function generalReaderSource(item) {
  const policy = item.source_policy;
  if (policy?.schema_version === 1 && policy.policy_id === "publisher-governance-v1"
    && /^[0-9a-f]{64}$/.test(policy.registry_revision || "")) {
    const admitted = ["approved", "limited"].includes(policy.admission_status);
    const level = !admitted ? "other"
      : ["official", "benchmark"].includes(policy.publisher_kind) ? "original"
      : policy.publisher_kind === "media" ? "media"
      : policy.publisher_kind === "aggregator" ? "aggregate" : "other";
    return { level, publisher: sourceDisplayName(item) };
  }
  let host = "";
  try { host = new URL(item.url || "").hostname.toLowerCase(); } catch { /* no URL */ }
  const source = String(item.source || "").trim();
  const identity = item.publisher;
  if (host === "github.com") return { level: "other", publisher: "發布者待辨識" };
  if (identity?.schema_version === 1 && ["reported", "unknown", "conflict"].includes(identity.status)) {
    return { level: "other", publisher: sourceDisplayName(item) };
  }
  const identified = identity?.schema_version === 1 && identity.status === "identified";
  const googleNews = host === "news.google.com";
  // Google News query names may name the subject (Meta, DeepSeek, xAI).
  // Its title suffix names the actual publisher; never trust feed_home here.
  const publisher = googleNews
    ? (identified ? sourceDisplayName(item) : String(item.title || "").split(" - ").slice(1).pop()?.trim() || "")
    : source;
  const displayHost = identified ? String(identity.domain || host).toLowerCase() : host;
  const hostMatch = (!googleNews || identified) && READER_PUBLISHERS.find(([, , domains]) =>
    domains.some((domain) => displayHost === domain || displayHost.endsWith(`.${domain}`)));
  const match = hostMatch || READER_PUBLISHERS.find(([name, , , aliases]) =>
    (!host || googleNews || item.site_id === "official_ai")
      && [name, ...aliases].some((alias) => alias.toLowerCase() === publisher.toLowerCase()));
  const legacyAibase = item.site_id === "aibase" || source.toLowerCase() === "aibase";
  const watchlist = item.source_tier === "watchlist"
    || ["kr36_ai", "juya_daily", "llm_stats_models", "llm_rumors"].includes(item.site_id);
  if (legacyAibase) return { level: "aggregate", publisher: "AIBASE" };
  if (watchlist) return { level: "other", publisher: identified ? sourceDisplayName(item) : match?.[0] || publisher || sourceDisplayName(item) };
  if (match) return { level: match[1], publisher: identified ? sourceDisplayName(item) : match[0] };
  // Built-in official feeds are curated independently. Subject-query feeds
  // belong to curated_media and do not reach this fallback.
  if (item.site_id === "official_ai" && !googleNews) return { level: "original", publisher: sourceDisplayName(item) };
  if (item.site_id === "tw_media" && !googleNews) return { level: "media", publisher: sourceDisplayName(item) };
  return { level: "other", publisher: publisher || sourceDisplayName(item) };
}

function sourceKind(siteId) {
  return SOURCE_KINDS[readerSiteId(siteId)] || { label: "來源", tone: "default" };
}

function sourceSignalTone(signal) {
  const text = String(signal || "").toLowerCase();
  if (text.includes("官方") || text.includes("official")) return "official";
  if (text.includes("ai hot") || text.includes("精選")) return "hot";
  if (text.includes("aihub") || text.includes("aibase") || text.includes("媒體")) return "aihub";
  if (text.includes("hn") || text.includes("hacker") || text.includes("聚合")) return "aggregate";
  if (text.includes("opml") || text.includes("日報")) return "newsletter";
  return "default";
}

function sourceChip(label, tone = "default", className = "source-chip", title = "") {
  const chip = document.createElement("span");
  chip.className = `${className} kind-${tone}`.trim();
  if (title) chip.title = title;
  const dot = document.createElement("span");
  dot.className = "source-dot";
  dot.setAttribute("aria-hidden", "true");
  const text = document.createElement("span");
  text.className = "source-chip-label";
  text.textContent = label || "來源";
  chip.append(dot, text);
  return chip;
}

function appendSourceChip(parent, label, tone = "default", className = "source-chip") {
  parent.appendChild(sourceChip(label, tone, className));
}

function siteRows() {
  return Array.isArray(state.sourceStatus?.sites) ? state.sourceStatus.sites : [];
}

function siteRow(siteId) {
  return siteRows().find((site) => site.site_id === siteId) || null;
}

function aiSiteStat(siteId) {
  const stats = safeAiSiteStats();
  return stats.find((site) => site.site_id === siteId) || null;
}

function safeAiSiteStats() {
  const visibleStats = computeSiteStats(safeItems(state.itemsAi));
  const visibleById = new Map(visibleStats.map((site) => [site.site_id, site]));
  const baseStats = Array.isArray(state.statsAi) && state.statsAi.length ? state.statsAi : visibleStats;
  const normalized = new Map();
  baseStats.forEach((site) => {
    const siteId = readerSiteId(site);
    const existing = normalized.get(siteId);
    normalized.set(siteId, {
      ...site,
      site_id: siteId,
      site_name: readerSiteName(site),
      raw_count: Number(existing?.raw_count || 0) + Number(site.raw_count || site.count || 0),
    });
  });
  return Array.from(normalized.values()).map((site) => ({
    ...site,
    count: Number(visibleById.get(site.site_id)?.count || 0),
  }));
}


function renderCoverageCard(label, value, meta, tone = "") {
  const node = document.createElement("div");
  node.className = `coverage-card ${tone}`.trim();
  const labelEl = document.createElement("span");
  labelEl.className = "coverage-label";
  labelEl.textContent = label;
  const valueEl = document.createElement("strong");
  valueEl.textContent = value;
  const metaEl = document.createElement("span");
  metaEl.className = "coverage-meta";
  metaEl.textContent = meta;
  node.append(labelEl, valueEl, metaEl);
  return node;
}

function renderCoverageStrip(errorMessage = "") {
  if (!coverageStripEl) return;
  coverageStripEl.innerHTML = "";

  const rows = siteRows();
  const failedSites = Array.isArray(state.sourceStatus?.failed_sites) ? state.sourceStatus.failed_sites : [];
  const rss = state.sourceStatus?.rss_opml || {};
  const allCount = Number(state.sourceStatus?.items_before_topic_filter || state.totalAllMode || state.itemsAll.length || 0);
  const coverageCount = Number(state.sourceStatus?.fetched_raw_items || state.totalRaw || allCount || 0);
  const officialCount = Number(siteRow("official_ai")?.item_count || 0);
  const curatedMediaCount = Number(siteRow("curated_media")?.item_count || 0);
  const totalSites = rows.length;
  const okSites = Number(state.sourceStatus?.successful_sites || 0);
  const opmlValue = rss.enabled ? `${fmtNumber(rss.ok_feeds || 0)}/${fmtNumber(rss.effective_feed_total || 0)}` : "OPML";
  const opmlMeta = rss.enabled ? "已接入 RSS 訂閱來源" : "可匯入 RSS 訂閱清單";
  const cards = [
    ["來源健康", totalSites ? `${fmtNumber(okSites)}/${fmtNumber(totalSites)}` : "載入中", failedSites.length ? `${fmtNumber(failedSites.length)} 個失敗來源` : (errorMessage || "抓取來源正常"), failedSites.length ? "warn" : "ok"],
    ["24 小時收錄內容", `${fmtNumber(coverageCount)} 篇`, allCount ? `已設定來源 · 收錄 ${fmtNumber(allCount)} 篇` : "已設定來源收錄內容", "signal"],
    ["AI 新聞", `${fmtNumber(safeItems(state.itemsAi).length)} 篇`, "過去 24 小時的 AI 新聞", "signal"],
    ["官方來源內容", `${fmtNumber(officialCount)} 篇`, "官方來源群組", "official"],
    ["指定來源內容", `${fmtNumber(curatedMediaCount)} 篇`, "指定來源群組，含媒體與聚合來源", "signal"],
    ["RSS 訂閱來源", opmlValue, opmlMeta, "private"],
  ];

  cards.forEach(([label, value, meta, tone]) => {
    coverageStripEl.appendChild(renderCoverageCard(label, value, meta, tone));
  });
}

function activeAdjustmentCount() {
  return [
    Boolean(state.query.trim()),
    state.activeSection !== "hot",
    Boolean(state.siteFilter),
    Boolean(state.sourceTypeFilter),
    Boolean(state.signalLevelFilter),
    Boolean(state.businessEventFilter),
  ].filter(Boolean).length;
}

function renderClearFiltersButton() {
  if (!clearFiltersBtnEl) return;
  const count = activeAdjustmentCount();
  clearFiltersBtnEl.hidden = count === 0;
  clearFiltersBtnEl.textContent = count ? `清除 ${fmtNumber(count)} 項篩選` : "清除篩選";
}

function clearAllFilters() {
  state.query = "";
  state.activeSection = "hot";
  state.siteFilter = "";
  state.sourceTypeFilter = "";
  state.signalLevelFilter = "";
  state.businessEventFilter = "";
  state.briefView = "hot";
  state.briefExpanded = false;
  state.siteGroupsExpanded = false;
  if (searchInputEl) searchInputEl.value = "";
  if (siteSelectEl) siteSelectEl.value = "";
  if (sourceTypeSelectEl) sourceTypeSelectEl.value = "";
  if (signalLevelSelectEl) signalLevelSelectEl.value = "";
  if (businessEventSelectEl) businessEventSelectEl.value = "";
  rerenderCurrentView();
}

function computeSiteStats(items) {
  const m = new Map();
  items.forEach((item) => {
    const siteId = generalReaderSource(item).level;
    if (!m.has(siteId)) {
      m.set(siteId, { site_id: siteId, site_name: READER_SOURCE_LEVELS[siteId].label, count: 0, raw_count: 0 });
    }
    const row = m.get(siteId);
    row.count += 1;
    row.raw_count += 1;
  });
  return Array.from(m.values()).sort((a, b) => READER_SOURCE_LEVELS[a.site_id].rank - READER_SOURCE_LEVELS[b.site_id].rank);
}

function currentSiteStats() {
  return computeSiteStats(modeItems());
}

function highPriorityScore(item) {
  return scorePercent(item);
}

function isHighPriorityItem(item) {
  if (item.ingress?.site_id === "official_ai" && item.ingress?.source_id === "aws_news_en") return false;
  return highPriorityScore(item) >= 75 || itemPriorityScore(item) >= 82 || sourceTierPercent(item) === 100;
}

function isCuratedItem(item) {
  if (item.source_policy) {
    return ["official", "benchmark", "ai_vertical", "professional_media", "ai_media", "tw_media", "curated"]
      .includes(item.source_policy.source_tier);
  }
  const siteId = readerSiteId(item);
  return siteId === "official_ai" || siteId === "curated_media" || item.source_tier === "official" || item.source_tier === "benchmark" || item.source_tier === "curated";
}

function itemSourceType(item) {
  const siteId = readerSiteId(item);
  const tier = item.source_tier || "";
  if (siteId === "official_ai" || tier === "official") return "official";
  if (
    siteId === "curated_media"
    || siteId === "llm_stats_models"
    || siteId === "llm_rumors"
    || siteId === "runtimewire"
  ) return "media";
  if (siteId === "opmlrss" || tier === "user_opml") return "rss";
  return "aggregate";
}

function multiSourceEventKeys(items) {
  const map = new Map();
  (items || []).forEach((item) => {
    const key = eventKey(item);
    if (!map.has(key)) map.set(key, new Set());
    const publisherKey = item && item.corroboration_key;
    if (typeof publisherKey === "string" && publisherKey.length > 0) {
      map.get(key).add(publisherKey);
    }
  });
  return new Set(Array.from(map.entries())
    .filter(([, sources]) => sources.size > 1)
    .map(([key]) => key));
}

function itemMatchesSignalLevel(item, multiSourceKeys = new Set()) {
  if (!state.signalLevelFilter) return true;
  if (state.signalLevelFilter === "high") return isHighPriorityItem(item);
  if (state.signalLevelFilter === "curated") return isCuratedItem(item);
  if (state.signalLevelFilter === "multi") return multiSourceKeys.has(eventKey(item));
  return true;
}

function itemMatchesBusinessEvent(item, eventCode = state.businessEventFilter) {
  return !eventCode || (Array.isArray(item?.business_events) && item.business_events.includes(eventCode));
}

function sectionStats(sectionId) {
  const items = sectionItems(modeItems(sectionId), sectionId);
  const highCount = items.filter((item) => isHighPriorityItem(item)).length;
  const sourceSet = new Set(items.map((item) => item.source || item.site_name || item.site_id).filter(Boolean));
  return { items, count: items.length, highCount, sourceCount: sourceSet.size };
}

function renderSectionTabs() {
  if (!sectionTabsEl) return;
  sectionTabsEl.innerHTML = "";
  SECTION_DEFS.forEach((section) => {
    const stats = sectionStats(section.id);
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `section-tab ${state.activeSection === section.id ? "active" : ""}`;
    btn.setAttribute("role", "tab");
    btn.setAttribute("aria-selected", state.activeSection === section.id ? "true" : "false");
    btn.dataset.section = section.id;
    btn.innerHTML = `<span>${section.label}</span><strong>${fmtNumber(stats.count)}</strong>`;
    btn.addEventListener("click", () => {
      state.activeSection = section.id;
      state.briefExpanded = false;
      renderSectionTabs();
      renderModeSwitch();
      renderSiteFilters();
      renderBriefPicks();
      renderList();
    });
    sectionTabsEl.appendChild(btn);
  });
  renderSectionFilterSelect();
}

function renderSectionFilterSelect() {
  if (!sectionSelectEl) return;
  if (!sectionSelectEl.options.length) {
    SECTION_DEFS.forEach((section) => {
      const option = document.createElement("option");
      option.value = section.id;
      option.textContent = section.label;
      sectionSelectEl.appendChild(option);
    });
  }
  sectionSelectEl.value = state.activeSection;
}

function renderSectionSummary(filteredItems = null) {
  if (!sectionSummaryEl) return;
  const section = SECTION_BY_ID[state.activeSection] || SECTION_BY_ID.hot;
  const items = filteredItems || getFilteredItems();
  const selectedKeys = new Set(getFilteredItems("selected").map(item => item.id || item.url));
  const selectedCount = displayItemCount(items.filter(item => selectedKeys.has(item.id || item.url)));
  const publishers = new Set(items.map(item => generalReaderSource(item).publisher).filter(Boolean));
  const noun = state.mode === "selected" ? "精選新聞" : state.mode === "all" ? "收錄內容" : "AI 新聞";
  const selectionNote = state.mode === "selected" ? "" : `（含 ${fmtNumber(selectedCount)} 篇精選新聞）`;
  const topic = section.id === "hot" ? "" : `${section.label} · `;
  sectionSummaryEl.textContent = `${topic}過去 24 小時 · ${fmtNumber(displayItemCount(items))} 篇${noun}${selectionNote} · ${fmtNumber(publishers.size)} 個發布者`;
}

function siteRatioText(siteStats) {
  const count = Number(siteStats.count || 0);
  const raw = Number(siteStats.raw_count ?? siteStats.count ?? 0);
  if (!raw) {
    const scanned = Number(siteRow(siteStats.site_id)?.item_count || 0);
    if (!count && scanned) return `24h 0 · 已掃 ${fmtNumber(scanned)}`;
    if (!count) return "已掃 0";
    return `${fmtNumber(count)} 篇`;
  }
  if (raw === count) return `${fmtNumber(count)} 篇`;
  return `${fmtNumber(count)}/${fmtNumber(raw)} · ${Math.round((count / raw) * 100)}%AI`;
}

function renderSiteFilters() {
  const stats = currentSiteStats();

  siteSelectEl.innerHTML = '<option value="">全部來源類型</option>';
  stats.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s.site_id;
    opt.textContent = `${s.site_name} (${siteRatioText(s)})`;
    siteSelectEl.appendChild(opt);
  });
  siteSelectEl.value = state.siteFilter;

  sitePillsEl.innerHTML = "";
  const allPill = document.createElement("button");
  allPill.className = `pill ${state.siteFilter === "" ? "active" : ""}`;
  allPill.textContent = "全部來源類型";
  allPill.onclick = () => {
    state.siteFilter = "";
    renderSiteFilters();
    renderBriefPicks();
    renderList();
  };
  sitePillsEl.appendChild(allPill);

  stats.forEach((s) => {
    const btn = document.createElement("button");
    btn.className = `pill ${state.siteFilter === s.site_id ? "active" : ""}`;
    btn.textContent = `${s.site_name} ${siteRatioText(s)}`;
    btn.onclick = () => {
      state.siteFilter = s.site_id;
      renderSiteFilters();
      renderBriefPicks();
      renderList();
    };
    sitePillsEl.appendChild(btn);
  });
}

function renderModeSwitch() {
  const selectedCount = displayItemCount(getFilteredItems("selected"));
  const aiCount = displayItemCount(getFilteredItems("ai"));
  modeSelectedBtnEl.textContent = `精選新聞 ${fmtNumber(selectedCount)}`;
  modeAiBtnEl.textContent = `全部 AI 新聞 ${fmtNumber(aiCount)}`;
  if (viewAllAiBtnEl) {
    viewAllAiBtnEl.hidden = state.mode !== "selected";
    viewAllAiBtnEl.textContent = `查看全部 AI 新聞（${fmtNumber(aiCount)}）`;
  }
  const scope = state.mode === "selected" ? "精選新聞" : state.mode === "ai" ? "全部 AI 新聞" : "全部收錄內容";
  if (searchInputEl) {
    searchInputEl.placeholder = `搜尋${scope}／來源`;
    searchInputEl.setAttribute("aria-label", `搜尋${scope}或來源；同時篩選上方重點新聞`);
  }
  modeSelectedBtnEl.classList.toggle("active", state.mode === "selected");
  modeAiBtnEl.classList.toggle("active", state.mode === "ai");
  modeAllBtnEl.classList.toggle("active", state.mode === "all");
  modeSelectedBtnEl.setAttribute("aria-pressed", state.mode === "selected" ? "true" : "false");
  modeAiBtnEl.setAttribute("aria-pressed", state.mode === "ai" ? "true" : "false");
  modeAllBtnEl.setAttribute("aria-pressed", state.mode === "all" ? "true" : "false");
  if (allDedupeWrapEl) allDedupeWrapEl.classList.toggle("show", state.mode === "all");
  if (allDedupeToggleEl) allDedupeToggleEl.checked = state.allDedup;
  if (allDedupeLabelEl) allDedupeLabelEl.textContent = state.allDedup ? "合併重複內容：開" : "合併重複內容：關";
  if (listTitleEl) {
    listTitleEl.textContent = listTitleText();
  }
  renderClearFiltersButton();
  renderSectionSummary();
}

function listTitleText() {
  const section = SECTION_BY_ID[state.activeSection] || SECTION_BY_ID.hot;
  const pool = state.mode === "selected"
    ? "精選新聞"
    : (state.mode === "all"
      ? (state.allDedup ? "全部收錄內容 · 已合併重複" : "全部收錄內容 · 未合併重複")
      : "全部 AI 新聞");
  return state.activeSection === "hot" ? pool : `${section.label} · ${pool}`;
}

function sortItemsForList(items) {
  const sorted = [...items];
  if (state.activeSection === "models") {
    return sorted.sort((a, b) => {
      const byRelease = Number(itemHasModelRelease(b)) - Number(itemHasModelRelease(a));
      if (byRelease !== 0) return byRelease;
      return itemPriorityScore(b) - itemPriorityScore(a) || timelineMs(b) - timelineMs(a);
    });
  }
  return sorted.sort((a, b) => itemPriorityScore(b) - itemPriorityScore(a) || timelineMs(b) - timelineMs(a));
}

function effectiveAllItems() {
  return safeItems(state.allDedup ? state.itemsAll : state.itemsAllRaw);
}

function itemHasModelRelease(item) {
  return Array.isArray(item && item.business_events) && item.business_events.includes("model_release");
}

function mergeModelReleaseItems(baseItems, releaseItems, activeSection) {
  const base = Array.isArray(baseItems) ? baseItems : [];
  if (activeSection !== "models") return base;
  const seen = new Set(base.map((item) => item.id || item.url || `${item.site_id || ""}::${item.title || ""}`));
  const merged = [...base];
  (Array.isArray(releaseItems) ? releaseItems : []).forEach((item) => {
    const key = item.id || item.url || `${item.site_id || ""}::${item.title || ""}`;
    if (seen.has(key)) return;
    seen.add(key);
    merged.push(item);
  });
  return merged;
}

function modeItems(sectionId = state.activeSection, mode = state.mode) {
  if (mode === "all") return effectiveAllItems();
  const aiItems = safeItems(state.itemsAi);
  const base = mode === "selected" ? aiItems.filter((item) => isHighPriorityItem(item)) : aiItems;
  const releases = sectionId !== "models" || typeof AiRadarGovernance === "undefined" || !AiRadarGovernance.readRadarEvents ? []
    : AiRadarGovernance.readRadarEvents(state.modelReleases24h, state.latestGovernanceMeta, state);
  return mergeModelReleaseItems(base, releases, sectionId);
}

function sectionItems(items = modeItems(), sectionId = state.activeSection) {
  const source = Array.isArray(items) ? items : [];
  if (sectionId === "hot") {
    return [...source].sort((a, b) => itemPriorityScore(b) - itemPriorityScore(a) || timelineMs(b) - timelineMs(a));
  }
  return source.filter((item) => itemMatchesSection(item, sectionId));
}

function getFilteredItems(mode = state.mode) {
  const q = state.query.trim().toLowerCase();
  const preliminary = sectionItems(modeItems(state.activeSection, mode)).filter((item) => {
    if (state.siteFilter && generalReaderSource(item).level !== state.siteFilter) return false;
    if (state.sourceTypeFilter && generalReaderSource(item).level !== state.sourceTypeFilter) return false;
    if (!itemMatchesBusinessEvent(item)) return false;
    if (!q) return true;
    const hay = `${item.title || ""} ${item.title_zh || ""} ${item.title_en || ""} ${item.site_name || ""} ${item.source || ""} ${sourceDisplayName(item)}`.toLowerCase();
    return hay.includes(q);
  });
  const multiKeys = multiSourceEventKeys(preliminary);
  return preliminary.filter((item) => itemMatchesSignalLevel(item, multiKeys));
}

function repairDisplayedTitle(original, translated) {
  let result = String(translated || "").trim();
  const source = String(original || "");
  if (/\bCodex\b/i.test(source)) result = result.replaceAll("法典", "Codex");
  if (/\bBug Bounty\b/i.test(source)) result = result.replaceAll("錯誤賞金", "漏洞懸賞").replaceAll("Bug 賞金", "漏洞懸賞");
  if (/\bBio Bug Bounty\b/i.test(source)) result = result.replaceAll("生物漏洞懸賞", "生物安全漏洞懸賞");
  if (/\brepositor(?:y|ies)\b/i.test(source)) result = result.replaceAll("儲存庫", "程式碼倉庫");
  if (/\bdesktop app\b/i.test(source)) result = result.replaceAll("桌面應用程式", "桌面應用");
  return result;
}

function isMostlyEnglishTitle(text) {
  const value = String(text || "").trim();
  const latin = (value.match(/[A-Za-z]/g) || []).length;
  const cjk = (value.match(/[\u3400-\u9fff]/g) || []).length;
  return latin >= 4 && latin > cjk * 2;
}

function itemTitleText(item) {
  const preferred = (item.title_zh || item.title || item.title_en || "未命名新聞").trim();
  const titleParts = preferred.includes(" / ") ? preferred.split(" / ") : [];
  const display = !item.title_zh && titleParts.length ? titleParts[0].trim() : preferred;
  const original = item.title_en || item.title_original || (titleParts.length > 1 ? titleParts.slice(1).join(" / ") : "");
  return repairDisplayedTitle(original, display);
}

function itemOriginalTitleText(item) {
  const explicit = String(item?.title_en || "").trim();
  if (isMostlyEnglishTitle(explicit) && explicit !== itemTitleText(item)) return explicit;
  const bilingual = String(item?.title || item?.title_bilingual || "").trim();
  if (bilingual.includes(" / ")) {
    const [, ...rest] = bilingual.split(" / ");
    const original = rest.join(" / ").trim();
    if (isMostlyEnglishTitle(original) && original !== itemTitleText(item)) return original;
  }
  const original = String(item?.title_original || "").trim();
  if (isMostlyEnglishTitle(original) && original !== itemTitleText(item)) return original;
  return "";
}

function stripSummaryAttribution(text, sourceText = "") {
  // Match publisher footers at the end, not substantive sentences such as 本文討論….
  const chinese = /(?:本文|本篇(?:文章)?|[這这]篇(?:文章|(?=題為|题为|名為|名为))|文章|[該该]文)(?:(?:\s*[《〈「『（(“"][^。！？]*?[》〉」』）)”"]|\s+[^。！？]*?|(?:題為|题为|名為|名为)[^。！？]*?)(?:的文章)?)?\s*[，,]?\s*(?:最先|最初|首次|初次|最早|首先)?(?:發表|发表|發布|发布|刊登|刊載|刊载|首發|首发)(?:於|于|在)\s*[^。！？，,；;]+[。.]?$/u;
  const english = /\b(?:The|This) (?:article|post)\b(?:[^.!?]|\.(?=\S)|[!?](?=\s+(?:appeared|first|was)))*?\b(?:appeared first on|first appeared on|was (?:first|originally) published (?:on|in))\s+(?<publisher>[^,;.!?]+(?:\.[^,;.!?\s]+)*)\s*[.!]?$/iu;
  const clean = text.replace(chinese, "").replace(english, "").trim();
  if (clean !== text) return clean;
  // Use the publisher proved by the original footer for legacy translations.
  const native = String(sourceText).replace(/\s+/g, " ").trim().match(english);
  if (!native) return text;
  const publisher = native.groups.publisher.trim().replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const clause = text.match(new RegExp("(?:發表|发表|發布|发布|發佈|刊登|刊載|刊载|出現|出现|首發|首发)\\s*(?:於|于|在)\\s*[《〈「]?" + publisher + "[》〉」]?\\s*(?:網站|网站)?\\s*上?[。.!]?$", "iu"));
  if (!clause) return text;
  const pairs = { "《": "》", "〈": "〉", "「": "」", "『": "』", "（": "）", "(": ")", "“": "”", '"': '"' };
  const stack = [];
  let start = 0;
  for (let index = 0; index < clause.index; index += 1) {
    const char = text[index];
    if (stack.length && char === stack[stack.length - 1]) stack.pop();
    else if (pairs[char]) stack.push(pairs[char]);
    else if (!stack.length && "。！？!?".includes(char)) start = index + 1;
  }
  if (start === 0 && !text.startsWith('"') && !/^(?:[《〈「『（(“]|本文|本篇|[這这]篇|文章|[該该]文)/u.test(text)) return text;
  return text.slice(0, start).trim();
}

function itemSummaryText(item, maxLength = 180) {
  const normalize = (value) => String(value || "").normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
  const titles = [item?.title, item?.title_original, item?.title_zh, item?.title_en].map(normalize).filter(Boolean);
  const publishers = [item?.publisher?.name, item?.source, item?.source_name].map((value) =>
    normalize(String(value || "").replace(/\s*\(Google News\)\s*$/i, ""))).filter(Boolean);
  const useful = (text) => {
    if (/^(?:點選|點擊|点击)?\s*(?:查看|檢視|检视|閱讀|阅读)?\s*(?:全文|原文)[\s>＞»。…]*$/u.test(text)) return false;
    const key = normalize(text);
    return key && !publishers.includes(key) && !titles.some((title) =>
      key === title || publishers.some((publisher) => key === title + publisher || key === publisher + title));
  };
  const raw = String(item?.summary || item?.reader_summary || "").replace(/\s+/g, " ").trim();
  const original = stripSummaryAttribution(raw);
  if (original && !useful(original)) return "";
  const translated = stripSummaryAttribution(String(item?.summary_zh || "").replace(/\s+/g, " ").trim(), raw);
  if (String(item?.summary_zh || "").trim() && !translated) return "";
  const text = useful(translated) ? translated : original;
  if (!text) return "";
  return text.length > maxLength ? `${text.slice(0, maxLength - 1).trim()}…` : text;
}

function scorePercent(item) {
  const score = Number(item.ai_score ?? item.score ?? 0);
  if (!Number.isFinite(score) || score <= 0) return 0;
  return Math.round(score <= 1 ? score * 100 : score);
}

function scoreTone(score) {
  if (score >= 90) return "hot";
  if (score >= 75) return "strong";
  return "watch";
}

function itemLabelTone(item) {
  const label = item.ai_label || "";
  if (item.site_id === "official_ai") return "official";
  if (label === "curated_hotlist") return "hot";
  if (label === "model_release") return "models";
  if (label === "developer_tool" || label === "developer_tooling" || label === "infrastructure" || label === "infra_compute") return "devtools";
  if (label === "research_paper") return "research";
  if (label === "industry_business") return "industry";
  if (label === "ai_product_update" || label === "agent_workflow" || label === "robotics") return "products";
  if (itemSections(item).has("security")) return "security";
  return "default";
}

function itemTagTone(label) {
  const text = String(label || "");
  if (text.includes("多源")) return "strong";
  if (text.includes("官方")) return "official";
  if (text.includes("精選") || text.includes("熱點")) return "hot";
  if (text.includes("HN")) return "aggregate";
  if (text.includes("模型")) return "models";
  if (text.includes("開發")) return "devtools";
  if (text.includes("研究")) return "research";
  if (text.includes("資安")) return "security";
  if (text.includes("產品")) return "products";
  if (text.includes("產業")) return "industry";
  return "default";
}

function itemTagChip(label) {
  const tag = document.createElement("span");
  tag.className = `signal-tag tone-${itemTagTone(label)}`;
  tag.textContent = label;
  return tag;
}

function setSourceBadge(el, label, tone = "default", title = "") {
  el.className = `source source-chip kind-${tone}`;
  el.innerHTML = "";
  if (title) el.title = title;
  const dot = document.createElement("span");
  dot.className = "source-dot";
  dot.setAttribute("aria-hidden", "true");
  const text = document.createElement("span");
  text.className = "source-chip-label";
  text.textContent = label || "來源";
  el.append(dot, text);
}

function sourceTierPercent(item) {
  if (Number.isFinite(item.source_tier_weight) && item.source_tier_weight >= 0 && item.source_tier_weight <= 1) {
    return item.source_tier_weight * 100;
  }
  const policy = item.source_policy;
  if (policy ? policy.source_tier === "official" : item.site_id === "official_ai") return 100;
  const rank = Number(policy?.source_tier_rank ?? item.source_tier_rank);
  if (!Number.isFinite(rank)) return 38;
  return Math.max(28, Math.min(86, 86 - rank * 9));
}

function editorialPercent(item) {
  if (sourceTierPercent(item) === 100) return 90;
  const internal = scorePercent(item);
  return internal ? Math.max(45, Math.round(internal * 0.72)) : 36;
}

function freshnessPercent(item, halfLifeHours = 48) {
  const ageMs = Date.now() - timelineMs(item);
  if (!Number.isFinite(ageMs) || ageMs < 0) return 100;
  const ageHours = ageMs / 3600000;
  return Math.max(0, Math.min(100, Math.round(100 * Math.pow(0.5, ageHours / halfLifeHours))));
}

function itemPriorityScore(item) {
  const internal = scorePercent(item);
  const editorial = editorialPercent(item);
  const source = sourceTierPercent(item);
  const freshness = freshnessPercent(item);
  const signal = Array.isArray(item.ai_signals) ? Math.min(100, item.ai_signals.length * 18) : 0;
  return Math.round((editorial * 0.3) + (source * 0.22) + (internal * 0.2) + (freshness * 0.18) + (signal * 0.1));
}

function labelText(item) {
  const labels = {
    ai_general: "AI 新聞",
    model_release: itemHasModelRelease(item) ? "模型發布" : "模型相關",
    agent_workflow: "Agent工作流",
    ai_product_update: "產品更新",
    developer_tooling: "開發工具",
    developer_tool: "開發工具",
    infrastructure: "基礎設施",
    infra_compute: "基礎設施",
    industry_business: "產業新聞",
    research_paper: "研究論文",
    robotics: "機器人",
    curated_hotlist: "焦點新聞",
    ai_tech: "技術趨勢",
  };
  return labels[item.ai_label] || item.ai_label || "AI 新聞";
}

const { itemSections, itemMatchesSection } = AiRadarSelection;

function sectionBadgeLabel(sectionId) {
  return SECTION_BY_ID[sectionId]?.short || "欄目";
}

function reasonText(item) {
  const signals = Array.isArray(item.ai_signals) ? item.ai_signals.filter(Boolean).slice(0, 3) : [];
  if (signals.length) return `命中方向：${signals.join(" / ")}`;
  if (item.ai_relevance_reason) return String(item.ai_relevance_reason).replaceAll("_", " ");
  return "來源與標題符合收錄條件";
}

function timelineIso(item) {
  const published = item.published_at || "";
  const seen = item.first_seen_at || "";
  const generated = state.generatedAt || "";
  if (published && generated) {
    const publishedMs = new Date(published).getTime();
    const generatedMs = new Date(generated).getTime();
    if (Number.isFinite(publishedMs) && Number.isFinite(generatedMs) && publishedMs > generatedMs + 10 * 60 * 1000) {
      return seen || published;
    }
  }
  return published || seen;
}

function timelineMs(item) {
  const d = new Date(timelineIso(item));
  return Number.isNaN(d.getTime()) ? 0 : d.getTime();
}

function normalizedEventText(text) {
  return String(text || "")
    .toLowerCase()
    .replace(/https?:\/\/\S+/g, "")
    .replace(/[\s\u3000]+/g, "")
    .replace(/[，。、“”‘’：:；;！!？?（）()\[\]【】《》<>·.,/\\|_-]/g, "");
}

function eventKey(item) {
  const native = item.source_material;
  const title = native?.title_original || native?.title || item.title_original || item.title_en || item.title;
  const key = String(title || "").trim().toLowerCase().replace(/\s+/g, " ");
  return key ? `title:${key}` : `article:${item.id || item.url || ""}`;
}

function itemIdentityKeys(item) {
  const keys = new Set();
  if (!item) return keys;
  const url = item.url || item.primary_url;
  if (url) keys.add(`url:${url}`);
  if (item.id) keys.add(`id:${item.id}`);
  const title = item.title_zh || item.title || item.title_en || item.title_original;
  if (title) {
    keys.add(`event:${eventKey({ ...item, title, title_zh: item.title_zh || title })}`);
    keys.add(`title:${normalizedEventText(title).slice(0, 34)}`);
  }
  return keys;
}

function storyIdentityKeys(story) {
  const keys = new Set();
  if (!story) return keys;
  const refs = [
    { id: story.story_id, title: story.title, url: story.primary_url || story.url },
    story.primary_item,
    ...(Array.isArray(story.sources) ? story.sources : []),
    ...(Array.isArray(story.items) ? story.items : []),
  ].filter(Boolean);
  refs.forEach((ref) => {
    itemIdentityKeys(ref).forEach((key) => keys.add(key));
  });
  return keys;
}

function headlineRowIdentityKeys(row) {
  const keys = new Set();
  if (!row) return keys;
  const refs = [
    row.item,
    ...(Array.isArray(row.rows) ? row.rows.map((entry) => entry.item).filter(Boolean) : []),
  ].filter(Boolean);
  refs.forEach((ref) => {
    itemIdentityKeys(ref).forEach((key) => keys.add(key));
  });
  return keys;
}

function excludedStoryKeySet(rows) {
  const keys = new Set();
  rows.forEach((row) => {
    headlineRowIdentityKeys(row).forEach((key) => keys.add(key));
  });
  return keys;
}

function storyHasAnyKey(story, keys) {
  if (!keys || !keys.size) return false;
  for (const key of storyIdentityKeys(story)) {
    if (keys.has(key)) return true;
  }
  return false;
}

function sourceSignal(item) {
  const site = readerSiteName(item);
  // Legacy ranking signals stay tied to ingress until the PG04 policy gate.
  const raw = String(item?.source || "").trim();
  const source = raw.toLowerCase() === "aibase" ? "AIBASE" : (raw || site);
  if (site === "Official AI Updates") return "官方更新";
  if (source === "AIBASE") return "AIBASE";
  if (site === "OPML RSS") return "OPML";
  return source || site || "來源";
}

function sourcePriority(item) {
  const signal = sourceSignal(item);
  if (signal === "官方更新") return 100;
  if (signal === "OPML") return 68;
  return 50;
}

function clusterBriefEvents(rows) {
  const clusters = new Map();
  rows.forEach((row) => {
    const key = eventKey(row.item);
    if (!clusters.has(key)) clusters.set(key, { key, rows: [], signals: new Set(), score: 0, primary: row });
    const cluster = clusters.get(key);
    cluster.rows.push(row);
    cluster.signals.add(sourceSignal(row.item));
    const currentPrimary = cluster.primary;
    const betterPrimary = sourcePriority(row.item) - sourcePriority(currentPrimary.item)
      || row.score - currentPrimary.score
      || timelineMs(row.item) - timelineMs(currentPrimary.item);
    if (betterPrimary > 0) cluster.primary = row;
  });
  return Array.from(clusters.values()).map((cluster) => {
    const signals = Array.from(cluster.signals);
    const maxScore = Math.max(...cluster.rows.map((row) => row.score));
    const sourceCount = storySourceCount({ sources: cluster.rows.map((row) => row.item) });
    const sourceBonus = Math.min(12, Math.max(0, sourceCount - 1) * 6);
    const candidateBonus = signals.some((s) => s === "AI HOT精選") ? 8
      : signals.some((s) => s === "官方更新") ? 5
      : 0;
    return {
      item: cluster.primary.item,
      index: cluster.primary.index,
      rows: cluster.rows,
      sourceSignals: signals,
      sourceCount,
      mergedCount: cluster.rows.length,
      score: Math.min(100, Math.round(maxScore + sourceBonus + candidateBonus)),
    };
  });
}

function storyTimeMs(story, key) {
  const iso = story && story[key];
  if (!iso) return 0;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? 0 : d.getTime();
}

function storyScore(story) {
  const raw = (story && (story.importance_score ?? story.score ?? story.importance)) || 0;
  const score = Number(raw);
  if (!Number.isFinite(score) || score <= 0) return 0;
  return Math.round(score <= 1 ? score * 100 : score);
}

function storyImportanceTone(label) {
  if (!label) return "watch";
  if (label.includes("重大")) return "hot";
  if (label.includes("官方")) return "official";
  if (label.includes("多源")) return "strong";
  if (label.includes("產業")) return "watch";
  return "watch";
}

function storyPrimaryTitleText(story) {
  const primary = (story && story.primary_item) || {};
  const explicit = String(primary.title_zh || "").trim();
  const explicitOriginal = String(primary.title_en || primary.title_original || "").trim();
  if (explicit) return repairDisplayedTitle(explicitOriginal, explicit);
  const bilingual = String(primary.title || (story && story.title) || "").trim();
  if (bilingual.includes(" / ")) {
    const [zh, en] = bilingual.split(" / ");
    return repairDisplayedTitle(explicitOriginal || en, (zh || en || bilingual).trim());
  }
  return bilingual || "未命名新聞";
}

function storyPrimaryEnText(story) {
  const primary = (story && story.primary_item) || {};
  const explicit = String(primary.title_en || primary.title_original || "").trim();
  if (isMostlyEnglishTitle(explicit) && explicit !== storyPrimaryTitleText(story)) return explicit;
  const bilingual = String(primary.title || (story && story.title) || "").trim();
  if (bilingual.includes(" / ")) {
    const [, en] = bilingual.split(" / ");
    const original = (en || "").trim();
    return isMostlyEnglishTitle(original) ? original : "";
  }
  return "";
}

function storySourceCount(story) {
  const sources = Array.isArray(story && story.sources) ? story.sources : [];
  const explicit = story && story.corroboration_count;
  if (Number.isSafeInteger(explicit) && explicit >= 0) return explicit;
  // Old snapshots have raw counts, not publisher identities. Abstain until
  // new public keys arrive rather than presenting copies as corroboration.
  return new Set(sources.map((item) => item && item.corroboration_key)
    .filter((key) => typeof key === "string" && key.length > 0)).size;
}

function storySourceRefs(story) {
  const refs = [];
  const seen = new Set();
  // sources retains article versions and past phases. Badges represent
  // publishers, not those records; this must not change evidence or votes.
  (Array.isArray(story?.sources) ? story.sources : []).forEach((src) => {
    if (!src) return;
    const kind = sourceKind(src.site_id);
    const label = sourceDisplayName(src) || "來源";
    const publisher = typeof src.corroboration_key === "string" ? src.corroboration_key.trim() : "";
    const key = publisher ? `publisher:${publisher}` : `label:${kind.tone}:${label}`;
    if (seen.has(key)) return;
    seen.add(key);
    const tone = src.source_policy?.admission_status === "unreviewed" ? "watchlist" : kind.tone;
    refs.push({ label, tone,
      ...(src.publisher?.status === "reported" ? { title: "發布者資訊由 Google News 提供" } : {}) });
  });
  return refs;
}

function storySourceCountLabel(story) {
  const count = storySourceCount(story);
  const refs = Array.isArray(story?.sources) ? story.sources : [];
  const suffix = refs.some((s) => s?.source_policy?.policy_id === "publisher-governance-v1"
    && s.source_policy.admission_status === "unreviewed") ? " · 含未審來源" : "";
  if (count) return `${count} 個發布者${suffix}`;
  const publishers = (Array.isArray(story?.sources) ? story.sources : [])
    .map((s) => s?.publisher).filter((p) => p?.schema_version === 1);
  if (publishers.some((p) => p.status === "identified" && p.name)) return `發布者已標示${suffix}`;
  if (publishers.some((p) => p.status === "reported" && p.name)) return `發布者資訊待核${suffix}`;
  return `發布者待辨識${suffix}`;
}

function storyDurationLabel(earliest, latest) {
  if (!earliest || !latest || earliest === latest) return "";
  const start = new Date(earliest).getTime();
  const end = new Date(latest).getTime();
  if (!Number.isFinite(start) || !Number.isFinite(end)) return "";
  const minutes = Math.round(Math.abs(end - start) / 60000);
  if (minutes < 20) return "短時集中";
  if (minutes < 60) return `發酵 ${minutes} 分鐘`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `發酵 ${hours}小時${rest}分` : `發酵 ${hours}小時`;
}

function formatStoryTime(story) {
  if (story.brief_event_id) {
    const basis = story.effective_basis || story.initial_basis;
    const label = basis === "first_observed" ? "本系統初見" : story.last_material_at ? "進展報導" : "首次報導";
    const day = basis === "reported_day_upper_bound" ? story.effective_reported_day : null;
    return { latest: story.effective_at, rangeLabel: day ? `報導日期 ${day}（時刻不明）` : label, reportedDay: day };
  }
  const earliest = story.earliest_at;
  const latest = story.latest_at;
  if (latest && earliest && latest !== earliest) {
    return { latest, rangeLabel: storyDurationLabel(earliest, latest) };
  }
  return { latest: latest || earliest, rangeLabel: "" };
}

function briefReasonText(row) {
  const signals = row.sourceSignals || [];
  const sourceText = signals.length ? `報導來源：${signals.join(" / ")}` : "單一發布者";
  const mergeText = row.mergedCount > 1 ? `合併 ${row.mergedCount} 篇同事件新聞` : "單篇報導";
  return `${sourceText} · ${mergeText} · ${reasonText(row.item)}`;
}

function buildBriefTimelineRow(row, rank) {
  const { item, score } = row;
  const link = document.createElement("a");
  link.className = "brief-row";
  link.href = item.url || "#";
  link.target = "_blank";
  link.rel = "noopener noreferrer";

  const time = document.createElement("time");
  time.className = "brief-row-time";
  time.textContent = fmtArticleTime(item, timelineIso(item));

  const body = document.createElement("div");
  body.className = "brief-row-body";
  const meta = document.createElement("div");
  meta.className = "brief-row-meta";
  meta.innerHTML = `<span>#${rank}</span><span>${item.site_name || "來源"}</span><strong>${score}分</strong>`;
  (row.sourceSignals || []).slice(0, 4).forEach((signal) => {
    appendSourceChip(meta, signal, sourceSignalTone(signal), "source-chip source-hit");
  });
  const title = document.createElement("div");
  title.className = "brief-row-title";
  title.textContent = itemTitleText(item);
  const originalTitle = itemOriginalTitleText(item);
  const original = document.createElement("div");
  original.className = "brief-row-original";
  original.hidden = !originalTitle;
  original.textContent = originalTitle;
  const reason = document.createElement("div");
  reason.className = "brief-row-reason";
  reason.textContent = briefReasonText(row);
  const originalAction = document.createElement("span");
  originalAction.className = "original-action";
  originalAction.textContent = "檢視原文 ↗";
  body.append(meta, title, original, reason, originalAction);

  link.append(time, body);
  return link;
}

function buildStoryCard(story, rank) {
  const link = document.createElement("a");
  link.className = "story-row";
  if (story.brief_event_id) link.dataset.briefEventId = story.brief_event_id;
  const primary = story.primary_item || {};
  link.href = primary.url || story.primary_url || story.url || "#";
  link.target = "_blank";
  link.rel = "noopener noreferrer";

  const time = document.createElement("div");
  time.className = "story-time";
  const { latest, rangeLabel, reportedDay } = formatStoryTime(story);
  const labelEl = document.createElement("span");
  labelEl.className = "story-time-label";
  labelEl.textContent = story.brief_event_id ? "報導時間" : "最新報導";
  const latestEl = document.createElement("span");
  latestEl.className = "story-time-latest";
  latestEl.textContent = reportedDay || fmtTime(latest);
  time.append(labelEl, latestEl);
  if (rangeLabel) {
    const rangeEl = document.createElement("span");
    rangeEl.className = "story-time-range";
    rangeEl.textContent = rangeLabel;
    rangeEl.title = story.brief_event_id ? "採首次報導或具體進展報導時間；重發不延長有效期。" : "最早來源到最新來源的時間差，不是距離現在多久。";
    time.appendChild(rangeEl);
  }

  const body = document.createElement("div");
  body.className = "story-body";

  const meta = document.createElement("div");
  meta.className = "story-meta";
  const rankEl = document.createElement("span");
  rankEl.className = "story-rank";
  rankEl.textContent = `#${rank}`;
  meta.appendChild(rankEl);
  appendSignalLabels(meta, story);
  storyBusinessEvents(story).forEach((badge) => {
    meta.appendChild(businessEventChip(badge));
  });
  if (story.importance_label) {
    const imp = document.createElement("span");
    imp.className = `story-importance ${storyImportanceTone(story.importance_label)}`;
    imp.textContent = story.importance_label;
    meta.appendChild(imp);
  }
  const countEl = document.createElement("span");
  countEl.className = "story-count";
  countEl.textContent = storySourceCountLabel(story);
  meta.appendChild(countEl);
  const featured = ["core", "supplement"].includes(story.selection_class);
  const displayScore = featured ? storyScore(story) : storySortScore(story);
  if (displayScore > 0) {
    const scoreEl = document.createElement("strong");
    scoreEl.className = `story-score ${state.briefView === "hot" ? "heat" : ""}`.trim();
    scoreEl.title = featured ? "重點排序分：影響評分、核心加分與新鮮度；同發布者另有排序扣分。"
      : state.briefView === "hot" ? "多方報導熱度，依發布者數量與時間衰減計算。" : "優先閱讀分";
    scoreEl.innerHTML = `<span>${displayScore}</span><small>${featured ? "重點排序分" : state.briefView === "hot" ? "報導熱度" : "優先閱讀分"}</small>`;
    meta.appendChild(scoreEl);
  }
  body.appendChild(meta);

  const sources = storySourceRefs(story);
  if (sources.length) {
    const sourcesEl = document.createElement("div");
    sourcesEl.className = "story-sources";
    sources.slice(0, 6).forEach(({ label, tone, title }) => {
      const tag = sourceChip(label, tone, "story-source-chip source-chip", title);
      sourcesEl.appendChild(tag);
    });
    if (sources.length > 6) {
      const more = document.createElement("span");
      more.className = "story-source-more";
      more.textContent = `+${sources.length - 6}`;
      sourcesEl.appendChild(more);
    }
    body.appendChild(sourcesEl);
  }

  const title = document.createElement("div");
  title.className = "story-title";
  const primaryTitle = storyPrimaryTitleText(story);
  const enTitle = storyPrimaryEnText(story);
  if (enTitle && enTitle !== primaryTitle) {
    const zh = document.createElement("span");
    zh.className = "story-title-zh";
    zh.textContent = primaryTitle;
    const sub = document.createElement("span");
    sub.className = "story-title-en";
    sub.textContent = enTitle;
    title.append(zh, sub);
  } else {
    title.textContent = primaryTitle;
  }
  body.appendChild(title);

  const generatedSummary = storyNewsSummaryText(story);
  const sourceSummary = generatedSummary ? "" : itemSummaryText(primary);
  if (generatedSummary || sourceSummary) {
    const summary = document.createElement("p");
    summary.className = "story-ai-summary";
    summary.textContent = generatedSummary ? `AI 摘要 · ${generatedSummary}` : `來源摘要 · ${sourceSummary}`;
    body.appendChild(summary);
  }

  const originalAction = document.createElement("span");
  originalAction.className = "original-action";
  originalAction.textContent = "檢視原文 ↗";
  body.appendChild(originalAction);

  link.append(time, body);
  return link;
}

const HOT_DECAY_HOURS = 12;
const HOT_SCORE_SCALE = 60;

function storyHotness(story) {
  const sources = storySourceCount(story);
  if (sources < 2) return 0;
  const latest = storyTimeMs(story, "latest_at") || storyTimeMs(story, "earliest_at");
  const ageHours = latest ? Math.max(0, (Date.now() - latest) / 3600000) : 24;
  return (sources - 1) * Math.exp(-ageHours / HOT_DECAY_HOURS);
}

function storyHotScore(story) {
  const raw = storyHotness(story);
  if (raw <= 0) return 0;
  return Math.max(1, Math.min(100, Math.round(raw * HOT_SCORE_SCALE)));
}

function storySortScore(story) {
  return state.briefView === "hot" ? storyHotScore(story) : storyScore(story);
}

// feature/business-signal: a story counts as a business-event hit if its own
// business_events array (union of all merged items, see build_story_record()
// in scripts/update_news.py) or its primary_item's business_events is
// non-empty - the latter covers fallback rows built straight from raw items
// rather than merged story objects.
function storyHasBusinessEvent(story) {
  return storyBusinessEvents(story).length > 0;
}

// Shared four-level sort key for the 今日重點新聞 block, applied to both the
// "hot" and "timeline" views: business-event hit dominates, then hot score,
// then backend importance score, then recency as the final tiebreak.
function briefStorySortCompare(a, b) {
  const byBusiness = (storyHasBusinessEvent(b) ? 1 : 0) - (storyHasBusinessEvent(a) ? 1 : 0);
  if (byBusiness !== 0) return byBusiness;
  const byHotScore = storyHotScore(b) - storyHotScore(a);
  if (byHotScore !== 0) return byHotScore;
  const byImportance = storyScore(b) - storyScore(a);
  if (byImportance !== 0) return byImportance;
  const aLatest = storyTimeMs(a, "latest_at") || storyTimeMs(a, "earliest_at");
  const bLatest = storyTimeMs(b, "latest_at") || storyTimeMs(b, "earliest_at");
  return bLatest - aLatest;
}

// feature/business-signal: a business-event hit earns hot-pool eligibility on
// its own merit, even as a single source - storyHotness()'s sources>=2 floor
// exists to keep purely-recency noise out, not to suppress confirmed
// earnings/security/pricing/etc. events that haven't been corroborated yet.
// briefStorySortCompare's four-tier order (business hit first) is unchanged;
// this only widens who is allowed into the pool it sorts.
function hotStories(stories) {
  return stories
    .filter((story) => storyHotness(story) > 0 || storyHasBusinessEvent(story))
    .sort((a, b) => {
      const byShared = briefStorySortCompare(a, b);
      if (byShared !== 0) return byShared;
      const byHotRaw = storyHotness(b) - storyHotness(a);
      if (byHotRaw !== 0) return byHotRaw;
      const byEditorial = storyScore(b) - storyScore(a);
      if (byEditorial !== 0) return byEditorial;
      return storyTimeMs(b, "latest_at") - storyTimeMs(a, "latest_at");
    });
}

function renderBriefFallback(picks) {
  briefPicksListEl.innerHTML = "";
  briefPicksListEl.className = "brief-board";

  const note = document.createElement("div");
  note.className = "brief-fallback-note";
  note.textContent = "重點新聞整理資料暫未生成，先展示候選內容。";
  briefPicksListEl.appendChild(note);

  if (!picks.length) {
    const empty = document.createElement("div");
    empty.className = "brief-empty";
    empty.textContent = "當前資料裡沒有可展示的評分欄位。";
    briefPicksListEl.appendChild(empty);
    return;
  }

  const timelinePicks = [...picks].sort((a, b) => {
    const byTime = timelineMs(b.item) - timelineMs(a.item);
    if (byTime !== 0) return byTime;
    return b.score - a.score || a.index - b.index;
  });
  const list = document.createElement("div");
  list.className = "brief-compact-list";
  const visiblePicks = state.briefExpanded ? timelinePicks : timelinePicks.slice(0, BRIEF_TIMELINE_LIMIT);
  visiblePicks.forEach((row, index) => {
    list.appendChild(buildBriefTimelineRow(row, index + 1));
  });
  briefPicksListEl.appendChild(list);
  if (timelinePicks.length > BRIEF_TIMELINE_LIMIT) {
    const moreBtn = document.createElement("button");
    moreBtn.type = "button";
    moreBtn.className = "brief-more-btn";
    moreBtn.textContent = state.briefExpanded ? "收起" : "展開完整時間線";
    moreBtn.addEventListener("click", () => {
      state.briefExpanded = !state.briefExpanded;
      renderBriefPicks();
    });
    briefPicksListEl.appendChild(moreBtn);
  }
  document.dispatchEvent(new CustomEvent("aiRadar:briefRendered"));
}

function storyMatchesFilteredItems(story, filteredItems) {
  if (
    state.activeSection === "hot" &&
    !state.siteFilter &&
    !state.sourceTypeFilter &&
    !state.signalLevelFilter &&
    !state.query.trim()
  ) return true;
  const urls = new Set(filteredItems.map((item) => item.url).filter(Boolean));
  const ids = new Set(filteredItems.map((item) => item.id).filter(Boolean));
  const storyRefs = [
    story.primary_item,
    ...(Array.isArray(story.sources) ? story.sources : []),
    ...(Array.isArray(story.items) ? story.items : []),
  ].filter(Boolean);
  return storyRefs.some((ref) => (ref.url && urls.has(ref.url)) || (ref.id && ids.has(ref.id)));
}

function briefStories() {
  const resolved = resolveBriefProjection(), selected = new Set(resolved.projection?.selected_event_ids || []);
  return (resolved.projection?.events || []).filter((story) => selected.has(story.brief_event_id) && !isUnsafeStory(story));
}

function mergedStories() {
  return (Array.isArray(state.storiesMerged?.stories) ? state.storiesMerged.stories : []).filter((story) => !isUnsafeStory(story));
}

function storyStableKey(story) {
  if (!story) return "";
  return story.story_id || story.primary_url || story.url || story.primary_item?.url || story.title || "";
}

function uniqueStories(stories, excludeKeys = new Set(), excludeIdentityKeys = new Set()) {
  const seen = new Set(excludeKeys);
  return stories.filter((story) => {
    const key = storyStableKey(story);
    if (key && seen.has(key)) return false;
    if (storyHasAnyKey(story, excludeIdentityKeys)) return false;
    if (key) seen.add(key);
    return true;
  });
}

function currentStoryPools(filteredItems) {
  const resolved = resolveBriefProjection();
  const merged = (resolved.projection?.events || []).filter((story) =>
    story.eligible && Date.parse(story.effective_at) <= Date.now() && Date.now() < Date.parse(story.expires_at)
    && !isUnsafeStory(story) && briefEventMatchesFilters(story));
  const selected = new Set(resolved.projection?.selected_event_ids || []);
  return { brief: merged.filter((story) => selected.has(story.brief_event_id)), merged,
    followup: merged.filter((story) => !selected.has(story.brief_event_id)), ...resolved };
}

// The projection is self-contained: never join a different daily generation or
// resurrect the legacy raw pool when an auxiliary response is old or incomplete.
function validBriefProjection(p) {
  if (!p || p.record_type !== "brief_event_projection" || p.schema_version !== 1
    || p.matcher_version !== "brief-event-v1" || !["ready", "recovered"].includes(p.status)
    || !/^bg1_[0-9a-f]{24}$/.test(p.generation_id || "")
    || !/^[0-9a-f]{64}$/.test(p.state_revision || "") || p.history_complete !== false
    || !Number.isFinite(Date.parse(p.generated_at)) || Date.parse(p.generated_at) > Date.now() + 300000
    || !p.diagnostics || typeof p.diagnostics.recovery_mode !== "string" || !Array.isArray(p.diagnostics.errors)
    || !Array.isArray(p.events) || p.events.length > 10000 || !Array.isArray(p.selected_event_ids)
    || p.selected_event_ids.length > 20) return false;
  const ids = new Set();
  for (const e of p.events) {
    const required = ["identity", "title", "url", "source", "business_events", "source_count", "item_count", "duplicate_count", "score", "category", "importance_breakdown", "initial_basis", "first_observed_at", "last_material_at", "last_reported_at", "active_phase_id", "eligibility_reason", "match_evidence", "unknown_update_article_ids", "primary_url", "source_name", "source_names", "items", "importance", "importance_score", "importance_label", "reasons", "earliest_at", "latest_at"];
    if (!e || !/^be1_[0-9a-f]{24}$/.test(e.brief_event_id || "") || e.story_id !== e.brief_event_id
      || required.some((key) => !Object.prototype.hasOwnProperty.call(e, key))
      || ids.has(e.brief_event_id) || !e.primary_item || typeof e.primary_item.id !== "string"
      || typeof e.primary_item.title !== "string" || typeof e.primary_item.url !== "string"
      || !Array.isArray(e.sources) || !Array.isArray(e.member_article_ids) || !Array.isArray(e.member_story_ids)
      || !Number.isSafeInteger(e.corroboration_count) || e.corroboration_count < 0
      || !e.identity || typeof e.identity.key !== "string" || !Array.isArray(e.business_events)
      || typeof e.score !== "number" || !Number.isFinite(e.score) || e.score < 0 || e.score > 1
      || !/^bp1_[0-9a-f]{24}$/.test(e.active_phase_id || "")
      || !["source_report", "first_observed", "reported_day_upper_bound"].includes(e.effective_basis || e.initial_basis)
      || ((e.effective_basis || e.initial_basis) === "reported_day_upper_bound" && !/^\d{4}-\d{2}-\d{2}$/.test(e.effective_reported_day || ""))
      || typeof e.eligible !== "boolean" || !Number.isFinite(Date.parse(e.effective_at))
      || !Number.isFinite(Date.parse(e.initial_effective_at))
      || Date.parse(e.expires_at) - Date.parse(e.effective_at) !== 86400000
      || e.sources.some((r) => !r || typeof r.id !== "string" || typeof r.url !== "string"
        || !["active_phase", "past_phase", "context_unknown"].includes(r.role))) return false;
    ids.add(e.brief_event_id);
  }
  return new Set(p.selected_event_ids).size === p.selected_event_ids.length
    && p.selected_event_ids.every((id) => ids.has(id));
}

function resolveBriefProjection() {
  if (typeof AiRadarGovernance === "undefined" || !AiRadarGovernance.read) return { projection: null, governance: null, cached: false };
  return AiRadarGovernance.read(state);
}

function briefEventMatchesFilters(story) {
  if (state.signalLevelFilter === "multi" && storySourceCount(story) < 2) return false;
  if (state.signalLevelFilter === "high"
    && !state.itemsAi?.some(item => item.id === story.primary_item?.id && isHighPriorityItem(item))) return false;
  if (state.businessEventFilter && ![story.business_events, story.primary_item?.business_events]
    .some((events) => Array.isArray(events) && events.includes(state.businessEventFilter))) return false;
  const q = state.query.trim().toLowerCase();
  return [story.primary_item, ...story.sources].some((item) => {
    if (state.activeSection !== "hot" && !itemMatchesSection(item, state.activeSection)) return false;
    const source = generalReaderSource(item).level;
    if (state.siteFilter && source !== state.siteFilter) return false;
    if (state.sourceTypeFilter && source !== state.sourceTypeFilter) return false;
    if (state.signalLevelFilter === "curated" && !isCuratedItem(item)) return false;
    return !q || `${item.title || ""} ${item.title_zh || ""} ${item.title_en || ""} ${item.site_name || ""} ${item.source || ""} ${sourceDisplayName(item)}`.toLowerCase().includes(q);
  });
}

function scheduleReaderRefresh() {
  clearTimeout(state.readerRefreshTimer);
  state.readerRefreshTimer = null;
  if (document.hidden) return;

  const now = Date.now();
  const generated = Date.parse(state.generatedAt);
  const deadlines = [STALE_DATA_WARN_HOURS, STALE_DATA_BAD_HOURS]
    .map(hours => generated + hours * 3600000);
  for (const event of resolveBriefProjection().projection?.events || []) {
    if (event.eligible) deadlines.push(Date.parse(event.expires_at));
  }
  for (const [entry] of state.officialMaterial?.values() || []) {
    deadlines.push(Date.parse(entry.expires_at));
  }
  for (const model of [...state.llmRadar, ...state.modelReleases24h]) {
    deadlines.push(Date.parse(model.effective_at || model.published_at || model.first_seen_at) + 86400000);
  }
  if (Array.isArray(state.marketSignals)) {
    for (const signal of state.marketSignals) deadlines.push(priceSignalExpiresAt(signal));
  }
  for (const signal of state.openRouterSignals || []) {
    deadlines.push(Date.parse(signal?.observed_at) + MARKET_SIGNAL_WINDOW_MS);
  }
  const next = Math.min(...deadlines.filter(time => time > now));
  if (!Number.isFinite(next)) return;
  state.readerRefreshTimer = setTimeout(refreshReaderTime, Math.min(2147483647, next - now));
  state.readerRefreshTimer?.unref?.();
}

function refreshReaderTime() {
  if (!document.hidden) {
    renderStaleBanner();
    renderGovernedViews();
    if (state.marketSignals?.length || state.openRouterSignals?.length) renderMarketSignals();
  }
  scheduleReaderRefresh();
}

// feature/featured-source-diversity-cap: the initial five visible cards and
// the full Top 10 have different display affordances.  The source-cap must
// nevertheless be evaluated across the entire hot Top 10; otherwise a
// prolific source is merely deferred until the reader expands the panel.
// See storyRowsForPool() below.
const FEATURED_DIVERSITY_VISIBLE_SLOTS = 5;
const FEATURED_DIVERSITY_SOURCE_CAP = 2;

// feature/featured-source-diversity-cap: caps how many of the default
// FEATURED_DIVERSITY_VISIBLE_SLOTS (5) 今日重點新聞 seats a single source
// can take - but ONLY in the degenerate case diagnosed in
// .claude-reports/2026-07-21-aibase-signal-area-diagnosis.md: most badged
// candidates are single-source (storyHotScore=0), so briefStorySortCompare's
// first two tiers (business-event badge, hotScore) tie between them and the
// ranking falls through to storyScore's 22%-weighted source_tier component
// - a structural, not quality-driven, advantage. A seat is only withheld
// from a same-source row when it ties the next different-source candidate
// on both of those first two tiers; a genuine hotScore edge (real
// multi-source corroborated heat) always keeps its seat regardless of the
// cap ("真訊號優先"). When a withheld seat has no same-tier
// different-source candidate left to hand it to, the seat is simply left
// empty rather than backfilled with a lower-quality candidate ("寧缺勿濫"
// outranks diversity). Does not touch briefStorySortCompare itself, nor any
// of source_tier/storyScore's weights - this only reorders/withholds seats
// after that shared sort has already run.
function applyFeaturedSourceDiversityCap(sortedRows, capacity = FEATURED_DIVERSITY_VISIBLE_SLOTS, maxPerSource = FEATURED_DIVERSITY_SOURCE_CAP) {
  const rows = Array.isArray(sortedRows) ? sortedRows : [];
  const selected = [];
  const consumed = new Array(rows.length).fill(false);
  const perSourceCount = new Map();

  for (let i = 0; i < rows.length && selected.length < capacity; i++) {
    const row = rows[i];
    const siteId = storyCandidateSiteId(row);
    const count = perSourceCount.get(siteId) || 0;
    if (count < maxPerSource) {
      selected.push(row);
      consumed[i] = true;
      perSourceCount.set(siteId, count + 1);
      continue;
    }
    // Source already at cap: find the next not-yet-consumed candidate with
    // a different site_id further down the shared sort order.
    let nextDiffIndex = -1;
    for (let j = i + 1; j < rows.length; j++) {
      if (consumed[j]) continue;
      if (storyCandidateSiteId(rows[j]) !== siteId) {
        nextDiffIndex = j;
        break;
      }
    }
    const tiedWithAlternative = nextDiffIndex >= 0
      && storyHasBusinessEvent(row) === storyHasBusinessEvent(rows[nextDiffIndex])
      && storyHotScore(row) === storyHotScore(rows[nextDiffIndex]);
    if (tiedWithAlternative) continue; // diversity applies - defer this row, let the alternative take the seat
    selected.push(row);
    consumed[i] = true;
    perSourceCount.set(siteId, count + 1);
  }

  // Deferred/unreached rows keep their original relative order at the tail,
  // so expanding past the default slots still shows everything, just with
  // the first FEATURED_DIVERSITY_VISIBLE_SLOTS re-ordered for diversity.
  const tail = rows.filter((_, idx) => !consumed[idx]);
  return [...selected, ...tail];
}

function storyRowsForPool(stories) {
  const source = Array.isArray(stories) ? stories : [];
  if (source.some((story) => story.selection_class)) {
    return dplusStories(source, state.briefView, state.briefView === "hot" ? BRIEF_HOT_LIMIT : BRIEF_TIMELINE_LIMIT).map(storyToBriefRow);
  }
  const pool = state.briefView === "hot"
    ? applyFeaturedSourceDiversityCap(hotStories(source), BRIEF_HOT_LIMIT).slice(0, BRIEF_HOT_LIMIT)
    : applyFeaturedSourceDiversityCap(latestStories(source)).slice(0, BRIEF_TIMELINE_LIMIT);
  return pool.map(storyToBriefRow);
}

function dplusStories(stories, view, limit) {
  // No qualification or lower-list threshold is inferred here. Input already
  // passed the versioned guard and reader filters, including source permissions.
  const counts = new Map(), selected = [];
  const primary = stories.filter(s => s.supplement_impact?.passes);
  const pool = primary.concat(stories.filter(s => s.selection_tier === "fallback"));
  const maximum = Math.min(5, Math.max(primary.length, Math.min(3, primary.length + 2)));
  const remaining = pool.map(s => {
    const score = AiRadarGovernance.rank(s.supplement_impact, s.selection_class, s.effective_at);
    return {...s, score, importance: score, importance_score: score};
  });
  const key = s => s.governance_publisher_key || s.brief_event_id;
  while (remaining.length && selected.length < Math.min(limit, maximum)) {
    remaining.sort((a,b) => {
      if (a.selection_tier !== b.selection_tier) return a.selection_tier === "primary" ? -1 : 1;
      if (view === "timeline") {
        const time = storyTimeMs(b, "latest_at") - storyTimeMs(a, "latest_at");
        if (time) return time;
      }
      return (-a.score + .03 * (counts.get(key(a)) || 0))
        - (-b.score + .03 * (counts.get(key(b)) || 0))
        || (a.brief_event_id < b.brief_event_id ? -1 : a.brief_event_id > b.brief_event_id ? 1 : 0);
    });
    const s=remaining.shift(); selected.push(s); counts.set(key(s),(counts.get(key(s)) || 0)+1);
  }
  return selected;
}

function storyCandidateCounts(stories) {
  const source = Array.isArray(stories) ? stories : [];
  if (source.some((story) => story.selection_class)) {
    const total = dplusStories(source, "hot", BRIEF_TIMELINE_LIMIT).length;
    return { hot: Math.min(BRIEF_HOT_LIMIT, total), timeline: total, hotTotal: total, timelineTotal: total };
  }
  const hotTotal = hotStories(source).length;
  const timelineTotal = source.length;
  return {
    hot: Math.min(BRIEF_HOT_LIMIT, hotTotal),
    timeline: Math.min(BRIEF_TIMELINE_LIMIT, timelineTotal),
    hotTotal,
    timelineTotal,
  };
}

function latestStories(stories) {
  return [...(Array.isArray(stories) ? stories : [])].sort(briefStorySortCompare);
}

function storyToBriefRow(story, index) {
  const enrichStoryItem = (entry) => ({
    ...entry,
    site_name: entry.site_name || entry.source_name || story.source_name || "",
  });
  const item = enrichStoryItem(story.primary_item || story);
  const sourceItems = [
    item,
    ...(Array.isArray(story.sources) ? story.sources.map(enrichStoryItem) : []),
  ].filter(Boolean);
  const sourceSignals = Array.from(new Set(sourceItems.map((entry) =>
    entry.publisher?.schema_version === 1 ? sourceDisplayName(entry) : sourceSignal(entry))));
  return {
    item,
    index,
    story,
    rows: sourceItems.map((sourceItem) => ({ item: sourceItem })),
    sourceSignals,
    sourceCount: storySourceCount(story),
    mergedCount: Math.max(1, Number(story.item_count) || (Array.isArray(story.sources) ? story.sources.length : 1)),
    score: storySortScore(story),
  };
}

function rankedBriefRows(stories) {
  const sorted = [...stories].sort((a, b) => {
    const aLatest = storyTimeMs(a, "latest_at") || storyTimeMs(a, "earliest_at");
    const bLatest = storyTimeMs(b, "latest_at") || storyTimeMs(b, "earliest_at");
    if (state.briefView === "hot") {
      const byHeat = storyHotScore(b) - storyHotScore(a);
      if (byHeat !== 0) return byHeat;
      const byScore = storyScore(b) - storyScore(a);
      if (byScore !== 0) return byScore;
      return bLatest - aLatest;
    }
    const byScore = storyScore(b) - storyScore(a);
    if (byScore !== 0) return byScore;
    return bLatest - aLatest;
  });
  return sorted.map(storyToBriefRow);
}

function rankedFallbackRows(items) {
  const rows = rankedClustersForItems(items);
  return state.briefView === "hot"
    ? rows.sort((a, b) => b.sourceCount - a.sourceCount || b.score - a.score || timelineMs(b.item) - timelineMs(a.item))
    : rows.sort((a, b) => timelineMs(b.item) - timelineMs(a.item) || b.score - a.score);
}

function buildBriefFollowupPanel(rows, topCount, usesStories) {
  const remaining = rows.slice(topCount);
  if (!remaining.length) return null;

  const panel = document.createElement("div");
  panel.className = "brief-story-panel";
  const heading = document.createElement("div");
  heading.className = "brief-story-panel-head";
  const viewLabel = state.briefView === "hot" ? "依重要性" : "依時間";
  heading.textContent = `更多重點新聞 · ${fmtNumber(remaining.length)} 則 · ${viewLabel}`;
  panel.appendChild(heading);

  const list = document.createElement("div");
  list.className = "brief-compact-list brief-timeline";
  const followupLimit = 2;
  const visibleRows = state.briefExpanded ? remaining : remaining.slice(0, followupLimit);
  visibleRows.forEach((row, index) => {
    const rank = topCount + index + 1;
    list.appendChild(row.story
      ? withReaderDetails(buildStoryCard(row.story, rank), row.story.primary_item, !storyNewsSummaryText(row.story))
      : buildBriefTimelineRow(row, rank));
  });
  panel.appendChild(list);

  if (remaining.length > followupLimit) {
    const moreBtn = document.createElement("button");
    moreBtn.type = "button";
    moreBtn.className = "brief-more-btn";
    moreBtn.textContent = state.briefExpanded
      ? "收起更多重點新聞"
      : `展開其餘 ${fmtNumber(remaining.length - followupLimit)} 則重點新聞`;
    moreBtn.addEventListener("click", () => {
      state.briefExpanded = !state.briefExpanded;
      renderBriefPicks();
    });
    panel.appendChild(moreBtn);
  }
  return panel;
}

function storyCandidateSiteId(story) {
  if (story?.publisher_qualified && story.governance_publisher_key) return story.governance_publisher_key;
  const item = story && (story.primary_item || story);
  const siteId = readerSiteId(item);
  // One internal curated-media pool contains independent publishers. The
  // featured diversity cap must distinguish AIBASE from The Decoder rather
  // than treating all curated outlets as one source (or vice versa).
  if (siteId === "curated_media") {
    const legacySource = String(item?.source || "").trim() || readerSiteName(item);
    return `${siteId}:${legacySource.toLowerCase() || "unknown"}`;
  }
  return siteId;
}

function renderBriefPicks({ animate = true } = {}) {
  if (!briefPicksListEl || !briefPicksMetaEl) return;
  document.dispatchEvent(new CustomEvent("aiRadar:briefWillRender"));
  briefPicksListEl.innerHTML = "";
  briefPicksListEl.className = "top-stories-grid";
  if (briefViewToggleEl) briefViewToggleEl.hidden = true;
  if (briefPicksWrapEl) briefPicksWrapEl.hidden = false;

  const section = SECTION_BY_ID[state.activeSection] || SECTION_BY_ID.hot;
  const storyPools = currentStoryPools();
  const rawStoryPool = storyPools.brief.length
    ? [...storyPools.brief, ...storyPools.followup]
    : storyPools.merged;
  const availableStoryPool = rawStoryPool;
  const usesStories = availableStoryPool.length > 0;
  const candidateCounts = storyCandidateCounts(availableStoryPool);
  const hotAvailable = usesStories && candidateCounts.hot >= 2;
  if (usesStories && !hotAvailable && state.briefView === "hot") {
    state.briefView = "timeline";
  }
  const rows = storyRowsForPool(availableStoryPool);
  const top = rows.slice(0, 3);
  if (topStoriesTitleEl) topStoriesTitleEl.textContent = state.activeSection === "hot" ? "今日重點新聞" : `${section.label}重點新聞`;
  const storyMeta = `過去 24 小時 · ${fmtNumber(rows.length)} 則重點新聞`;
  briefPicksWrapEl?.setAttribute("aria-label", topStoriesTitleEl?.textContent || "今日重點新聞");
  briefPicksMetaEl.textContent = storyPools.cached
    ? `${storyMeta} · 暫用 ${fmtTime(storyPools.projection.generated_at)} 的有效資料` : storyMeta;
  if (briefViewToggleEl) {
    briefViewToggleEl.hidden = usesStories ? !hotAvailable : true;
    if (briefHotBtnEl) briefHotBtnEl.classList.toggle("active", state.briefView === "hot");
    if (briefTimelineBtnEl) briefTimelineBtnEl.classList.toggle("active", state.briefView === "timeline");
    if (briefHotBtnEl) briefHotBtnEl.setAttribute("aria-pressed", state.briefView === "hot" ? "true" : "false");
    if (briefTimelineBtnEl) briefTimelineBtnEl.setAttribute("aria-pressed", state.briefView === "timeline" ? "true" : "false");
    if (briefHotBtnEl) briefHotBtnEl.textContent = `依重要性 ${fmtNumber(candidateCounts.hot)}`;
    if (briefTimelineBtnEl) briefTimelineBtnEl.textContent = `時間線 ${fmtNumber(candidateCounts.timeline)}`;
  }

  if (!top.length) {
    const empty = document.createElement("div");
    empty.className = "brief-empty";
    empty.textContent = storyPools.projection ? "目前沒有符合條件的重點新聞，可先查看新聞列表。" : "重點新聞暫時無法載入，可先查看新聞列表。";
    const allAi = document.createElement("button");
    allAi.type = "button";
    allAi.className = "view-all-ai-btn";
    allAi.textContent = "查看全部 AI 新聞";
    allAi.addEventListener("click", showAllAi);
    empty.appendChild(allAi);
    briefPicksListEl.appendChild(empty);
  } else {
    top.forEach((row, index) => {
      briefPicksListEl.appendChild(withReaderDetails(buildTopStoryCard(row, index + 1), row.item, !newsSummaryText(row)));
    });
  }

  const followup = buildBriefFollowupPanel(rows, top.length, usesStories);
  if (followup) {
    briefPicksListEl.appendChild(followup);
  }
  if (animate) document.dispatchEvent(new CustomEvent("aiRadar:briefRendered"));
}

function rankedClustersForItems(items) {
  const rows = [...items]
    .map((item, index) => ({
      item,
      index,
      score: scorePercent(item) || Math.round(itemPriorityScore(item)),
    }))
    .filter((row) => row.item && (row.score > 0 || row.item.title))
    .sort((a, b) => itemPriorityScore(b.item) - itemPriorityScore(a.item) || timelineMs(b.item) - timelineMs(a.item));

  return clusterBriefEvents(rows).sort((a, b) => {
    const byHeadlineScore = headlineClusterScore(b) - headlineClusterScore(a);
    if (byHeadlineScore !== 0) return byHeadlineScore;
    return timelineMs(b.item) - timelineMs(a.item) || a.index - b.index;
  });
}

function headlineClusterScore(cluster) {
  const base = itemPriorityScore(cluster.item);
  const sourceBoost = Math.min(18, Math.max(0, cluster.sourceCount - 1) * 9);
  return Math.min(100, Math.round(base + sourceBoost));
}

function pickTopHeadlineClusters(clusters, limit = 3) {
  return [...clusters]
    .sort((a, b) => headlineClusterScore(b) - headlineClusterScore(a) || timelineMs(b.item) - timelineMs(a.item) || a.index - b.index)
    .slice(0, limit)
    .map((cluster) => ({ ...cluster, score: headlineClusterScore(cluster) }));
}

function itemTagLabels(item, row = null) {
  const tags = [];
  const sections = itemSections(item);
  const onModelsTab = state.activeSection === "models" && sections.has("models");
  // feature/badge-system-audit-0721: sectionBadgeLabel() echoes the active
  // tab's own name (總覽/模型/產品/開發者/產業/研究/資安). For 開發者/研究/
  // 資安 that string is identical to the content tag pushed below for the
  // same section, so Array.from(new Set(...)) already collapses the repeat.
  // 模型 is the one section whose tab label ("模型") and content tag
  // ("模型發布") use different wording, so the Set dedup can't catch it -
  // skip the tab echo here instead of renaming "模型發布" (still used
  // elsewhere as its own, more specific "release" label).
  if (state.activeSection !== "hot" && !onModelsTab) tags.push(sectionBadgeLabel(state.activeSection));
  if (sections.has("security")) tags.push("資安");
  if (row && rowSourceCount(row) > 1) tags.push("多方報導");
  if (item.source_policy ? item.source_policy.source_tier === "official" : item.site_id === "official_ai") tags.push("官方");
  if (sections.has("models")) tags.push("模型");
  if (sections.has("devtools")) tags.push("開發者");
  if (sections.has("research")) tags.push("研究");
  return Array.from(new Set(tags)).slice(0, 3);
}

function itemSourceRefs(item, row = null) {
  const refs = [];
  const seen = new Set();
  const add = (label, tone, title = "") => {
    const clean = String(label || "").trim();
    if (!clean) return;
    const key = `${tone}:${clean}`;
    if (seen.has(key)) return;
    seen.add(key);
    refs.push({ label: clean, tone, ...(title ? { title } : {}) });
  };

  const addItem = (sourceItem) => {
    const kind = sourceKind(readerSiteId(sourceItem));
    add(sourceDisplayName(sourceItem) || kind.label, kind.tone,
      sourceItem.publisher?.status === "reported" ? "發布者資訊由 Google News 提供" : "");
  };
  if (Array.isArray(row?.rows) && row.rows.some((entry) => entry.item?.publisher?.schema_version === 1)) {
    row.rows.forEach((entry) => addItem(entry.item || {}));
  } else if (row && Array.isArray(row.sourceSignals) && row.sourceSignals.length) {
    row.sourceSignals.forEach((signal) => add(signal, sourceSignalTone(signal)));
  } else if (row && Array.isArray(row.rows) && row.rows.length) {
    row.rows.forEach((entry) => {
      const sourceItem = entry.item || {};
      const kind = sourceKind(readerSiteId(sourceItem));
      add(sourceDisplayName(sourceItem) || kind.label, kind.tone);
    });
  } else {
    addItem(item);
  }

  return refs.length ? refs : [{ label: "來源", tone: "default" }];
}

function rowSourceCount(row) {
  if (row.story) return storySourceCount(row.story);
  return storySourceCount({ sources: Array.isArray(row.rows) ? row.rows.map((entry) => entry.item) : [row.item] });
}

function storyNewsSummaryText(story) {
  return String(story?.news_summary || "").trim();
}

function newsSummaryText(row) {
  return storyNewsSummaryText(row?.story);
}

function topStorySummary(row) {
  const generated = newsSummaryText(row);
  const sourceLabel = row?.item?.reader_summary_kind === "publisher_lead"
    ? row.item.summary_zh ? "來源首段譯文" : "來源首段" : "來源摘要";
  return generated ? { label: "AI 摘要", text: generated }
    : { label: sourceLabel, text: itemSummaryText(row?.item, 400) };
}

function buildTopStoryCard(row, rank) {
  const item = row.item;
  // A lead needs a real generated summary or cross-source corroboration. Never
  // create empty space with legacy template copy for a single-source item.
  const generatedSummary = newsSummaryText(row);
  const displaySummary = topStorySummary(row);
  const hasCompanionSources = rowSourceCount(row) > 1;
  const isLead = rank === 1 && (Boolean(generatedSummary) || hasCompanionSources);
  const link = document.createElement("a");
  link.className = `top-story-card ${isLead ? "lead" : "secondary"}`;
  if (row.story?.brief_event_id) link.dataset.briefEventId = row.story.brief_event_id;
  link.href = item.url || "#";
  link.target = "_blank";
  link.rel = "noopener noreferrer";

  const rankEl = document.createElement("span");
  rankEl.className = "top-rank";
  rankEl.textContent = `#${rank}`;

  const meta = document.createElement("div");
  meta.className = "intel-meta";
  const time = document.createElement("time");
  // Brief stories keep their timeline on the story object rather than repeating
  // it on primary_item. Fall back to that aggregate time so Top 3 never shows
  // "時間未知" when the story itself has a verified latest/earliest timestamp.
  const storyTimeline = row.story?.latest_at || row.story?.earliest_at || "";
  const eventTime = row.story?.brief_event_id ? formatStoryTime(row.story) : null;
  if (eventTime) {
    time.textContent = `${eventTime.rangeLabel} ${eventTime.reportedDay ? "" : fmtTime(eventTime.latest)}`.trim();
  } else {
    const articleTime = timelineIso(item);
    time.textContent = articleTime ? fmtArticleTime(item, articleTime) : fmtTime(storyTimeline);
  }
  const primarySource = itemSourceRefs(item, row)[0];
  const sourceCount = document.createElement("span");
  sourceCount.className = "source-count";
  const publisherCount = rowSourceCount(row);
  sourceCount.textContent = publisherCount ? `${fmtNumber(publisherCount)} 個發布者`
    : storySourceCountLabel(row.story || { sources: (row.rows || [{ item }]).map((entry) => entry.item) });
  meta.append(rankEl, sourceChip(primarySource.label, primarySource.tone, "source-chip intel-source", primarySource.title), sourceCount, time);
  appendSignalLabels(meta, row.story);

  const title = document.createElement("div");
  title.className = "top-story-title";
  title.textContent = itemTitleText(item);

  const originalTitle = itemOriginalTitleText(item);
  const original = document.createElement("div");
  original.className = "top-story-original";
  original.hidden = !originalTitle;
  original.textContent = originalTitle;

  const tags = buildIntelTagRow(item, row);

  const originalAction = document.createElement("span");
  originalAction.className = "original-action";
  originalAction.textContent = "檢視原文 ↗";

  link.append(meta, title, original);
  if (displaySummary.text) {
    const why = document.createElement("div");
    why.className = "top-story-why";
    const whyLabel = document.createElement("span");
    whyLabel.textContent = displaySummary.label;
    const whyText = document.createElement("p");
    whyText.textContent = displaySummary.text;
    why.append(whyLabel, whyText);
    link.appendChild(why);
  }
  link.append(tags, originalAction);
  return link;
}

function appendSignalLabels(parent, story) {
  if (!["core", "supplement"].includes(story?.selection_class)) return;
  const labels = [story.selection_class === "core" ? "核心事件" : "產業動態"];
  if (story.selection_tier === "fallback") labels.unshift("候補");
  if (story.disclosure_flags?.includes("provider_claim")) labels.push("廠商宣稱");
  if (story.disclosure_flags?.includes("unreleased")) labels.push("未發布");
  labels.forEach((label) => {
    const chip = document.createElement("span");
    chip.className = "signal-qualifier";
    chip.textContent = label;
    parent.appendChild(chip);
  });
}

function buildIntelCard(item, rank) {
  const card = document.createElement("article");
  card.className = "intel-card";

  const meta = document.createElement("div");
  meta.className = "intel-card-meta";
  const rankEl = document.createElement("span");
  rankEl.className = "intel-card-rank";
  rankEl.textContent = `#${rank}`;
  const time = document.createElement("time");
  time.textContent = fmtArticleTime(item, timelineIso(item));
  const score = scorePercent(item);
  const scoreEl = document.createElement("strong");
  scoreEl.className = `intel-score ${scoreTone(score)}`;
  scoreEl.textContent = score ? `AI 相關度 ${score}分` : "AI 相關度待評估";
  meta.append(rankEl, time, scoreEl);

  const title = document.createElement("a");
  title.className = "intel-title";
  title.href = item.url || "#";
  title.target = "_blank";
  title.rel = "noopener noreferrer";
  title.textContent = itemTitleText(item);

  const reason = document.createElement("p");
  reason.className = "intel-reason";
  reason.textContent = reasonText(item);

  const tags = document.createElement("div");
  tags.className = "intel-tags";
  itemTagLabels(item).forEach((label) => {
    tags.appendChild(itemTagChip(label));
  });

  const sources = document.createElement("div");
  sources.className = "intel-card-sources";
  const refs = itemSourceRefs(item);
  const count = document.createElement("strong");
  count.textContent = `${fmtNumber(refs.length)} 類來源`;
  sources.appendChild(count);
  refs.slice(0, 3).forEach((ref) => {
    sources.appendChild(sourceChip(ref.label, ref.tone, "source-chip"));
  });

  card.append(meta, title, reason, tags, sources);
  return card;
}

function feedSummaryText(item) {
  const editorialSummary = itemSummaryText(item);
  if (editorialSummary) return item.reader_summary_kind === "publisher_lead"
    ? `來源首段${item.summary_zh ? "譯文" : ""}：${editorialSummary}` : `來源摘要：${editorialSummary}`;
  const signals = Array.isArray(item.ai_signals) ? item.ai_signals.filter(Boolean).slice(0, 2) : [];
  if (signals.length) return `相關線索：${signals.join(" / ")}。`;
  const reason = reasonText(item);
  if (reason && !reason.startsWith("來源與標題")) return reason.replace(/^命中方向：/, "相關線索：");
  return `${labelText(item)} · AI 相關度 ${scorePercent(item) || "待評估"}。`;
}

function isCopyableNewsItemId(item) {
  return /^[a-f0-9]{40}$/i.test(String(item?.id || "").trim());
}

function buildCopyNewsUrlPayload(item) {
  const url = String(item?.url || "").trim();
  if (!url) return "";
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return "";
  } catch {
    return "";
  }
  return `URL＝${url}`;
}

function fallbackCopyText(text) {
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  const copied = document.execCommand("copy");
  textarea.remove();
  if (!copied) throw new Error("copy command failed");
}

async function copyTextToClipboard(text) {
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      return;
    } catch (_error) {
      // Some browsers expose Clipboard API but deny it at runtime. Fall back
      // to the older copy command so the button still works on those clients.
    }
  }
  fallbackCopyText(text);
}

function buildCopyNewsUrlButton(item) {
  const copyPayload = buildCopyNewsUrlPayload(item);
  if (!copyPayload) return null;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "copy-id-btn";
  button.textContent = "複製原文連結";
  button.setAttribute("aria-label", `複製「${itemTitleText(item)}」的原文連結`);
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      await copyTextToClipboard(copyPayload);
      button.textContent = "已複製";
      button.classList.add("copied");
    } catch (_error) {
      button.textContent = "複製失敗";
      button.classList.add("copy-failed");
    }
    window.setTimeout(() => {
      button.textContent = "複製原文連結";
      button.classList.remove("copied", "copy-failed");
      button.disabled = false;
    }, 1600);
  });
  return button;
}

function buildOfficialMaterialButton(item) {
  if (!officialMaterialDialog?.showModal || !state.officialMaterial.get(item?.id)?.length) return null;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "official-material-button";
  button.textContent = "官方材料";
  button.setAttribute("aria-label", `查看「${itemTitleText(item)}」的官方材料`);
  button.setAttribute("aria-haspopup", "dialog");
  button.addEventListener("click", () => {
    const entries = AiRadarGovernance.readOfficialMaterial(state).get(item.id);
    if (!entries?.length || officialMaterialDialog.open) return;
    officialMaterialDialog.dataset.articleId = item.id;
    officialMaterialDialog.dataset.returnHeading = button.closest("#briefPicksWrap") ? "topStoriesTitle" : "listTitle";
    officialMaterialDialog.querySelector("h2").textContent = itemTitleText(item);
    const original = officialMaterialDialog.querySelector(".original-link");
    original.href = item.url;
    const list = officialMaterialDialog.querySelector("ul");
    list.replaceChildren(...entries.map(entry => {
      const row = document.createElement("li");
      const link = document.createElement("a");
      link.href = entry.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = `${entry.label} ↗`;
      const detail = document.createElement("p");
      detail.textContent = entry.detail;
      row.append(link, detail);
      return row;
    }));
    officialMaterialDialog.showModal();
  });
  return button;
}

function buildSourceSummaryDetails(item) {
  if (!item?.summary_zh) return null;
  const displayed = itemSummaryText(item, Infinity);
  const original = itemSummaryText({ ...item, summary_zh: "" }, Infinity);
  if (!displayed || !original || displayed === original) return null;
  const details = document.createElement("details");
  details.className = "source-summary-original";
  const label = document.createElement("summary");
  label.textContent = "來源原文摘要";
  const text = document.createElement("p");
  text.textContent = original;
  details.append(label, text);
  return details;
}

function withReaderDetails(link, item, showSourceSummary) {
  const button = buildOfficialMaterialButton(item);
  const summary = showSourceSummary ? buildSourceSummaryDetails(item) : null;
  if (!button && !summary) return link;
  const group = document.createElement("div");
  group.className = "event-with-material";
  group.append(link);
  if (summary) group.append(summary);
  if (button) group.append(button);
  return group;
}

function renderItemNode(item, context = {}) {
  const node = itemTpl.content.firstElementChild.cloneNode(true);
  const metaRow = node.querySelector(".meta-row");
  const siteEl = node.querySelector(".site");
  const displaySource = generalReaderSource(item).publisher;
  siteEl.textContent = displaySource;
  if (context.source && context.source === displaySource) {
    siteEl.hidden = true;
  }
  const kind = item.source_policy?.admission_status === "unreviewed" ? READER_SOURCE_LEVELS.other
    : generalReaderSource(item).level === "other"
    ? sourceKind(readerSiteId(item))
    : READER_SOURCE_LEVELS[generalReaderSource(item).level];
  const categoryEl = node.querySelector(".category");
  categoryEl.textContent = item.source_policy?.policy_id === "publisher-governance-v1"
    && item.source_policy.admission_status === "unreviewed" ? "未審來源" : kind.label;
  categoryEl.classList.add(`kind-${kind.tone}`);
  const score = scorePercent(item);
  const tagEl = document.createElement("span");
  tagEl.className = `ai-tag tone-${itemLabelTone(item)}`;
  tagEl.textContent = `${labelText(item)} · AI 相關度 ${score ? `${score}分` : "待評估"}`;
  categoryEl.insertAdjacentElement("afterend", tagEl);

  const sourceEl = node.querySelector(".source");
  const sourceLabel = item.publisher?.schema_version === 1 ? sourceDisplayName(item) : sourceSignal(item);
  setSourceBadge(sourceEl, sourceLabel, sourceSignalTone(sourceLabel),
    item.publisher?.status === "reported" ? "發布者資訊由 Google News 提供" : displaySource ? `發布者： ${displaySource}` : "");
  if (context.source && context.source === displaySource) {
    sourceEl.hidden = true;
  }

  const primaryLabel = labelText(item);
  const eventBadges = businessEventBadges(item.business_events);
  const eventLabels = new Set(eventBadges.map((badge) => badge.label));
  const suppressedLabels = new Set();
  Object.entries(BUSINESS_EVENT_LABELS).forEach(([code, badge]) => {
    if (eventLabels.has(badge.label)) {
      (TAG_SYNONYM_SUPPRESS[code] || []).forEach((label) => suppressedLabels.add(label));
    }
  });
  eventBadges.forEach((badge) => metaRow.insertBefore(businessEventChip(badge), sourceEl));
  itemTagLabels(item)
    .filter((label) => label !== primaryLabel && label !== kind.label
      && !eventLabels.has(label) && !suppressedLabels.has(label))
    .slice(0, 3)
    .forEach((label) => {
      metaRow.insertBefore(itemTagChip(label), sourceEl);
    });

  node.querySelector(".time").textContent = fmtArticleTime(item);
  const originalLink = document.createElement("a");
  originalLink.className = "original-link";
  originalLink.href = item.url || "#";
  originalLink.target = "_blank";
  originalLink.rel = "noopener noreferrer";
  originalLink.textContent = "檢視原文 ↗";
  const copyUrlButton = buildCopyNewsUrlButton(item);
  const cardActions = node.querySelector(".card-actions");
  cardActions.appendChild(originalLink);
  const awsAnnouncementUrl = item.aws_announcement_url;
  if (typeof awsAnnouncementUrl === "string"
    && /^https:\/\/aws\.amazon\.com\/about-aws\/whats-new\/\d{4}\/(?:0[1-9]|1[0-2])\/[a-z0-9][a-z0-9-]*\/$/.test(awsAnnouncementUrl)) {
    const evidenceLink = document.createElement("a");
    evidenceLink.className = "original-link";
    evidenceLink.href = awsAnnouncementUrl;
    evidenceLink.target = "_blank";
    evidenceLink.rel = "noopener noreferrer";
    evidenceLink.textContent = "AWS 官方公告 ↗";
    cardActions.appendChild(evidenceLink);
  }
  const officialMaterialButton = buildOfficialMaterialButton(item);
  if (officialMaterialButton) cardActions.appendChild(officialMaterialButton);
  if (copyUrlButton) cardActions.appendChild(copyUrlButton);

  const titleEl = node.querySelector(".title");
  const displayTitle = itemTitleText(item);
  const originalTitle = itemOriginalTitleText(item);
  titleEl.textContent = "";
  if (originalTitle) {
    const primary = document.createElement("span");
    primary.textContent = displayTitle;
    const sub = document.createElement("span");
    sub.className = "title-sub";
    sub.textContent = originalTitle;
    titleEl.appendChild(primary);
    titleEl.appendChild(sub);
  } else {
    titleEl.textContent = displayTitle;
  }
  titleEl.href = item.url;
  const summaryEl = node.querySelector(".news-summary");
  if (summaryEl) {
    summaryEl.textContent = feedSummaryText(item);
    const original = item.summary_zh ? buildSourceSummaryDetails(item) : null;
    if (original) summaryEl.appendChild(original);
  }
  return node;
}

const SOURCE_ITEM_INITIAL_LIMIT = 3;
const SITE_GROUP_INITIAL_LIMIT = 4;
const SITE_GROUP_LOAD_STEP = 4;
const SITE_SOURCE_GROUP_INITIAL_LIMIT = 4;
const SITE_SOURCE_GROUP_LOAD_STEP = 4;
const SOURCE_GROUP_INITIAL_LIMIT = 8;
const SOURCE_GROUP_LOAD_STEP = 8;
const BRIEF_HOT_LIMIT = 10;
const BRIEF_TIMELINE_LIMIT = 20;

function buildSourceGroupNode(source, items, rawCount = items.length) {
  const section = document.createElement("section");
  section.className = "source-group";
  const header = document.createElement("header");
  header.className = "source-group-head";
  const title = document.createElement("h3");
  title.textContent = source;
  const count = document.createElement("span");
  count.className = "group-summary";
  count.textContent = subgroupSummary(items, rawCount);
  count.title = "優先閱讀分取此發布者前三篇新聞的平均值。";
  const listEl = document.createElement("div");
  listEl.className = "source-group-list";
  header.append(title, count);
  section.append(header, listEl);

  let expanded = false;
  if (items.length > SOURCE_ITEM_INITIAL_LIMIT) {
    const moreBtn = document.createElement("button");
    moreBtn.type = "button";
    moreBtn.className = "group-more-btn";
    const renderItems = () => {
      listEl.innerHTML = "";
      const visibleItems = expanded ? items : items.slice(0, SOURCE_ITEM_INITIAL_LIMIT);
      visibleItems.forEach((item) => listEl.appendChild(renderItemNode(item, { source })));
      moreBtn.textContent = expanded
        ? `收起，僅看前 ${SOURCE_ITEM_INITIAL_LIMIT} 篇`
        : `展開剩餘 ${fmtNumber(items.length - SOURCE_ITEM_INITIAL_LIMIT)} 篇`;
    };
    moreBtn.addEventListener("click", () => {
      expanded = !expanded;
      renderItems();
    });
    renderItems();
    section.append(moreBtn);
  } else {
    items.forEach((item) => listEl.appendChild(renderItemNode(item, { source })));
  }
  return section;
}

function displayDedupeKey(item) {
  const title = normalizedEventText(itemTitleText(item));
  // Short social-post titles such as "AI小狗" still identify the same visible
  // post within one creator subgroup; URL query strings often only carry a
  // rotating access token and must not defeat that deduplication.
  if (title) return `title:${title}`;
  try {
    const url = new URL(item.url || "");
    return `url:${url.origin}${url.pathname}`;
  } catch {
    return `url:${item.url || item.id || "untitled"}`;
  }
}

function dedupeSubgroupItems(items) {
  const seen = new Set();
  return sortItemsForList(items).filter((item) => {
    const key = displayDedupeKey(item);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function subgroupSortValue(items) {
  if (!items.length) return 0;
  const leading = [...items]
    .sort((a, b) => itemPriorityScore(b) - itemPriorityScore(a))
    .slice(0, 3);
  return Math.round(leading.reduce((sum, item) => sum + itemPriorityScore(item), 0) / leading.length);
}

function subgroupSummary(items, rawCount = items.length) {
  const count = `${fmtNumber(items.length)} 篇`;
  const merged = rawCount - items.length;
  const ranking = `優先閱讀分 ${subgroupSortValue(items)}`;
  const mergedLabel = merged > 0 ? `已合併 ${fmtNumber(merged)} 篇重複新聞` : "";
  return [count, ranking, mergedLabel].filter(Boolean).join(" · ");
}

function sourceGroupEntries(items) {
  const groupMap = new Map();
  items.forEach((item) => {
    const key = generalReaderSource(item).publisher || "未知來源";
    if (!groupMap.has(key)) {
      groupMap.set(key, []);
    }
    groupMap.get(key).push(item);
  });

  return Array.from(groupMap.entries())
    .map(([source, rawItems]) => ({
      source,
      rawCount: rawItems.length,
      items: dedupeSubgroupItems(rawItems),
    }))
    .filter((group) => group.items.length)
    .sort((a, b) => {
      const byScore = subgroupSortValue(b.items) - subgroupSortValue(a.items);
      if (byScore !== 0) return byScore;
      const byCount = b.items.length - a.items.length;
      if (byCount !== 0) return byCount;
      return a.source.localeCompare(b.source, "zh-TW");
    });
}

// Mobile-safe async rendering: avoid blocking the main thread on large lists.
// We chunk site-groups and yield between each chunk so the browser can paint
// and respond to touch events while the list is being built.
let _renderListToken = 0;

function buildSiteGroupNode(site) {
  const siteSection = document.createElement("section");
  siteSection.className = "site-group";
  const header = document.createElement("header");
  header.className = "site-group-head";
  const title = document.createElement("h3");
  title.textContent = site.siteName;
  const count = document.createElement("span");
  count.className = "group-summary";
  count.textContent = subgroupSummary(site.items, site.rawCount);
  count.title = "優先閱讀分取此來源類型前三篇新聞的平均值。";
  const siteListEl = document.createElement("div");
  siteListEl.className = "site-group-list";
  header.append(title, count);
  siteSection.append(header, siteListEl);

  const sourceGroups = site.sourceGroups;
  let expanded = false;
  let moreBtn = null;
  const renderSourceGroups = () => {
    siteListEl.innerHTML = "";
    if (moreBtn) moreBtn.remove();
    const visibleGroups = expanded
      ? sourceGroups
      : sourceGroups.slice(0, SITE_SOURCE_GROUP_INITIAL_LIMIT);
    const frag = document.createDocumentFragment();
    visibleGroups.forEach((group) => {
      frag.appendChild(buildSourceGroupNode(group.source, group.items, group.rawCount));
    });
    siteListEl.appendChild(frag);
    if (sourceGroups.length > SITE_SOURCE_GROUP_INITIAL_LIMIT) {
      const hiddenCount = sourceGroups.length - SITE_SOURCE_GROUP_INITIAL_LIMIT;
      moreBtn = addLoadMoreButton(
        siteSection,
        expanded
          ? `收起，僅看前 ${SITE_SOURCE_GROUP_INITIAL_LIMIT} 個發布者`
          : `展開其餘 ${fmtNumber(hiddenCount)} 個發布者`,
        () => {
          expanded = !expanded;
          renderSourceGroups();
        },
      );
    }
  };
  renderSourceGroups();
  return siteSection;
}

function renderLoadingNotice(label, count) {
  const loading = document.createElement("div");
  loading.className = "list-loading";
  loading.textContent = `正在整理 ${label} · ${fmtNumber(count)} 篇`;
  newsListEl.appendChild(loading);
}

function currentFilterLabel(filtered) {
  if (state.siteFilter) {
    const stat = currentSiteStats().find((s) => s.site_id === state.siteFilter);
    return `${listTitleText()} · ${stat?.site_name || state.siteFilter}`;
  }
  return listTitleText();
}

function groupedSites(items) {
  const siteMap = new Map();
  items.forEach((item) => {
    const siteId = generalReaderSource(item).level;
    if (!siteMap.has(siteId)) {
      siteMap.set(siteId, { siteName: READER_SOURCE_LEVELS[siteId].label, rawItems: [] });
    }
    siteMap.get(siteId).rawItems.push(item);
  });

  return Array.from(siteMap.entries())
    .map(([siteId, site]) => {
      const sourceGroups = sourceGroupEntries(site.rawItems);
      return [siteId, {
        siteName: site.siteName,
        rawCount: site.rawItems.length,
        sourceGroups,
        items: sourceGroups.flatMap((group) => group.items),
      }];
    })
    .filter(([, site]) => site.items.length)
    .sort((a, b) => READER_SOURCE_LEVELS[a[0]].rank - READER_SOURCE_LEVELS[b[0]].rank);
}

function displayItemCount(items) {
  return groupedSites(items).reduce((sum, [, group]) => sum + group.items.length, 0);
}

function showAllAi() {
  state.mode = "ai";
  rerenderCurrentView();
  listTitleEl?.scrollIntoView({ block: "start", behavior: "smooth" });
}

function addLoadMoreButton(parent, label, onClick) {
  const moreBtn = document.createElement("button");
  moreBtn.type = "button";
  moreBtn.className = "list-more-btn";
  moreBtn.textContent = label;
  moreBtn.addEventListener("click", onClick);
  parent.appendChild(moreBtn);
  return moreBtn;
}

function renderSiteGroups(items) {
  const groups = groupedSites(items);
  const visibleGroups = state.siteGroupsExpanded
    ? groups
    : groups.slice(0, SITE_GROUP_INITIAL_LIMIT);
  visibleGroups.forEach(([, site]) => {
    newsListEl.appendChild(buildSiteGroupNode(site));
  });

  if (groups.length > SITE_GROUP_INITIAL_LIMIT) {
    const hiddenCount = groups.length - SITE_GROUP_INITIAL_LIMIT;
    addLoadMoreButton(
      newsListEl,
      state.siteGroupsExpanded
        ? `收起，僅看前 ${SITE_GROUP_INITIAL_LIMIT} 類來源`
        : `展開其餘 ${fmtNumber(hiddenCount)} 類來源`,
      () => {
        state.siteGroupsExpanded = !state.siteGroupsExpanded;
        renderList();
      },
    );
  }
  document.dispatchEvent(new CustomEvent("aiRadar:listRendered"));
}

function renderList() {
  document.dispatchEvent(new CustomEvent("aiRadar:listWillRender"));
  renderModeSwitch();
  newsListEl.innerHTML = "";
  const token = ++_renderListToken;

  if (state.mode === "all" && (!state.allDataLoaded || state.allModeError)) {
    const notice = document.createElement("div");
    notice.className = "empty";
    notice.textContent = state.allModeError || "正在載入全部收錄內容...";
    newsListEl.appendChild(notice);
    return;
  }

  const filtered = getFilteredItems();
  resultCountEl.textContent = `${fmtNumber(displayItemCount(filtered))} 篇`;
  renderSectionSummary(filtered);
  renderClearFiltersButton();

  if (!filtered.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    const title = document.createElement("h3");
    title.textContent = "沒有符合條件的內容";
    const message = document.createElement("p");
    message.textContent = "可以換個關鍵字，或清除目前篩選。";
    empty.append(title, message);
    if (activeAdjustmentCount()) {
      const reset = document.createElement("button");
      reset.type = "button";
      reset.className = "empty-reset-btn";
      reset.textContent = "清除篩選";
      reset.addEventListener("click", clearAllFilters);
      empty.appendChild(reset);
    }
    newsListEl.appendChild(empty);
    return;
  }

  renderLoadingNotice(currentFilterLabel(filtered), filtered.length);
  requestAnimationFrame(() => {
    if (token !== _renderListToken) return;   // stale render, abort
    const sorted = sortItemsForList(filtered);
    newsListEl.innerHTML = "";
    renderSiteGroups(sorted);
  });
}

function rerenderCurrentView({ resetExpansion = true } = {}) {
  if (resetExpansion) {
    state.briefExpanded = false;
    state.siteGroupsExpanded = false;
  }
  renderSectionTabs();
  renderModeSwitch();
  renderSiteFilters();
  renderBriefPicks();
  renderList();
}

function renderMetric(label, value, tone = "", options = {}) {
  const interactive = typeof options.onClick === "function";
  const node = document.createElement(interactive ? "button" : "div");
  node.className = `health-metric ${interactive ? "health-metric-button" : ""} ${tone}`.trim();
  if (interactive) {
    node.type = "button";
    node.title = options.title || "檢視詳情";
    node.setAttribute("aria-expanded", String(Boolean(options.expanded)));
    node.addEventListener("click", options.onClick);
  }
  const labelEl = document.createElement("span");
  labelEl.className = "health-label";
  labelEl.textContent = label;
  const valueEl = document.createElement("strong");
  valueEl.textContent = value;
  node.append(labelEl, valueEl);
  return node;
}


function renderIssueList(title, items) {
  const wrap = document.createElement("div");
  wrap.className = "health-issue";
  const titleEl = document.createElement("div");
  titleEl.className = "health-issue-title";
  titleEl.textContent = title;
  const list = document.createElement("ul");
  items.slice(0, 6).forEach((item) => {
    const li = document.createElement("li");
    li.textContent = typeof item === "string" ? item : JSON.stringify(item);
    list.appendChild(li);
  });
  if (items.length > 6) {
    const li = document.createElement("li");
    li.textContent = `另有 ${fmtNumber(items.length - 6)} 項`;
    list.appendChild(li);
  }
  wrap.append(titleEl, list);
  return wrap;
}

function renderSourceHealthSummaryNode(status, errorMessage = "") {
  const node = document.createElement("div");
  node.className = "source-health-summary";
  if (!status) {
    node.classList.add(errorMessage ? "bad" : "warn");
    node.innerHTML = `<strong>${errorMessage ? "來源狀態異常" : "來源狀態未生成"}</strong><span>${errorMessage || "正在取得來源狀態"}</span>`;
    return node;
  }
  const sites = Array.isArray(status.sites) ? status.sites : [];
  const okSites = Number(status.successful_sites || 0);
  const failed = failedSourceCount(status);
  const failedGroups = Array.isArray(status.failed_sites) ? status.failed_sites.length : 0;
  const failedSubscriptions = Array.isArray(status.rss_opml?.failed_feeds) ? status.rss_opml.failed_feeds.length : 0;
  const fetched = Number(status.fetched_raw_items || state.totalRaw || status.items_before_topic_filter || 0);
  node.classList.toggle("warn", failed > 0);
  node.innerHTML = `<strong>${fmtNumber(okSites)}/${fmtNumber(sites.length)} 個抓取來源正常</strong><span>本輪讀取 ${fmtNumber(fetched)} 筆原始條目 · 抓取來源失敗 ${fmtNumber(failedGroups)} 個 · RSS 訂閱失敗 ${fmtNumber(failedSubscriptions)} 個</span>`;
  return node;
}

function renderSourceStatusTable(status) {
  if (!sourceStatusTableEl) return;
  sourceStatusTableEl.innerHTML = "";
  if (!status || !Array.isArray(status.sites) || !status.sites.length) return;

  const rows = status.sites
    .map((site) => {
      const ai = aiSiteStat(site.site_id);
      const aiCount = Number(ai?.count || 0);
      const rawCount = Number(ai?.raw_count ?? site.item_count ?? 0);
      const scanned = Number(site.item_count || rawCount || 0);
      const ratioBase = rawCount || scanned;
      const ratio = ratioBase ? Math.round((aiCount / ratioBase) * 100) : 0;
      return { ...site, aiCount, rawCount: ratioBase, ratio };
    })
    .sort((a, b) => b.aiCount - a.aiCount || b.rawCount - a.rawCount || String(a.site_name).localeCompare(String(b.site_name), "zh-TW"))
    .slice(0, 12);

  const table = document.createElement("div");
  table.className = "source-table";
  const header = document.createElement("div");
  header.className = "source-table-row source-table-head";
  header.innerHTML = "<span>抓取來源</span><span>AI 新聞 / 讀取條目</span><span>AI 比例</span><span>狀態</span>";
  table.appendChild(header);
  rows.forEach((site) => {
    const row = document.createElement("div");
    row.className = "source-table-row";
    const statusText = site.ok ? "正常" : "異常";
    row.innerHTML = `
      <span>${site.site_name || site.site_id}</span>
      <span>${fmtNumber(site.aiCount)} / ${fmtNumber(site.rawCount)}</span>
      <span>${fmtNumber(site.ratio)}%</span>
      <span class="${site.ok ? "ok" : "bad"}">${statusText}</span>
    `;
    table.appendChild(row);
  });
  sourceStatusTableEl.appendChild(table);
}

function renderSourceHealth(errorMessage = "") {
  if (!sourceHealthEl) return;
  sourceHealthEl.innerHTML = "";
  if (sourceHealthDetailsEl) sourceHealthDetailsEl.innerHTML = "";
  if (sourceStatusTableEl) sourceStatusTableEl.innerHTML = "";

  const status = state.sourceStatus;
  if (!status) {
    sourceHealthEl.appendChild(renderSourceHealthSummaryNode(null, errorMessage));
    renderClearFiltersButton();
    setStats();
    return;
  }

  const sites = Array.isArray(status.sites) ? status.sites : [];
  const failedSites = Array.isArray(status.failed_sites) ? status.failed_sites : [];
  const zeroSites = Array.isArray(status.zero_item_sites) ? status.zero_item_sites : [];
  const rss = status.rss_opml || {};
  const failedFeeds = Array.isArray(rss.failed_feeds) ? rss.failed_feeds : [];
  const skippedFeeds = Array.isArray(rss.skipped_feeds) ? rss.skipped_feeds : [];
  const replacedFeeds = Array.isArray(rss.replaced_feeds) ? rss.replaced_feeds : [];
  const metricGrid = document.createElement("div");
  metricGrid.className = "health-grid";
  metricGrid.append(
    renderMetric("抓取來源", `${fmtNumber(status.successful_sites || 0)}/${fmtNumber(sites.length)}`, failedSites.length ? "warn" : "ok"),
    renderMetric("RSS 訂閱", rss.enabled ? `${fmtNumber(rss.ok_feeds || 0)}/${fmtNumber(rss.effective_feed_total || 0)}` : "未啟用"),
    renderMetric("失敗抓取來源／RSS 訂閱", `${fmtNumber(failedSites.length)}／${fmtNumber(failedFeeds.length)}`, failedSites.length || failedFeeds.length ? "bad" : "ok"),
    renderMetric("替換/跳過", `${fmtNumber(replacedFeeds.length)}/${fmtNumber(skippedFeeds.length)}`)
  );
  sourceHealthEl.appendChild(renderSourceHealthSummaryNode(status, errorMessage));
  const detailTarget = sourceHealthDetailsEl || sourceHealthEl;
  detailTarget.appendChild(metricGrid);
  const issues = document.createElement("div");
  issues.className = "health-issues";
  if (failedSites.length) issues.appendChild(renderIssueList("失敗抓取來源", failedSites));
  if (zeroSites.length) issues.appendChild(renderIssueList("零結果抓取來源", zeroSites));
  if (failedFeeds.length) issues.appendChild(renderIssueList("失敗 RSS", failedFeeds));
  if (skippedFeeds.length) {
    issues.appendChild(renderIssueList("跳過 RSS", skippedFeeds.map((item) => `${item.feed_url} · ${item.reason || "skipped"}`)));
  }

  if (issues.childElementCount) {
    detailTarget.appendChild(issues);
  } else {
    const ok = document.createElement("div");
    ok.className = "health-ok";
    ok.textContent = "詳細來源狀態正常";
    detailTarget.appendChild(ok);
  }
  renderSourceStatusTable(status);
  renderClearFiltersButton();
  setStats();
}

function buildCompactSignalLink(signal) {
  const link = document.createElement("a");
  link.className = "compact-signal-link";
  link.href = signal.evidence_url || signal.source_url || "#";
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  const title = signal.title || "未命名異動";
  link.textContent = signal.category === "model_release"
    ? `${signal.verification_label || "媒體報導"} · ${sourceDisplayName(signal)} · ${title}` : title;
  return link;
}

function renderCompactSignalGroup(wrap, list, meta, signals, emptyMeta, sortMode = "latest") {
  if (!wrap || !list || !meta) return;
  list.innerHTML = "";
  list.className = "sensor-grid compact-signal-list";
  const ordered = [...signals].sort((a, b) => {
    if (sortMode === "importance") {
      const importance = Number(a.importance_rank || 9) - Number(b.importance_rank || 9);
      if (importance) return importance;
    }
    return Date.parse(b.detected_at || b.effective_at || 0) - Date.parse(a.detected_at || a.effective_at || 0);
  });
  wrap.hidden = ordered.length === 0;
  if (!ordered.length) {
    meta.textContent = emptyMeta;
    return;
  }
  ordered.forEach((signal) => list.appendChild(buildCompactSignalLink(signal)));
  meta.textContent = `${fmtNumber(ordered.length)} 則`;
}

function priceSignalExpiresAt(signal) {
  if (signal?.category !== "price") return NaN;
  // Prices still display at exactly 24 hours.
  return Date.parse(signal.detected_at) + MARKET_SIGNAL_WINDOW_MS + 1;
}

function openRouterMarketItem(signal, now) {
  const observed = Date.parse(signal?.observed_at);
  const confirmed = Date.parse(signal?.confirmed_at);
  const name = typeof signal?.model_name === "string" ? signal.model_name.trim() : "";
  if (!name || !(observed <= confirmed && confirmed <= now && now < observed + MARKET_SIGNAL_WINDOW_MS)) return null;

  const isoDay = /^\d{4}-\d{2}-\d{2}$/;
  const oldDate = typeof signal.old_value === "string" && isoDay.test(signal.old_value) ? signal.old_value : null;
  const newDate = typeof signal.new_value === "string" && isoDay.test(signal.new_value) ? signal.new_value : null;
  const labels = {
    MODEL_ADDED: "上架",
    MODEL_REMOVED: "移出目錄",
    EXPIRATION_ADDED: newDate && `預定到期 ${newDate}`,
    EXPIRATION_CHANGED: oldDate && newDate && `預定到期改為 ${newDate}（原 ${oldDate}）`,
    EXPIRATION_REMOVED: oldDate && `撤回預定到期（原 ${oldDate}）`,
  };
  if (!Object.hasOwn(labels, signal.event_type) || !labels[signal.event_type]) return null;
  return { title: `${name} · ${labels[signal.event_type]}`, detected_at: signal.observed_at,
    evidence_url: "https://openrouter.ai/api/v1/models" };
}

function renderMarketSignals() {
  const now = Date.now();
  const signals = (Array.isArray(state.marketSignals) ? state.marketSignals : [])
    .filter((signal) => now < priceSignalExpiresAt(signal));
  const priceGroup = marketPriceGroupEl || marketSignalsWrapEl;
  renderCompactSignalGroup(
    priceGroup,
    marketSignalsListEl,
    marketSignalsMetaEl,
    signals,
    "目前沒有新的價格變更",
    "importance",
  );
  if (openRouterMarketGroupEl) {
    const lifecycle = (state.openRouterSignals || []).map(signal => openRouterMarketItem(signal, now)).filter(Boolean);
    renderCompactSignalGroup(openRouterMarketGroupEl, openRouterMarketListEl, openRouterMarketMetaEl,
      lifecycle, "目前沒有新的 OpenRouter 目錄異動");
    marketSignalsWrapEl.hidden = priceGroup.hidden && openRouterMarketGroupEl.hidden;
  }
}

function renderLlmRadar() {
  const events = typeof AiRadarGovernance === "undefined" || !AiRadarGovernance.readRadarEvents ? []
    : AiRadarGovernance.readRadarEvents(state.llmRadar, state.llmRadarGovernanceMeta, state);
  renderCompactSignalGroup(
    llmRadarWrapEl,
    llmRadarListEl,
    llmRadarMetaEl,
    events,
    "過去 24 小時沒有新的 LLM 發布",
    "latest",
  );
  if (events.length && llmRadarMetaEl) {
    llmRadarMetaEl.textContent = `過去 24 小時 ${fmtNumber(events.length)} 則模型發布`;
  }
}

function renderGovernedViews() {
  const oldMaterial = state.officialMaterial;
  const material = typeof AiRadarGovernance !== "undefined" && AiRadarGovernance.readOfficialMaterial
    ? AiRadarGovernance.readOfficialMaterial(state) : new Map();
  const sameEntries = (id, entries) => entries.length === material.get(id)?.length
    && entries.every((entry, i) => entry === material.get(id)[i]);
  const materialChanged = oldMaterial.size !== material.size || [...oldMaterial].some(([id, entries]) => !sameEntries(id, entries));
  state.officialMaterial = material;
  if (officialMaterialDialog?.open) {
    const id = officialMaterialDialog.dataset.articleId;
    if (!sameEntries(id, oldMaterial.get(id) || [])) officialMaterialDialog.close();
  }
  renderBriefPicks({ animate: false });
  renderLlmRadar();
  setStats();
  if (state.activeSection === "models" || materialChanged) renderList();
}

function refreshGovernedViews() {
  if (typeof AiRadarGovernance !== "undefined") AiRadarGovernance.update?.(state);
  renderGovernedViews();
  scheduleReaderRefresh();
}

const {
  loadNewsData, loadAllModeData, loadSourceStatusData, loadDailyBriefData,
  loadStoriesData, loadMarketSignalsData, loadLlmRadarData,
} = AiRadarLoader.createLoader({ state, onAllDataLoaded: refreshGovernedViews });

async function init() {
  let payload;
  try {
    payload = await loadNewsData();
  } catch (error) {
    const message = String(error?.message || error);
    updatedAtEl.textContent = "新聞資料載入失敗";
    newsListEl.innerHTML = `<div class="empty">${message}</div>`;
    renderCoverageStrip(message);
    document.dispatchEvent(new CustomEvent("aiRadar:ready"));
    return;
  }

  state.itemsAi = payload.items_ai || payload.items || [];
  state.modelReleases24h = payload.model_releases_24h || [];
  state.itemsAllRaw = payload.items_all_raw || payload.items_all || [];
  state.itemsAll = payload.items_all || [];
  state.statsAi = payload.site_stats || [];
  state.totalAi = payload.total_items || state.itemsAi.length;
  state.totalRaw = payload.total_items_raw || state.itemsAllRaw.length;
  state.totalAllMode = payload.total_items_all_mode || state.itemsAll.length;
  state.allDataUrl = payload.all_mode_data_url || state.allDataUrl;
  state.storiesDataUrl = payload.stories_data_url || state.storiesDataUrl;
  state.allDataLoaded = Boolean(payload.items_all || payload.items_all_raw);
  state.generatedAt = payload.generated_at;
  state.latestGovernanceMeta = payload.publisher_governance_meta || null;
  if (typeof AiRadarGovernance !== "undefined") AiRadarGovernance.update?.(state);

  setStats();
  renderStaleBanner();
  renderSectionTabs();
  renderModeSwitch();
  renderCoverageStrip();
  renderSiteFilters();
  renderBriefPicks();
  renderList();
  renderSourceHealth();
  renderMarketSignals();
  renderLlmRadar();
  updatedAtEl.textContent = fmtTime(state.generatedAt);
  scheduleReaderRefresh();

  document.dispatchEvent(new CustomEvent("aiRadar:ready"));

  // These requests only enrich the rendered news. Each settles independently;
  // a slow or failed auxiliary file never keeps the main list in loading state.
  void loadSourceStatusData().then((status) => {
    state.sourceStatus = status;
    state.sourceStatusError = null;
    setStats();
    renderSourceHealth();
    renderCoverageStrip();
  }, (error) => {
    const message = String(error?.message || error);
    state.sourceStatusError = message;
    setStats();
    renderSourceHealth(message);
    renderCoverageStrip(message);
  });
  void loadDailyBriefData().then((brief) => {
    state.dailyBrief = brief;
    refreshGovernedViews();
  }, () => {
    state.dailyBrief = null;
    refreshGovernedViews();
  });
  void loadStoriesData().then((stories) => {
    state.storiesMerged = stories;
    refreshGovernedViews();
  }, () => {
    state.storiesMerged = null;
    refreshGovernedViews();
  });
  void loadMarketSignalsData().then((signals) => {
    state.marketSignals = signals.signals || [];
    state.openRouterSignals = Array.isArray(signals.model_lifecycle_signals) ? signals.model_lifecycle_signals : [];
    state.marketSignalsGeneratedAt = signals.generated_at || null;
    renderMarketSignals();
    scheduleReaderRefresh();
  }, () => {
    state.marketSignals = [];
    state.openRouterSignals = [];
    renderMarketSignals();
    scheduleReaderRefresh();
  });
  void loadLlmRadarData().then((radar) => {
    state.llmRadar = radar.events || [];
    state.llmRadarGeneratedAt = radar.generated_at || null;
    state.llmRadarGovernanceMeta = radar.publisher_governance_meta || null;
    refreshGovernedViews();
  }, () => {
    state.llmRadar = [];
    state.llmRadarGovernanceMeta = null;
    refreshGovernedViews();
  });
}

searchInputEl.addEventListener("input", (e) => {
  state.query = e.target.value;
  renderBriefPicks();
  renderList();
});

if (clearFiltersBtnEl) {
  clearFiltersBtnEl.addEventListener("click", clearAllFilters);
}

siteSelectEl.addEventListener("change", (e) => {
  state.siteFilter = e.target.value;
  state.siteGroupsExpanded = false;
  renderSiteFilters();
  renderBriefPicks();
  renderList();
});

if (sectionSelectEl) {
  sectionSelectEl.addEventListener("change", (e) => {
    state.activeSection = e.target.value || "hot";
    rerenderCurrentView();
  });
}

if (sourceTypeSelectEl) {
  sourceTypeSelectEl.addEventListener("change", (e) => {
    state.sourceTypeFilter = e.target.value;
    state.siteFilter = "";
    rerenderCurrentView();
  });
}

if (signalLevelSelectEl) {
  signalLevelSelectEl.addEventListener("change", (e) => {
    state.signalLevelFilter = e.target.value;
    rerenderCurrentView();
  });
}

if (businessEventSelectEl) {
  businessEventSelectEl.addEventListener("change", (e) => {
    state.businessEventFilter = e.target.value;
    rerenderCurrentView();
  });
}

if (modeSelectedBtnEl) {
  modeSelectedBtnEl.addEventListener("click", () => {
    state.mode = "selected";
    rerenderCurrentView();
  });
}

modeAiBtnEl.addEventListener("click", () => {
  state.mode = "ai";
  rerenderCurrentView();
});

if (viewAllAiBtnEl) viewAllAiBtnEl.addEventListener("click", showAllAi);

modeAllBtnEl.addEventListener("click", async () => {
  const requestId = ++state.allModeRequestId;
  state.mode = "all";
  state.allModeError = null;
  if (!state.allDataLoaded) renderList();
  try {
    await loadAllModeData();
    if (state.mode !== "all" || requestId !== state.allModeRequestId) return;
    rerenderCurrentView({ resetExpansion: false });
  } catch (err) {
    if (state.mode !== "all" || requestId !== state.allModeRequestId) return;
    state.allModeError = state.allDataLoaded
      ? "資料已載入，請再按一次「全部收錄內容」以重新顯示。" : err.message;
    renderList();
  }
});

if (allDedupeToggleEl) {
  allDedupeToggleEl.addEventListener("change", (e) => {
    state.allDedup = Boolean(e.target.checked);
    rerenderCurrentView();
  });
}

if (briefHotBtnEl) {
  briefHotBtnEl.addEventListener("click", () => {
    state.briefView = "hot";
    state.briefExpanded = false;
    renderBriefPicks();
  });
}

if (briefTimelineBtnEl) {
  briefTimelineBtnEl.addEventListener("click", () => {
    state.briefView = "timeline";
    state.briefExpanded = false;
    renderBriefPicks();
  });
}

function renderAppVersion() {
  const el = document.getElementById("appVersionTag");
  if (!el) return;
  const src = APP_SCRIPT_EL ? APP_SCRIPT_EL.getAttribute("src") || "" : "";
  const match = src.match(/[?&]v=([^&]+)/);
  el.textContent = match ? `版本 ${decodeURIComponent(match[1])}` : "";
}

renderAppVersion();
officialMaterialDialog?.addEventListener("close", () => {
  // A list rebuild can remove the opener before the native dialog restores focus.
  if (!officialMaterialDialog.open && document.activeElement === document.body) {
    document.getElementById(officialMaterialDialog.dataset.returnHeading)?.focus();
  }
});
document.addEventListener?.("visibilitychange", refreshReaderTime);
globalThis.addEventListener?.("pageshow", (event) => {
  if (event.persisted) refreshReaderTime();
});
init();
