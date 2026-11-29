"""Анализ всего сообщения целиком: ссылки + текст + телефоны + карты."""
import re

from .live_check import live_check_many
from .reputation import reputation
from .rules import (ALL_OFFICIAL, CODE_RULE_TITLE, NEG_CODE_RE, NEGATED_RE, OTP_RE, SECRECY_RULE_TITLE,
                    TEXT_RULES, URL_RE)
from .url_checker import analyze_url
from .utils import card_key, fmt_phone, level_of, luhn, mask_card


def extract_numbers(text):
    """Ищет телефоны (+992) и номера карт (проверка Луна)."""
    phones, cards = [], []
    for m in re.finditer(r"\+?\d[\d\s\-()]{7,24}\d", text):
        d = re.sub(r"\D", "", m.group(0))
        if 13 <= len(d) <= 19 and luhn(d):
            if d not in cards:
                cards.append(d)
        elif len(d) == 12 and d.startswith("992"):
            if d[3:] not in phones:
                phones.append(d[3:])
        elif len(d) == 9:
            if d not in phones:
                phones.append(d)
    return phones[:3], cards[:3]


def analyze(text):
    text = (text or "").strip()[:3000]
    if not text:
        return None
    reasons, seen = [], set()

    def push(code, title, w):
        if code not in seen:
            seen.add(code)
            reasons.append({"code": code, "title": title, "weight": w})

    urls = []
    for m in URL_RE.finditer(text):
        u = m.group(0)
        if re.fullmatch(r"[\d.,]+", u):
            continue
        urls.append(u)
    urls = urls[:5]

    # живая проверка: сервер сам заходит на неофициальные сайты (DNS, ответ, страница, возраст домена)
    live = live_check_many(urls)

    url_score, domain, domains = 0, "", []
    for u in urls:
        s, rs, host = analyze_url(u)
        known = {code for code, _, _ in rs}
        for code, title, w in live.get(u, []):
            if code not in known:  # то же самое уже найдено разбором адреса: второй раз не считаем
                s += w
                rs.append((code, title, w))
        reg = ".".join(host.split(".")[-2:])
        if host and reg not in ALL_OFFICIAL:
            rep_w, rep_t = reputation("domain", [host, reg], "Сайт", "этот сайт")
            if rep_t:
                s += rep_w
                rs.append(("rep_domain", rep_t, rep_w))
        if host and host not in domains:
            domains.append(host)
        if s >= url_score:
            url_score, domain = s, host
        for code, title, w in rs:
            push(code, title, w)

    low = text.lower()
    low_no_negations = NEGATED_RE.sub(" ", low)  # «не сообщайте код» это предупреждение, а не просьба
    # короткое SMS «Ваш код: 4821» без ссылок: обычное уведомление банка или мессенджера
    is_otp_notice = bool(OTP_RE.search(low)) and not urls and len(text) < 200
    text_score = 0
    for idx, (pattern, w, title) in enumerate(TEXT_RULES):
        if title == SECRECY_RULE_TITLE and is_otp_notice:
            continue
        target = low_no_negations if title == CODE_RULE_TITLE else (
            NEG_CODE_RE.sub(" ", low) if title == SECRECY_RULE_TITLE else low)
        if re.search(pattern, target):
            push("t_%d" % idx, title, w)
            text_score += w

    phones, cards = extract_numbers(text)
    ent_score = 0
    for ph in phones:
        w, t = reputation("phone", [ph], "Номер " + fmt_phone(ph), "номер " + fmt_phone(ph))
        if t:
            push("rep_phone_" + ph, t, w)
            ent_score += w
    for cd in cards:
        ent_score += 15
        push("card_in_text", "В сообщении номер банковской карты — вас просят перевести деньги", 15)
        w, t = reputation("card", [card_key(cd)], "Карта " + mask_card(cd), "карту " + mask_card(cd))
        if t:
            push("rep_card_" + cd[-4:], t, w)
            ent_score += w

    combo = 15 if (urls and text_score >= 25) else 0
    if combo:
        push("combo", "Ссылка вместе с давлением в тексте — типичная схема обмана", combo)

    score = min(100, url_score + min(text_score, 70) + min(ent_score, 80) + combo)
    lvl = level_of(score)
    kind = "mixed" if (urls and (text_score or phones or cards)) else ("url" if urls else "text")
    reasons.sort(key=lambda r: -r["weight"])
    advice = {
        "safe": ["Признаков обмана не найдено, но это не гарантия безопасности.",
                 "Сомневаетесь? Зайдите на сайт организации вручную (через закладку или приложение) или позвоните по номеру с обратной стороны карты."],
        "warn": ["Не переходите по ссылке и не вводите данные, пока не проверите отправителя.",
                 "Позвоните в организацию по номеру с её официального сайта."],
        "danger": ["НЕ переходите по ссылке и не сообщайте коды из SMS, PIN и пароли.",
                   "Заблокируйте отправителя и сообщите в банк или оператору связи.",
                   "Если уже ввели данные — срочно смените пароль и позвоните в банк."],
    }[lvl]
    hint = None
    if domain and lvl != "safe":
        hint = {"kind": "domain", "value": domain}
    elif phones and lvl != "safe":
        hint = {"kind": "phone", "value": fmt_phone(phones[0])}
    breakdown = {"url": min(url_score, 100), "text": min(text_score, 70), "entities": min(ent_score, 80),
                 "combo": combo, "total": score}  # из чего сложилась оценка (для подробного отчёта)
    return {"score": score, "level": lvl, "kind": kind, "domain": domain, "breakdown": breakdown,
            "reasons": reasons, "advice": advice, "urls": urls, "hint": hint,
            "entities": {"domains": domains[:3], "phones": [fmt_phone(p) for p in phones],
                         "cards": [mask_card(c) for c in cards]}}
