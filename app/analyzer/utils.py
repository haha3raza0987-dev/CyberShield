"""Мелкие вспомогательные функции анализатора."""
import hashlib

from ..config import CARD_SALT


def lev(a, b):
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def luhn(num):
    s, alt = 0, False
    for ch in reversed(num):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        s += d
        alt = not alt
    return s % 10 == 0


def card_key(d):
    return hashlib.sha256((CARD_SALT + d).encode()).hexdigest()


def mask_card(d):
    return d[:4] + " **** **** " + d[-4:]


def fmt_phone(d9):
    return "+992 %s %s %s %s" % (d9[:2], d9[2:5], d9[5:7], d9[7:])


def level_of(score):
    return "safe" if score < 25 else ("warn" if score < 55 else "danger")
