"""HTML-страницы сайта. Сами страницы лежат в папке app/templates/pages/."""
import time

from flask import Blueprint, Response, render_template

from ..data.complaints import CATEGORIES
from ..database import db
from ..i18n import get_lang, t

bp = Blueprint("pages", __name__)


def show(template, title_key, active, **context):
    """Показывает страницу: template — файл, title_key — ключ перевода, active — пункт меню."""
    return render_template(
        "pages/" + template,
        title=t(title_key),
        active=active,
        **context,
    )


@bp.get("/")
def landing():
    return show("landing.html", "title.home", "h")


@bp.get("/check")
def check_page():
    return show("check.html", "title.check", "c")


@bp.get("/qr")
def qr_page():
    return show("qr.html", "title.qr", "k")


@bp.get("/password")
def password_page():
    return show("password.html", "title.password", "p")


@bp.get("/sos")
def sos_page():
    return show("sos.html", "title.sos", "s")


@bp.get("/family")
def family_page():
    return show("family.html", "title.family", "f")


@bp.get("/trainer")
def trainer():
    return show("trainer.html", "title.trainer", "q")


@bp.get("/report")
def report_page():
    return show("report.html", "title.report", "r", categories=CATEGORIES)


@bp.get("/admin")
def admin():
    return show("admin.html", "title.admin", "a")


@bp.get("/certificate/<int:rid>")
def certificate(rid):
    with db() as c:
        row = c.execute("SELECT name, score, ts FROM leaderboard WHERE id=?", (rid,)).fetchone()
    if not row or row["score"] < 7:
        return Response(t("cert.404"), 404)
    return show(
        "certificate.html",
        "title.certificate",
        "q",
        name=row["name"],
        score=row["score"],
        date=time.strftime("%d.%m.%Y", time.localtime(row["ts"])),
    )
