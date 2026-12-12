"""Conservative native-text identity for a concrete AI product rollout.

Scope is a set of markets plus the channel, audience and stage. Evidence not
specific enough to establish the whole assertion stays in the article matcher.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import re
import unicodedata


NAME = r"(?:[A-Z][A-Za-z0-9_-]{1,30}(?:[ \t]+[A-Z][A-Za-z0-9_-]{1,30}){0,3}|「[一-鿿]{2,16}」)"
CJK_ACTION = r"(?:擴大(?:開放|提供|至|到)?|扩大(?:开放|提供|至|到)?|開放|开放|上線|上线|可用|已能註冊|已能注册)"
ENGLISH_ACTION = r"(?:comes to|is (?:now )?(?:generally )?available|rolls? out|opens? (?:its )?(?:public preview|registrations?)|launches? (?:in|on)|goes live)"
TITLE = re.compile(
    rf"(?<![A-Za-z0-9_-])(?P<name>{NAME})(?=\s*(?:在|於|于|[:：]|(?:正式|現在|现已|公開|公开|免費|免费)?{CJK_ACTION})|\s+{ENGLISH_ACTION}\b)"
)
ACTION = re.compile(rf"{CJK_ACTION}|\b{ENGLISH_ACTION}\b|\bmade available\b", re.I)
AI_ROLE = re.compile(r"\bAI[ -]*(?:assistant|agent|tool|service|model)\b|AI\s*(?:助理|助手|代理|工具|服務|服务|模型)|人工智慧|人工智能|常駐代理人")
CLAUSES = re.compile(r"[。；;！!？?\n]|\.(?=\s|$)")
ROLLOUT_SENTENCES = re.compile(r"[。；;？?\n]|\.(?=\s|$)")
UNSUPPORTED = re.compile(
    r"傳聞|据传|據傳|尚未|未開放|未开放|受邀|候補|候补|內部測試|内部测试|封閉|封闭|"
    r"重新開放|重新开放|重啟開放|將於|預計|预计|下(?:週|周|月)|"
    r"\b(?:rumou?r|may|might|could|would|if|denies|not (?:available|open)|never|"
    r"invite.only|closed (?:beta|preview)|waitlist|plans? to|will (?:open|launch|roll out)|next (?:week|month)|reopens?)\b", re.I)
HISTORICAL = re.compile(r"\b(?:previously|last year|years? ago|earlier rollout)\b|曾經|曾经|早前|去年|兩週前|两周前", re.I)
POSTPONED = re.compile(r"\b(?:cancel(?:l?ed|s)|postpon(?:ed|es)|delay(?:ed|s)|later date)\b|取消|暫緩|暂缓|延後|推遲|延迟|擱置", re.I)
FUTURE = re.compile(r"將陸續|将陆续|即將|即将|準備|准备|\b(?:will|upcoming|scheduled|planned|starting next)\b", re.I)
CONTEXT_SHIFT = re.compile(r"先前|早前|相比|相較|相较|不包括|排除|(?:不同於|不同于)|"
                           r"\b(?:unlike|following|previously|compared (?:to|with)|excluding|except)\b", re.I)
AMBIGUOUS_REGIONS = re.compile(r"等(?:國|国|市場|市场|地區|地区)|其他(?:國家|国家|地區|地区)|\b(?:among others|other (?:countries|markets)|and more|select markets)\b", re.I)

# Shared geographic and channel vocabulary, independent of the product.
# EU, EEA and Europe describe different populations; no containment inference.
REGIONS = {
    "eea": r"歐洲經濟區|欧洲经济区|European Economic Area|\bEEA\b",
    "eu": r"歐盟|欧盟|\bEuropean Union\b|\bEU\b",
    "europe": r"歐洲(?!經濟區)|欧洲(?!经济区)|\bEurope\b",
    "uk": r"英國|英国|\bUnited Kingdom\b|\bU\.?K\.?(?![A-Za-z])",
    "ch": r"瑞士|\bSwitzerland\b",
    "tw": r"台灣|臺灣|台湾|\bTaiwan\b",
    "jp": r"日本|\bJapan\b",
    "us": r"美國|美国|\bUnited States\b|\bU\.?S\.?(?![A-Za-z])",
    "ca": r"加拿大|\bCanada\b",
    "au": r"澳洲|澳大利亞|澳大利亚|\bAustralia\b",
    "kr": r"南韓|韓國|南韩|韩国|\bSouth Korea\b",
    "sg": r"新加坡|\bSingapore\b",
    "in": r"印度|\bIndia\b",
    "fr": r"法國|法国|\bFrance\b",
    "de": r"德國|德国|\bGermany\b",
}
CHANNELS = {
    "api": r"(?<![A-Za-z])API(?![A-Za-z])",
    "web": r"網頁版|网页版|網頁端|网页端|\b(?:web (?:app|version)|browser version|on the web)\b",
    "ios": r"\biOS\b",
    "android": r"\bAndroid\b",
    "desktop": r"桌面(?:版|應用|应用|[ \t]*App)|\bdesktop (?:app|client)\b",
    "mobile": r"手機(?:版|應用|应用|[ \t]*App)|手机(?:版|应用|[ \t]*App)|\bmobile app\b",
    "app": r"應用程式|应用程序|原生[ \t]*App|\b(?:native app|in the app|on the app)\b",
}
NAMED_CHANNEL = re.compile(r"\b(?:comes to|on|via|through|via the)\s+([A-Z][A-Za-z0-9_-]{2,30})(?![A-Za-z0-9_-])")
STAGES = {
    "preview": r"公開(?:預覽|测试|測試)|公开(?:预览|测试)|\bpublic (?:preview|beta)\b|\bopen beta\b",
    "ga": r"正式版|正式(?:開放|开放|上線|上线)|\bgenerally available\b|\bgeneral availability\b",
    "registration": r"註冊|注册|\bregister\b|\bregistrations?\b",
}
AUDIENCES = {
    "all": r"所有(?:用戶|用户|使用者|帳戶|账户)|\ball (?:users|accounts)\b",
    "free": r"免費(?:用戶|帳戶|方案)|免费(?:用户|账户|方案)|\bfree (?:users|accounts|tier)\b",
    "paid": r"付費(?:用戶|用户|帳戶|方案)|付费(?:用户|账户|方案)|\b(?:paid (?:users|accounts|plans)|subscribers)\b",
    "developers": r"開發者|开发者|\bdevelopers\b",
    "enterprise": r"企業(?:用戶|用戶群|帳戶)|企业(?:用户|账户)|\benterprise (?:users|accounts|customers)\b",
}
PLAN_NAME = r"[A-Z][A-Za-z0-9_-]{1,22}"
PLAN_SEPARATOR = r"(?:[,、，]|與|和|及|\band\b)"
PLAN_LIST = re.compile(
    rf"(?<![A-Za-z0-9_-])(?P<names>{PLAN_NAME}(?:\s*(?:{PLAN_SEPARATOR})\s*{PLAN_NAME}){{0,7}})"
    r"\s*(?:付費)?(?:方案|plans?\b)"
)
ANNOUNCEMENT = re.compile(
    rf"^\s*(?P<issuer>{NAME})\s*(?:(?:周|週)[一二三四五六日天]\s*)?"
    r"[（(]?\s*(?:(?P<month>[0-9]{1,2})\s*月\s*(?P<day>[0-9]{1,2})\s*日|(?P<iso>[0-9]{4}-[0-9]{2}-[0-9]{2}))\s*[）)]?\s*"
    r"(?:宣布|宣佈|宣告|公布|announced\b|confirmed\b)",
)
# One limited named announcement path, distinct from an asserted live stage.
GLOBAL = re.compile(r"全球|世界各地|\bworldwide\b|\bglobally\b", re.I)


@dataclass(frozen=True)
class Rollout:
    product: str
    markets: tuple[str, ...]
    channel: str
    audience: str
    stage: str
    announcement: str = ""
    plans: tuple[str, ...] = ()

    @property
    def scope(self):
        return (*("market:" + market for market in self.markets),
                "channel:" + self.channel, "audience:" + self.audience, "stage:" + self.stage,
                *("plan:" + name for name in self.plans))


def _parts(pattern, text):
    return tuple(sorted(name for name, rule in pattern.items() if re.search(rule, text, re.I)))


LIST_LINK = r"(?:[、/]|以及|或是|[和與与及]|(?<![A-Za-z])(?:and|or)(?![A-Za-z]))"
LIST_RIGHT = re.compile(rf"^\s*(?:{LIST_LINK}|,\s*(?=[A-Z][A-Za-z]{{2,}}|[一-鿿]{{2,12}}(?:市場|市场|地區|地区|用戶|用户)))")
LIST_LEFT = re.compile(rf"(?:{LIST_LINK}|[A-Z][a-z]{{2,}}\s*,)\s*$")


def _closed_list(rules, text):
    """Refuse to key a partial list when a neighboring member is unknown."""
    spans = sorted((m.start(), m.end(), name) for name, rule in rules.items()
                   for m in re.finditer(rule, text, re.I))
    if not spans:
        return ()
    names = {name for _, _, name in spans}
    # Ignore paired aliases like "歐洲經濟區 (European Economic Area)" as a
    # single member, while leaving parentheses that identify other places.
    for (_, b, name), (c, d, alias) in zip(spans, spans[1:]):
        closing = re.match(r"\s*\)", text[d:])
        if name == alias and re.fullmatch(r"\s*\(\s*", text[b:c]) and closing:
            end = d + closing.end()
            text = text[:b] + " " * (end - b) + text[end:]
    spans = sorted((m.start(), m.end()) for rule in rules.values() for m in re.finditer(rule, text, re.I))
    for index, (a, z) in enumerate(spans):
        left = text[spans[index - 1][1] if index else 0:a]
        right = text[z:spans[index + 1][0] if index + 1 < len(spans) else len(text)]
        if LIST_LEFT.search(left) and not (index and re.fullmatch(rf"\s*(?:{LIST_LINK}|,)\s*", left)):
            return ()
        if LIST_RIGHT.match(right) and not (index+1 < len(spans) and re.fullmatch(rf"\s*(?:{LIST_LINK}|,)\s*", right)):
            return ()
    return tuple(sorted(names))


def _name(value):
    return " ".join(value.strip("「」").casefold().split())


def _mentions(name, clause):
    return bool(re.search(r"(?<![A-Za-z0-9_-])" + re.escape(name) + r"(?![A-Za-z0-9_-])", clause, re.I))


def _markets(text, *, regional_announcement=False):
    if AMBIGUOUS_REGIONS.search(text):
        return ()
    places = _closed_list(REGIONS, text)
    if not places and _parts(REGIONS, text):
        return ()
    if regional_announcement:
        return places
    if not places and GLOBAL.search(text):
        return ("global",)
    return places if not GLOBAL.search(text) else ()


def _channels(text):
    channels = set(_closed_list(CHANNELS, text))
    if not channels and _parts(CHANNELS, text):
        return ("ambiguous", "unknown")
    channels.update("platform:" + _name(m[1]) for m in NAMED_CHANNEL.finditer(text)
                    if m[1].upper() != "API" and not _parts(REGIONS, m[1])
                    and m[1].lower() not in {"ios", "android", "app", "web"}
                    and not GLOBAL.fullmatch(m[1]))
    return tuple(sorted(channels))


def _stage(text):
    kinds = set(_parts(STAGES, text))
    if len(kinds - {"registration"}) > 1:
        return ""
    return next(iter(kinds - {"registration"}), "registration" if kinds else "available")


def _plans(text):
    found = {tuple(sorted({_name(v) for v in re.split(PLAN_SEPARATOR, m["names"])}))
             for m in PLAN_LIST.finditer(text)}
    return found.pop() if len(found) == 1 else ()


def _audience(text):
    audiences = _parts(AUDIENCES, text)
    if len(audiences) > 1:
        return ""
    return audiences[0] if audiences else "paid" if _plans(text) else "unspecified"


def _announcement(clause, name, year):
    announcement = ANNOUNCEMENT.match(clause)
    if not announcement or POSTPONED.search(clause):
        return None
    statement = clause[announcement.end():]
    words = name.split()
    action = ACTION.search(statement)
    if not action:
        return None
    subject = statement[:action.start()]
    same = _mentions(name, subject) or len(words) >= 2 and bool(re.match(
        r"^\s*[,，:：]?\s*" + re.escape(words[-1]) + r"(?![A-Za-z0-9_-])", subject, re.I))
    # A title-linked shorthand is accepted for the named issuer's one dated
    # regional rollout announcement. It never proves that access went live.
    if not same or not _markets(statement, regional_announcement=True):
        return None
    stage = _stage(statement)
    channels = _channels(statement)
    audience = _audience(statement)
    if stage != "available" or not audience or len(channels) > 1:
        return None
    stamp = announcement["iso"]
    try:
        day = date.fromisoformat(stamp) if stamp else date(year, int(announcement["month"]), int(announcement["day"]))
    except ValueError:
        return None
    return Rollout(_name(name), _markets(statement, regional_announcement=True), channels[0] if channels else "unspecified",
                   audience, "announced-rollout", _name(announcement["issuer"]) + ":" + day.isoformat(), _plans(statement))


def identify(title, summary, *, reported, dated_announcements=True, qualified_ai=False):
    """Return a key only if one rollout accounts for all applicable dimensions."""
    title, summary = (unicodedata.normalize("NFKC", str(value or ""))[:1600] for value in (title, summary))
    matches = {m["name"] for m in TITLE.finditer(title)}
    if len(matches) != 1 or not (qualified_ai or AI_ROLE.search(title + "\n" + summary)):
        return None
    name = next(iter(matches))
    if UNSUPPORTED.search(title) or HISTORICAL.search(title) or POSTPONED.search(title):
        return None
    if dated_announcements and not FUTURE.search(title) and _stage(title) == "available":
        declarations = {match for clause in ROLLOUT_SENTENCES.split(summary)
                        if (match := _announcement(clause.strip(), name, reported.year))}
        declarations = {m for m in declarations if m.announcement.rsplit(":", 1)[-1] <= reported.date().isoformat()}
        if len(declarations) == 1:
            return declarations.pop()
        if declarations:
            return None
    # Use one complete title-anchored assertion. A lead can fill in a missing
    # axis only if it explicitly repeats the same product and action.
    assertions = [title] + [c.strip() for c in CLAUSES.split(summary) if _mentions(name, c) and ACTION.search(c)]
    explicit = set()
    partial = []
    for assertion in assertions:
        if (UNSUPPORTED.search(assertion) or HISTORICAL.search(assertion) or FUTURE.search(assertion)
                or POSTPONED.search(assertion) or CONTEXT_SHIFT.search(assertion)):
            continue
        markets, channels = _markets(assertion), _channels(assertion)
        stage, audience = _stage(assertion), _audience(assertion)
        if not stage or not audience or len(channels) > 1:
            return None
        plans = _plans(assertion)
        partial.append((markets, channels, stage, audience, plans))
        if markets and channels:
            explicit.add(Rollout(_name(name), markets, channels[0], audience, stage, plans=plans))
    if len(explicit) != 1:
        return None
    match = explicit.pop()
    for markets, channels, stage, audience, plans in partial:
        if (markets and markets != match.markets or channels and channels != (match.channel,)
                or stage not in ("available", match.stage)
                or audience not in ("unspecified", match.audience) or plans and plans != match.plans):
            return None
    return match
