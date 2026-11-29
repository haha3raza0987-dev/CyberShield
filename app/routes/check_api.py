"""API проверки ссылок и сообщений."""
from flask import Blueprint, jsonify, request

from ..analyzer import analyze
from ..database import db, log_check
from ..security import rate_ok

bp = Blueprint("check_api", __name__)


@bp.post("/api/check")
def api_check():
    if not rate_ok("check", 30, 60):
        return jsonify({"error": "Слишком много запросов. Подождите минуту."}), 429
    data = request.get_json(silent=True) or {}
    res = analyze(data.get("text", ""))
    if not res:
        return jsonify({"error": "Введите ссылку или текст сообщения"}), 400
    log_check(res)
    return jsonify(res)


@bp.get("/api/public")
def api_public():
    with db() as c:
        total = c.execute("SELECT COUNT(*) FROM checks").fetchone()[0]
        bad = c.execute("SELECT COUNT(*) FROM checks WHERE level='danger'").fetchone()[0]
        rep = c.execute("SELECT COUNT(*) FROM reports WHERE status!='rejected'").fetchone()[0]
    return jsonify({"total": total, "danger": bad, "reports": rep})
