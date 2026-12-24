"""Native, same-product evidence shared by admission, scoring and selection."""
import re

# Keep patterns aligned with productEvidence in publisher-governance.js.
BLOCK = r"傳聞|否認|預計|尚未|即將|將於|未來|不再|無法|未開放|傳出|不支援|取消|停止|未推出|尚無|[?？…]|\.\.\.|\b(?:rumou?rs?|may|might|could|plans? to|will|not|never|denies|no longer|coming soon|reportedly)\b"
VERTICAL = r"^(?:The (?:new )?)?([A-Z][A-Za-z0-9.-]+ for [A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+){0,2}) (?:gets smarter with|adds support for|now supports|adds|gets new) "
FEATURE = r"\b(?:improved|expanded|adds?|new|enhanced) [a-z -]{1,45}(search|data|tools|analysis|screening|reports|workflows)\b"
MOBILE = r"([A-Za-z][A-Za-z0-9.-]+)\s*推出\s*([A-Za-z][A-Za-z0-9.-]+)\s*(?:手機版|行動版|原生行動應用)"
CONTROL = r"(?:可|能|透過手機)[^。；！？\n]{0,65}(?:核准|拒絕|審查|控制|指派)[^。；！？\n]{0,25}(?:指令|程式碼|變更|代理|任務)"
MODEL = r"(?:launches|releases|introduces) ([A-Za-z][A-Za-z0-9-]+) [A-Za-z]*[0-9]+(?:\.[0-9]+)+"
LIVE = r"^(?:The (?:smaller |new )?model|It) (?:takes|supports|accepts) [^.;!?\n]{1,80} (?:input|inputs) and is (?:rolling out now across|now available in) ([A-Za-z0-9-]+)(?:'s|’s) apps\b"
VERSION = r"推出\s*([A-Za-z][A-Za-z0-9-]+)\s*([0-9]+(?:\.[0-9]+)+)(?![0-9.])"
TERMS = r"(?:維持|沿用)(?:原有|既有)?定價|價格不變|免費開放|開放下載"


def evidence(title, summary, model_release=False):
    """Return a bounded rollout identity only where actual scope is explicit."""
    if not summary or re.search(BLOCK, title, re.I):
        return None
    # Later promised API/weight availability is never evidence of current access.
    live = re.search(MODEL, title, re.I) if model_release else None
    if live:
        clause = summary.split(",", 1)[0]
        match = re.search(LIVE, clause, re.I)
        if (match and match[1].lower() == live[1].lower()
                and not re.search(BLOCK, clause, re.I)):
            return "model"
    if re.search(BLOCK, summary, re.I):
        return None
    product = re.search(VERTICAL, title)
    if product:
        name = product[1]
        prefix = re.match(r"(?:Explore (?:the new )?)?" + re.escape(name) + r"(?: with [\w.-]+(?: [\w.-]+)?)?: ", summary)
        if prefix and len(set(re.findall(FEATURE, re.split(r"[.;\n]", summary[prefix.end():])[0].lower()))) >= 2:
            return "vertical"
    mobile = re.search(MOBILE, title)
    if mobile:
        vendor, name = mobile.groups()
        clause = re.split(r"[。；！？\n]", summary)[0]
        subject = re.escape(vendor) + r"(?![A-Za-z0-9.-]).{0,52}推出.{0,24}(?<![A-Za-z0-9.-])" + re.escape(name) + r"(?![A-Za-z0-9.-])"
        if (name not in ("Android", "iOS") and re.match(subject, clause)
                and "Android" in clause and "iOS" in clause
                and re.search(CONTROL, clause) and re.search(r"AI\s*代理", clause)):
            return "mobile:" + vendor.lower() + ":" + name.lower()
    version = re.search(VERSION, title) if model_release else None
    if version:
        name, number = version.groups()
        if re.search(r"推出\s*" + re.escape(name) + r"(?: [A-Za-z]+)?\s*" + re.escape(number)
                     + r"(?![0-9.])[^。；\n]{1,120}(?:能力|推理|視覺|程式設計)[^。；\n]{0,60}(?:" + TERMS + ")", summary):
            return "model"
    return None


