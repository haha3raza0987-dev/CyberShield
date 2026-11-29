"""API админ-панели: вход, статистика, модерация, демо-данные, экспорт."""
import csv
import hmac
import io
import os
import random
import time

from flask import Blueprint, Response, jsonify, request, session

from ..analyzer.utils import fmt_phone
from ..backup import backup_db, list_backups
from ..chatbot.ai_client import ai_selftest, ai_status
from ..config import ADMIN_PASSWORD, ADMIN_PASSWORD_GENERATED, DEFAULT_PASSWORD
from ..database import db
from ..i18n import get_lang, t
from ..security import FAILS, login_locked, need_admin

bp = Blueprint("admin_api", __name__)


@bp.post("/api/login")
def api_login():
    if login_locked():
        return jsonify({"ok": False, "error": t("adm.srv.locked")}), 429
    d = request.get_json(silent=True) or {}
    pw = str(d.get("password", ""))
    if hmac.compare_digest(pw.encode(), ADMIN_PASSWORD.encode()):
        session.permanent = True   # вход живёт ADMIN_SESSION_HOURS часов, потом нужно войти снова
        session["admin"] = True
        FAILS.pop(request.remote_addr, None)
        print("[ADMIN] вход выполнен, IP", request.remote_addr)
        return jsonify({"ok": True})
    FAILS.setdefault(request.remote_addr, []).append(time.time())
    print("[ADMIN] НЕВЕРНЫЙ пароль, IP", request.remote_addr, "попытка", len(FAILS[request.remote_addr]))
    time.sleep(0.5)  # замедляем перебор
    return jsonify({"ok": False, "error": t("adm.srv.badpw")}), 401


@bp.post("/api/logout")
def api_logout():
    session.clear()
    return jsonify({"ok": True})


def security_status():
    weak = ADMIN_PASSWORD == DEFAULT_PASSWORD or len(ADMIN_PASSWORD) < 8
    if ADMIN_PASSWORD_GENERATED:
        pw = {"ok": True, "text": t("adm.srv.pwRandom")}
    elif weak:
        pw = {"ok": False, "text": t("adm.srv.pwWeak")}
    else:
        pw = {"ok": True, "text": t("adm.srv.pwOk")}
    ai = ai_status()
    if not ai["enabled"]:
        ai_line = {"ok": True, "text": t("adm.srv.aiLocal")}
    elif ai["last_error"]:
        ai_line = {"ok": False, "text": t("adm.srv.aiErr") % (ai["provider"], ai["model"], ai["last_error"][:110])}
    else:
        ago = "" if ai["last_ok_seconds_ago"] is None else t("adm.srv.aiAgo") % ai["last_ok_seconds_ago"]
        ai_line = {"ok": True, "text": t("adm.srv.aiOk") % (ai["provider"], ai["model"], ai["ok"], ai["fail"], ago)}
    return [
        pw,
        {"ok": bool(os.environ.get("SECRET_KEY")),
         "text": t("adm.srv.secretOk") if os.environ.get("SECRET_KEY")
         else t("adm.srv.secretGen")},
        {"ok": True, "text": t("adm.srv.rate")},
        {"ok": True, "text": t("adm.srv.headers")},
        {"ok": True, "text": t("adm.srv.cards")},
        {"ok": len(list_backups()) > 0, "text": t("adm.srv.backups") % len(list_backups())},
        ai_line,
    ]


@bp.post("/api/admin/backup")
def api_admin_backup():
    if need_admin():
        return jsonify({"error": "auth"}), 401
    path = backup_db()
    if not path:
        return jsonify({"error": t("adm.srv.nodb")}), 400
    return jsonify({"ok": True, "file": os.path.basename(path), "count": len(list_backups())})


@bp.post("/api/admin/ai-test")
def api_admin_ai_test():
    if need_admin():
        return jsonify({"error": "auth"}), 401
    ok, message = ai_selftest()
    return jsonify({"ok": ok, "message": message})


@bp.get("/api/stats")
def api_stats():
    if need_admin():
        return jsonify({"error": "auth"}), 401
    with db() as c:
        total = c.execute("SELECT COUNT(*) FROM checks").fetchone()[0]
        lv = {r["level"]: r["n"] for r in c.execute("SELECT level, COUNT(*) n FROM checks GROUP BY level")}
        top = {}
        for r in c.execute("SELECT reasons FROM checks WHERE reasons != ''"):
            for t in r["reasons"].split("|"):
                top[t] = top.get(t, 0) + 1
        top = sorted(top.items(), key=lambda x: -x[1])[:8]
        domains = c.execute(
            "SELECT domain, COUNT(*) n FROM checks WHERE level='danger' AND domain != '' "
            "GROUP BY domain ORDER BY n DESC LIMIT 8").fetchall()
        last = c.execute("SELECT ts,kind,score,level,domain FROM checks ORDER BY id DESC LIMIT 10").fetchall()
        days = c.execute(
            "SELECT strftime('%d.%m', ts, 'unixepoch', 'localtime') d, COUNT(*) n FROM checks "
            "GROUP BY d ORDER BY MIN(ts) DESC LIMIT 7").fetchall()
        players = c.execute("SELECT COUNT(*) FROM leaderboard").fetchone()[0]
        pending = c.execute("SELECT COUNT(*) FROM reports WHERE status='new'").fetchone()[0]
        reps = c.execute("SELECT id,ts,kind,display,category,comment,status FROM reports "
                         "ORDER BY (status='new') DESC, id DESC LIMIT 30").fetchall()
    return jsonify({"total": total, "levels": lv, "top_reasons": top,
                    "bad_domains": [dict(r) for r in domains], "last": [dict(r) for r in last],
                    "days": [dict(r) for r in days][::-1], "players": players,
                    "pending": pending, "reports": [dict(r) for r in reps],
                    "security": security_status()})


