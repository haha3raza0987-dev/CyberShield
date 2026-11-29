"""Репутация: есть ли жалобы жителей на сайт / номер / карту."""
from ..database import db


def reputation(kind, keys, subject, acc):
    """Смотрит в народную базу: есть ли жалобы на сайт / номер / карту."""
    conf = total = 0
    with db() as c:
        for k in dict.fromkeys(keys):  # у домена без поддомена ключи совпадают: считаем один раз
            for r in c.execute(
                    "SELECT status, COUNT(*) n FROM reports WHERE kind=? AND key=? "
                    "AND status!='rejected' GROUP BY status", (kind, k)):
                total += r["n"]
                if r["status"] == "confirmed":
                    conf += r["n"]
    if not total:
        return 0, None
    if conf:
        return 70, "%s есть в базе мошенников Худжанда (подтверждено)" % subject
    # непроверенные жалобы весят меньше, чтобы базу нельзя было «отравить» спамом
    w = 40 if total >= 3 else (30 if total == 2 else 20)
    return w, "На %s жаловались жители (%d)" % (acc, total)
