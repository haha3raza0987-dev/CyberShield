"""QR-Shield: разбор содержимого QR-кода.

QR-код — это просто текст. Мошенники клеят свои наклейки поверх настоящих (парковки, самокаты,
меню, банкоматы) и присылают QR в письмах («quishing»). Здесь мы определяем ТИП содержимого
(ссылка, Wi-Fi, SMS, крипто-кошелёк, 2FA-ключ ...), добавляем QR-специфичные признаки и затем
пропускаем всё через обычный анализатор ссылок и текста.
"""
import re
from urllib.parse import unquote

from .message_checker import analyze
from .utils import level_of

MAX_QR_LEN = 3000

# Тексты на двух языках: (ru, tg)
R = {
    "js": (("QR открывает «ссылку»-скрипт (javascript:/data:) — это попытка выполнить код в браузере", 70),
           ("QR ба «пайванд»-скрипт (javascript:/data:) мебарад — кӯшиши иҷрои код дар браузер", 70)),
    "intent": (("QR запускает установку или действие в приложении (intent:/market:) — так ставят вирусы", 45),
               ("QR насб ё амалро дар барнома оғоз мекунад (intent:/market:) — вирусҳоро ҳамин тавр мегузоранд", 45)),
    "crypto": (("QR просит перевести криптовалюту — вернуть такой перевод невозможно", 45),
               ("QR интиқоли криптовалютаро талаб мекунад — баргардонидани чунин интиқол ғайриимкон аст", 45)),
    "pay": (("QR запускает платёж или перевод денег — проверьте сумму и получателя", 30),
            ("QR пардохт ё интиқоли пулро оғоз мекунад — маблағ ва қабулкунандаро санҷед", 30)),
    "otp": (("QR добавляет ключ двухфакторной защиты (otpauth://) — он даёт доступ к вашему аккаунту", 35),
            ("QR калиди ҳимояи дузинагӣ (otpauth://) илова мекунад — он ба ҳисоби шумо дастрасӣ медиҳад", 35)),
    "wifi_open": (("QR подключает к открытой Wi-Fi сети без пароля — трафик могут перехватить", 30),
                  ("QR ба шабакаи кушоди Wi-Fi бе рамз пайваст мекунад — трафикро ба даст даровардан мумкин аст", 30)),
    "wifi": (("QR подключает к Wi-Fi сети — убедитесь, что это сеть именно этого заведения", 20),
             ("QR ба шабакаи Wi-Fi пайваст мекунад — боварӣ ҳосил кунед, ки ин шабакаи худи ҳамин ҷост", 20)),
    "sms": (("QR отправляет SMS — возможна платная подписка или отправка кода мошенникам", 30),
            ("QR SMS мефиристад — обунаи пулакӣ ё фиристодани рамз ба қаллобон мумкин аст", 30)),
    "tel": (("QR набирает номер телефона — звонок на платный или мошеннический номер", 20),
            ("QR рақами телефонро мегирад — занг ба рақами пулакӣ ё қаллобона мумкин аст", 20)),
    "mail": (("QR создаёт письмо на чужой адрес", 10),
             ("QR ба суроғаи бегона мактуб эҷод мекунад", 10)),
    "long": (("QR содержит необычно длинный текст", 5),
             ("QR матни ғайриодатӣ дароз дорад", 5)),
}
TIPS = {
    "ru": ["Это QR-код: не сканируйте коды с наклеек, которые лежат поверх другого кода или выглядят наклеенными позже.",
           "Перед открытием ссылки из QR сверьте адрес сайта с тем, что ожидаете увидеть."],
    "tg": ["Ин QR-код аст: рамзҳоеро, ки болои рамзи дигар часпонда шудаанд ё баъдтар часпонда шуданашон намоён аст, скан накунед.",
           "Пеш аз кушодани пайванди QR суроғаи сайтро бо он чизе, ки интизоред, муқоиса кунед."],
}
KINDS = ("url", "wifi", "sms", "tel", "mail", "geo", "crypto", "pay", "otp", "vcard", "js", "intent", "text")