@bp.post("/api/admin/report")
def api_admin_report():
    if need_admin():
        return jsonify({"error": "auth"}), 401
    if not request.is_json:  # защита от CSRF: чужой сайт не может отправить JSON без CORS
        return jsonify({"error": "json only"}), 400
    d = request.get_json(silent=True) or {}
    try:
        rid = int(d.get("id"))
    except (TypeError, ValueError):
        return jsonify({"error": "bad id"}), 400
    action = d.get("action")
    with db() as c:
        if action == "confirm":
            c.execute("UPDATE reports SET status='confirmed' WHERE id=?", (rid,))
        elif action == "reject":
            c.execute("UPDATE reports SET status='rejected' WHERE id=?", (rid,))
        elif action == "delete":
            c.execute("DELETE FROM reports WHERE id=?", (rid,))
        else:
            return jsonify({"error": "bad action"}), 400
    return jsonify({"ok": True})


@bp.post("/api/admin/seed")
def api_admin_seed():
    """Демо-данные, чтобы панель выглядела живой при показе жюри."""
    if need_admin():
        return jsonify({"error": "auth"}), 401
    if not request.is_json:
        return jsonify({"error": "json only"}), 400
    reasons_pool = ["Давление срочностью", "Угроза блокировки аккаунта или карты",
                    "Подозрительная доменная зона .top", "Просьба назвать код, пароль или PIN",
                    "Обещание выигрыша или подарка", "Схема «родственник в беде»",
                    "Сокращённая ссылка скрывает реальный сайт", "Просьба перевести деньги"]
    bad_hosts = ["alif-bank-secure.top", "tcell-bonus.xyz", "kortimilli-verify.click",
                 "prize-tj.icu", "bit.ly"]
    now = int(time.time())
    with db() as c:
        for _ in range(70):
            lvl = random.choices(["danger", "warn", "safe"], [5, 3, 3])[0]
            score = {"danger": random.randint(55, 100), "warn": random.randint(25, 54),
                     "safe": random.randint(0, 20)}[lvl]
            dom = random.choice(bad_hosts) if lvl == "danger" else ""
            rs = "|".join(random.sample(reasons_pool, random.randint(1, 3))) if lvl != "safe" else ""
            c.execute("INSERT INTO checks(ts,kind,score,level,domain,reasons) VALUES(?,?,?,?,?,?)",
                      (now - random.randint(0, 6 * 86400), random.choice(["url", "text", "mixed"]),
                       score, lvl, dom, rs))
        for h in bad_hosts[:3]:
            c.execute("INSERT INTO reports(ts,kind,key,display,category,comment,status) VALUES(?,?,?,?,?,?,?)",
                      (now - random.randint(0, 86400), "domain", h, h, "Фишинг-сайт", "Демо-жалоба", "new"))
        c.execute("INSERT INTO reports(ts,kind,key,display,category,comment,status) VALUES(?,?,?,?,?,?,?)",
                  (now, "phone", "921234567", fmt_phone("921234567"), "Мошеннический звонок или SMS",
                   "Демо-жалоба", "new"))
        for nm, sc in [("Фарҳод", 10), ("Мадина", 9), ("Рустам", 8), ("Зарина", 7), ("Далер", 5)]:
            c.execute("INSERT INTO leaderboard(ts,name,score) VALUES(?,?,?)", (now, nm, sc))
    return jsonify({"ok": True})


@bp.post("/api/admin/reset")
def api_admin_reset():
    if need_admin():
        return jsonify({"error": "auth"}), 401
    backup_db()  # перед полной очисткой всегда делаем копию
    if not request.is_json or (request.get_json(silent=True) or {}).get("confirm") is not True:
        return jsonify({"error": "confirm required"}), 400
    with db() as c:
        for t in ("checks", "reports", "leaderboard"):
            c.execute("DELETE FROM " + t)
    return jsonify({"ok": True})


@bp.get("/admin/export.csv")
def export_csv():
    if need_admin():
        return Response("Нужен вход", 401)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["время", "тип", "оценка", "уровень", "домен", "причины"])
    with db() as c:
        for r in c.execute("SELECT * FROM checks ORDER BY id DESC"):
            w.writerow([time.strftime("%Y-%m-%d %H:%M", time.localtime(r["ts"])), r["kind"],
                        r["score"], r["level"], r["domain"], r["reasons"]])
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=checks.csv"})
