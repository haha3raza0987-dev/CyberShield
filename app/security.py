"""Защита сайта: лимит запросов, блокировка перебора пароля, заголовки безопасности."""
import time

from flask import request, session


RATE = {}


def rate_ok(bucket, limit, window):
    """Простой ограничитель частоты запросов по IP."""
    key = (bucket, request.remote_addr)
    now = time.time()
    arr = [t for t in RATE.get(key, []) if now - t < window]
    if len(arr) >= limit:
        RATE[key] = arr
        return False
    arr.append(now)
    RATE[key] = arr
    return True


FAILS = {}


def login_locked():
    now = time.time()
    arr = [t for t in FAILS.get(request.remote_addr, []) if now - t < 900]
    FAILS[request.remote_addr] = arr
    return len(arr) >= 5


def need_admin():
    return not session.get("admin")


def init_security(app):
    """Подключает заголовки безопасности ко всем ответам сайта."""

    @app.after_request
    def secure_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        resp.headers["Cache-Control"] = "no-store"
        return resp