def classify(text):
    """Тип содержимого QR: url / wifi / sms / tel / mail / geo / crypto / pay / otp / vcard / js / intent / text."""
    low = text.strip().lower()
    if low.startswith(("javascript:", "data:", "vbscript:")):
        return "js"
    if low.startswith(("intent:", "market:", "android-app:")):
        return "intent"
    if low.startswith("wifi:"):
        return "wifi"
    if low.startswith(("smsto:", "sms:", "mms:", "mmsto:")):
        return "sms"
    if low.startswith("tel:"):
        return "tel"
    if low.startswith(("mailto:", "matmsg:")):
        return "mail"
    if low.startswith("geo:"):
        return "geo"
    if low.startswith("otpauth:"):
        return "otp"
    if re.match(r"(bitcoin|ethereum|litecoin|monero|tron|usdt|dogecoin|solana):", low):
        return "crypto"
    if low.startswith(("upi:", "paypal:", "pay:", "bank:", "payment:")):
        return "pay"
    if low.startswith(("begin:vcard", "mecard:", "begin:vevent")):
        return "vcard"
    if re.match(r"https?://", low) or re.match(r"(www\.)?[a-z0-9\-]+(\.[a-z0-9\-]+)+(/|$)", low):
        return "url"
    return "text"


def _wifi_open(text):
    m = re.search(r"T:([^;]*)", text, re.I)
    p = re.search(r"P:([^;]*)", text, re.I)
    enc = (m.group(1).strip().lower() if m else "")
    return enc in ("", "nopass") or not (p and p.group(1))


def _inner_text(kind, text):
    """Что дополнительно отдать обычному анализатору (тело SMS, адрес из ссылки и т.п.)."""
    if kind == "sms":
        body = re.search(r"(?:body=|:[^:]*:)(.*)$", text, re.S | re.I)
        return unquote(body.group(1)) if body else ""
    return ""


def analyze_qr(text, lang="ru"):
    """Полная оценка содержимого QR. Возвращает словарь как analyze() + поле qr."""
    text = (text or "").strip()[:MAX_QR_LEN]
    if not text:
        return None
    i = 1 if lang == "tg" else 0
    kind = classify(text)

    extra = []  # (код, заголовок, вес)

    def add(code):
        title, w = R[code][i]
        extra.append({"code": "qr_" + code, "title": title, "weight": w})

    if kind in ("js", "intent", "crypto", "pay", "otp", "sms", "tel", "mail"):
        add({"js": "js", "intent": "intent", "crypto": "crypto", "pay": "pay", "otp": "otp",
             "sms": "sms", "tel": "tel", "mail": "mail"}[kind])
    elif kind == "wifi":
        add("wifi_open" if _wifi_open(text) else "wifi")
    if len(text) > 500:
        add("long")

    # базовый анализ: ссылка/текст/номера. Для служебных схем разбираем только то, что внутри
    target = _inner_text(kind, text) or ("" if kind in ("wifi", "geo", "vcard", "otp", "js", "intent") else text)
    if kind == "url" and not re.match(r"https?://", text, re.I):
        target = "http://" + text
    base = analyze(target) if target.strip() else None
    if base is None:
        base = {"score": 0, "level": "safe", "kind": "text", "domain": "", "reasons": [], "advice": [], "urls": [],
                "hint": None, "breakdown": {"url": 0, "text": 0, "entities": 0, "combo": 0, "total": 0},
                "entities": {"domains": [], "phones": [], "cards": []}}

    extra_score = sum(e["weight"] for e in extra)
    score = min(100, base["score"] + extra_score)
    lvl = level_of(score)
    reasons = sorted(base["reasons"] + extra, key=lambda r: -r["weight"])

    advice = list(base["advice"])
    if lvl == "safe" and not advice:
        advice = (["Явных признаков обмана не найдено, но это не гарантия безопасности."] if lang == "ru"
                  else ["Нишонаҳои возеҳи фиреб ёфт нашуданд, аммо ин кафолати амният нест."])
    if lvl != "safe" and kind not in ("url", "text"):
        advice = (["Не подтверждайте действие, которое предлагает телефон после сканирования."] if lang == "ru"
                  else ["Амалеро, ки телефон пас аз скан пешниҳод мекунад, тасдиқ накунед."]) + advice
    advice = advice + TIPS[lang if lang in TIPS else "ru"]

    base.update({"score": score, "level": lvl, "kind": "qr", "reasons": reasons, "advice": advice,
                 "qr": {"type": kind, "content": text}})
    base["breakdown"]["qr"] = extra_score
    base["breakdown"]["total"] = score
    if lvl != "safe" and not base["hint"] and kind == "url" and base["domain"]:
        base["hint"] = {"kind": "domain", "value": base["domain"]}
    return base
