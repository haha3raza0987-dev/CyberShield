"""Фабрика приложения: собирает Flask-сайт из частей."""
import os
from datetime import timedelta

from flask import Flask, request, make_response, redirect
from werkzeug.middleware.proxy_fix import ProxyFix

from .backup import backup_db
from .config import ADMIN_SESSION_HOURS, APP_NAME
from .database import init_db
from .i18n import COOKIE_MAX_AGE, COOKIE_NAME, SUPPORTED, get_lang, js_t, nav_for, t
from .routes import ALL_BLUEPRINTS
from .security import init_security


def create_app():
    app = Flask(__name__)

    if os.environ.get("TRUST_PROXY"):  # включайте только если стоите за ngrok / Cloudflare / nginx
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)
    app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(24)
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      MAX_CONTENT_LENGTH=64 * 1024,
                      PERMANENT_SESSION_LIFETIME=timedelta(hours=ADMIN_SESSION_HOURS),
                      SESSION_COOKIE_SECURE=bool(os.environ.get("HTTPS")))  # HTTPS=1 за прокси с шифрованием

    init_security(app)

    # переменные, доступные во всех шаблонах
    @app.context_processor
    def common_context():
        lang = get_lang()
        return {
            "app_name": APP_NAME,
            "nav": nav_for(lang),
            "lang": lang,
            "t": t,
            "js_t": js_t,
        }

    # Смена языка: /lang/ru или /lang/tg → cookie + возврат назад
    @app.get("/lang/<code>")
    def set_lang(code):
        code = (code or "").lower()
        if code not in SUPPORTED:
            code = "ru"
        nxt = request.args.get("next") or request.referrer or "/"
        # Только относительные пути (защита от open redirect)
        if not nxt.startswith("/") or nxt.startswith("//"):
            nxt = "/"
        resp = make_response(redirect(nxt))
        resp.set_cookie(COOKIE_NAME, code, max_age=COOKIE_MAX_AGE, samesite="Lax", httponly=False)
        return resp

    for blueprint in ALL_BLUEPRINTS:
        app.register_blueprint(blueprint)

    init_db()
    backup_db()  # копия базы при каждом запуске (хранятся последние 10)
    return app
