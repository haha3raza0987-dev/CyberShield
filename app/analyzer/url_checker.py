"""Анализ одной ссылки: подделки доменов, опасные зоны, сокращатели и т.д."""
import re
from urllib.parse import urlparse

from .rules import ALL_OFFICIAL, DANGER_EXT, OFFICIAL, RISKY_TLDS, SHORTENERS
from .utils import lev


def analyze_url(raw):
    """Возвращает (оценка, [(код, текст, вес)], хост)."""
    raw = raw.strip().rstrip(".,;:!?)»\"'")
    explicit_http = raw.lower().startswith("http://")
    url = raw if re.match(r"^https?://", raw, re.I) else "http://" + raw
    try:
        p = urlparse(url)
        host = (p.hostname or "").lower()
    except ValueError:
        return 60, [("bad_url", "Некорректная ссылка", 60)], ""
    if not host:
        return 0, [], ""
    if host.startswith("www."):
        host_n = host[4:]
    else:
        host_n = host
    labels = host_n.split(".")
    reg = ".".join(labels[-2:]) if len(labels) >= 2 else host_n
    tld = labels[-1]
    reasons = []

    def add(code, title, w):
        reasons.append((code, title, w))

    if reg in ALL_OFFICIAL and len(labels) <= 3:
        if explicit_http:
            add("no_https", "Соединение без шифрования (http)", 10)
        return sum(w for _, _, w in reasons), reasons, host_n

    if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host_n):
        add("ip_host", "Вместо домена используется IP-адрес", 45)
    if host_n.startswith("xn--") or ".xn--" in host_n:
        add("punycode", "Домен с похожими символами (punycode) — возможна подмена букв", 40)
    non_ascii = [ch for ch in host_n if ord(ch) > 127]
    if non_ascii and re.search(r"[a-z]", host_n):
        add("mixed_script", "В домене смешаны кириллица и латиница — подмена букв", 45)
    if url.count("/") >= 2 and "@" in url.split("/")[2]:
        add("at_sign", "Символ @ в ссылке скрывает настоящий адрес", 40)
    if explicit_http:
        add("no_https", "Соединение без шифрования (http)", 12)
    if reg in SHORTENERS:
        add("shortener", "Сокращённая ссылка скрывает реальный сайт", 25)
    if tld in RISKY_TLDS:
        add("risky_tld", "Подозрительная доменная зона .%s" % tld, 20)
    if len(labels) >= 5:
        add("subdomains", "Слишком много поддоменов", 20)
    if len(url) > 90:
        add("long_url", "Очень длинная ссылка", 10)
    if host_n.count("-") >= 3:
        add("hyphens", "Много дефисов в домене", 15)
    if len(labels) >= 2 and re.search(r"\d", labels[-2]) and re.search(r"[a-z]", labels[-2]):
        add("digits_mix", "Цифры внутри названия домена (0 вместо o, 1 вместо l)", 15)
    if re.search(r"(login|verify|secure|account|update|confirm|wallet|bonus|prize|signin)", url.lower()):
        add("kw_path", "В ссылке слова вроде login / verify / bonus", 15)
    if (p.path or "").lower().endswith(DANGER_EXT):
        add("download", "Ссылка скачивает программу (.apk / .exe) — возможен вирус", 45)
    if re.search(r"[?&](url|redirect|goto|next|link)=https?", url.lower()):
        add("redirect", "Ссылка перенаправляет на другой сайт", 20)

    parts = set(re.split(r"[.\-]", host_n))
    for brand, doms in OFFICIAL.items():
        # короткие бренды (alif, humo, tcell) — только как отдельное слово в домене,
        # длинные — ещё и как часть слова (paypalsecure.com)
        hit = brand in parts or (len(brand) >= 6 and brand in host_n)
        if hit and reg not in doms:
            add("brand_fake", "Название «%s» в чужом домене — возможна подделка" % brand, 40)
            break
    for od in ALL_OFFICIAL:
        if reg != od and len(od) >= 6 and 0 < lev(reg, od) <= 2:
            add("typosquat", "Домен почти копирует «%s»" % od, 45)
            break
    return sum(w for _, _, w in reasons), reasons, host_n