# Keep the same current-setting boundary in publisher-governance.js.
_DATA_TITLE = re.compile(r"(?<![A-Za-z0-9])(?:AI|ChatGPT|Claude|Gemini)\s*(?:chats?|conversations?|assistant|agent|對話|聊天|助理|代理)", re.I)
_USE = re.compile(r"(?:ad system|targeted ads|personalized (?:[a-z]+ ){0,4}(?:ads|advertising)|ad targeting|advertising|廣告系統|個人化廣告|廣告投放|cross-service (?:sharing|personalization)|across (?:apps|services)|model training|跨服務(?:共享|分享|串接)|模型訓練)", re.I)
_FLOW = re.compile(r"(?:\b(?:feeds?|sends?|shares?|uses?|passes?|connects?)\b|提供|用於|傳送|分享|匯入|送入|串接)[^。；.!?\n]{0,90}(?:ad system|\bads\b|advertising|ad targeting|廣告|across (?:apps|services)|cross-service (?:sharing|personalization)|(?:train models|model training)|跨服務(?:共享|分享|串接)|模型訓練)", re.I)
_DEFAULT_ON = re.compile(r"(?:data sharing|sharing|personalization|model training) is (?:turned |switched )?(?:on|enabled) by default|(?:資料分享|資料共享|個人化設定|資料分享設定|模型訓練)(?:已|為)?預設(?:為)?(?:開啟|啟用|開放)", re.I)
_CONTROL_OFF = re.compile(r"(?:can|may) (?:turn (?:it|this|sharing) off|opt out|disable (?:it|sharing|this))|(?:可|能)(?:以|自行|手動|隨時|在設定中|選擇){0,3}(?:關閉|停用|退出)", re.I)
_UNCERTAIN = re.compile(r"(?:[?？…]|\.\.\.|尚未|否認|傳聞|計畫|預計|將於|即將|不能|不可|無法|取消|並未|不會|不再|未經|\b(?:will|would|could|might|never|not|denies|plans? to|no longer|reportedly|rumou?rs?|cannot|can['’]t|won['’]t|doesn['’]t|isn['’]t)\b)", re.I)


def privacy_change(title, summary):
    """Require a named AI service, concrete data use and a live, reversible default."""
    if not (_DATA_TITLE.search(title) and _USE.search(title)) or _UNCERTAIN.search(title):
        return False
    # Future ad delivery after the setting cannot supply present-tense evidence.
    clauses = re.split(r"[。！!\n]|[.](?=\s|$)", summary)
    for index, clause in enumerate(clauses):
        if not (_DEFAULT_ON.search(clause) and _CONTROL_OFF.search(clause)):
            continue
        context = " ".join(clauses[max(0, index - 1):index + 1])
        flow = clause if _FLOW.search(clause) else (clauses[index - 1] if index else "")
        if (_UNCERTAIN.search(context) or not _FLOW.search(flow)
                or not re.search(r"\b(?:chat[s]?|conversations?|preferences|data|history|messages?)\b|對話|偏好|資料|聊天", flow, re.I)):
            continue
        if flow != clause and not re.match(r"\s*(?:Data sharing|Sharing|Personalization|Model training|資料分享|資料共享|個人化設定|模型訓練)", clause, re.I):
            continue
        names = re.findall(r"(?<![A-Za-z0-9])[A-Z][A-Za-z0-9-]{2,}", title)
        if any(name not in {"The", "New", "How", "Why", "For", "Ads", "Your", "Chat", "Data"}
               and re.search(r"(?<![A-Za-z0-9])" + re.escape(name) + r"(?![A-Za-z0-9])", flow)
               for name in names):
            return True
    return False
