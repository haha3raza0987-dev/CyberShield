"""Маршруты сайта. Каждый файл — отдельная группа адресов (Blueprint).

  pages.py       — HTML-страницы (/, /check, /sos ...)
  check_api.py   — /api/check, /api/public
  report_api.py  — жалобы жителей
  qr_api.py      — QR-Shield: /api/qr/check, /api/qr/decode
  quiz_api.py    — тренажёр и рейтинг
  admin_api.py   — вход админа, статистика, модерация, CSV
  chat_api.py    — /api/chat (AI-помощник)
"""
from .admin_api import bp as admin_api
from .chat_api import bp as chat_api
from .check_api import bp as check_api
from .pages import bp as pages
from .qr_api import bp as qr_api
from .quiz_api import bp as quiz_api
from .report_api import bp as report_api

ALL_BLUEPRINTS = [pages, check_api, qr_api, report_api, quiz_api, admin_api, chat_api]
