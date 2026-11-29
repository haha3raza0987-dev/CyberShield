"""Категории жалоб и приведение введённого значения к единому виду."""
import re
from urllib.parse import urlparse

from ..analyzer.rules import ALL_OFFICIAL
from ..analyzer.utils import card_key, fmt_phone, luhn, mask_card

CATEGORIES = ["Фишинг-сайт", "Мошеннический звонок или SMS", "Фальшивый магазин",
              "Финансовая пирамида", "Выманивание кода или карты", "Другое"]


def normalize_report(kind, value):
    value = (value or "").strip()
    if kind == "domain":
        v = value.lower()
        if not re.match(r"^https?://", v):
            v = "http://" + v
        try:
            host = (urlparse(v).hostname or "").lower()
        except ValueError:
            return None
        host = host[4:] if host.startswith("www.") else host
        reg = ".".join(host.split(".")[-2:])
        if reg in ALL_OFFICIAL or not re.fullmatch(r"[\w\-.]+\.[\w\-]{2,}", host):
            return None
        return host, host
    if kind == "phone":
        d = re.sub(r"\D", "", value)
        if len(d) == 12 and d.startswith("992"):
            d = d[3:]
        return (d, fmt_phone(d)) if len(d) == 9 else None
    if kind == "card":
        d = re.sub(r"\D", "", value)
        return (card_key(d), mask_card(d)) if 13 <= len(d) <= 19 and luhn(d) else None
    return None
