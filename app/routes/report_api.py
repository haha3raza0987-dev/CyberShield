"""API народной базы жалоб."""
import hashlib
import re
import time

from flask import Blueprint, jsonify, request

from ..config import CARD_SALT
from ..data.complaints import CATEGORIES, normalize_report
from ..database import db
from ..security import rate_ok

bp = Blueprint("report_api", __name__)


@bp.post("/api/report")
def api_report():
    if not rate_ok("report", 5, 600):
        return jsonify({"error": "Слишком много жалоб подряд. Попробуйте позже."}), 429
    d = request.get_json(silent=True) or {}
    kind = d.get("kind")
    norm = normalize_report(kind, d.get("value", ""))
    if not norm:
        return jsonify({"error": "Проверьте значение: сайт, номер из 9 цифр или корректная карта "
                                 "(официальные сайты добавлять нельзя)"}), 400
    cat = d.get("category") if d.get("category") in CATEGORIES else "Другое"
    comment = re.sub(r"[<>]", "", str(d.get("comment", "")))[:200]
    key, display = norm
    ip_hash = hashlib.sha256((CARD_SALT + "ip" + (request.remote_addr or "")).encode()).hexdigest()[:16]
    with db() as c:
        dup = c.execute("SELECT 1 FROM reports WHERE kind=? AND key=? AND ip=?", (kind, key, ip_hash)).fetchone()
        if not dup:  # повторная жалоба с того же IP не увеличивает счётчик
            c.execute("INSERT INTO reports(ts,kind,key,display,category,comment,ip) VALUES(?,?,?,?,?,?,?)",
                      (int(time.time()), kind, key, display, cat, comment, ip_hash))
        n = c.execute("SELECT COUNT(*) FROM reports WHERE kind=? AND key=? AND status!='rejected'",
                      (kind, key)).fetchone()[0]
    return jsonify({"ok": True, "count": n, "display": display})


@bp.get("/api/reports/public")
def api_reports_public():
    with db() as c:
        rows = c.execute(
            "SELECT kind, display, MIN(category) category, COUNT(*) n, "
            "MAX(status='confirmed') conf FROM reports WHERE status!='rejected' "
            "GROUP BY kind, key ORDER BY MAX(ts) DESC LIMIT 15").fetchall()
    return jsonify([dict(r) for r in rows])
