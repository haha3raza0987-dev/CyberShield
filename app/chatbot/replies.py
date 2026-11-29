"""Выбор готового ответа и оформление результата проверки."""
from .intents import INTENTS


def match_intent(msg):
    for it in INTENTS:
        if it["rx"].search(msg):
            return it
    return None


def intent_text(it, tj):
    txt = it["tj"] if (tj and it.get("tj")) else it["ru"]
    return txt() if callable(txt) else txt


def verdict_text(res):
    ent = res["entities"]
    if res["level"] == "safe" and not res["urls"] and (ent["phones"] or ent["cards"]):
        what = ent["phones"][0] if ent["phones"] else ent["cards"][0]
        return ("ℹ️ **%s не найден в базе жалоб Худжанда.**\nЭто не значит, что он безопасен: мошенники часто меняют номера.\n\n"
                "**Что делать:**\n• не называйте коды из SMS, PIN и данные карты;\n"
                "• если вас просят перевести деньги — сначала перезвоните человеку или в банк по официальному номеру;\n"
                "• если это был мошенник — сообщите, и другие жители будут предупреждены.") % what
    icon = {"safe": "🟢", "warn": "🟡", "danger": "🔴"}[res["level"]]
    title = {"safe": "Скорее безопасно", "warn": "Подозрительно", "danger": "Опасно — вероятно, мошенничество"}[res["level"]]
    lines = ["%s **%s** — %d из 100" % (icon, title, res["score"])]
    if res["reasons"]:
        lines += ["", "**Почему:**"] + ["• " + r["title"] for r in res["reasons"][:5]]
    lines += ["", "**Что делать:**"] + ["• " + a for a in res["advice"][:3]]
    if res["level"] == "safe":
        lines += ["", "ℹ️ Это автоматическая оценка, а не гарантия. Если есть сомнения — проверьте через официальный номер."]
    return "\n".join(lines)
