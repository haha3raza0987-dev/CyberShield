"""Настройки ИИ-помощника и быстрые подсказки."""
import os
import re

from ..config import APP_NAME

# Работает в двух режимах:
#   1) локальный (по умолчанию): правила + ваш анализатор + база жалоб, без интернета;
#   2) AI-режим: если задан ключ (GROQ_API_KEY / GEMINI_API_KEY / OPENROUTER_API_KEY), свободные вопросы идут в бесплатный ИИ.
# Проверка ссылок/номеров/SMS и экстренные советы ВСЕГДА считаются локально.
# Любой OpenAI-совместимый провайдер. Бесплатные варианты: Groq, Google Gemini, OpenRouter.
AI_PRESETS = {
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile", "GROQ_API_KEY", "Groq"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-2.5-flash", "GEMINI_API_KEY", "Gemini"),
    "openrouter": ("https://openrouter.ai/api/v1", "meta-llama/llama-3.3-70b-instruct:free", "OPENROUTER_API_KEY", "OpenRouter"),
}
# Провайдер: если AI_PROVIDER не задан, выбираем того, чей ключ есть (GEMINI_API_KEY -> Gemini и т.д.)
_explicit = os.environ.get("AI_PROVIDER", "").strip().lower()
if _explicit in AI_PRESETS:
    AI_PROVIDER = _explicit
else:
    AI_PROVIDER = next((name for name, preset in AI_PRESETS.items() if os.environ.get(preset[2])), "groq")
_base, _model, _keyenv, AI_LABEL = AI_PRESETS[AI_PROVIDER]
AI_BASE_URL = os.environ.get("AI_BASE_URL", _base).rstrip("/")
AI_MODEL = os.environ.get("AI_MODEL", _model)
# Ключ берётся из файла .env или из переменной окружения. В код его вставлять не нужно.
AI_KEY = (os.environ.get("AI_API_KEY") or os.environ.get(_keyenv, "")).strip().strip("\"'")

AI_SYSTEM = (
    "Ты — «CyberShield», дружелюбный помощник по кибербезопасности сайта «%s» (Худжанд, Таджикистан). "
    "Отвечай на языке пользователя (русский или таджикский), коротко: до 120 слов, простыми словами. "
    "Помогай распознавать мошенничество (фишинг, звонки «из банка», «родственник в беде», призы, пирамиды, "
    ".apk, QR), объясняй, что делать, если данные уже переданы. "
    "Никогда не проси у пользователя коды из SMS, пароли, PIN, CVV или полный номер карты. "
    "Не выдумывай телефоны и законы: советуй звонить по номеру с обратной стороны карты или с официального сайта. "
    "Если человек уже потерял деньги или данные — сначала срочные шаги (позвонить в банк, заблокировать карту, "
    "сменить пароли), потом объяснение. "
    "Отвечай только про безопасность в интернете и работу сайта; остальное вежливо отклоняй. "
    "Не используй markdown, кроме **жирного** и маркеров «•»."
) % APP_NAME

TJ_RE = re.compile(r"[ӣӯҳқғҷ]|\b(салом|раҳмат|рахмат|чӣ|кӯмак|бонк)\b", re.I)

SUG_RU = ["Мне позвонили из банка", "Я назвал код мошенникам", "Как распознать фишинг?", "Что ты умеешь?"]
SUG_TJ = ["Аз бонк занг заданд", "Ман рамзро гуфтам", "Чӣ тавр сайти қалбакиро шинохтан мумкин?"]

A_CHECK = {"label": "🔍 Проверить ссылку или SMS", "href": "/check"}
A_SOS = {"label": "🆘 Страница SOS", "href": "/sos"}
A_REPORT = {"label": "🚩 Сообщить о мошенниках", "href": "/report"}
A_TRAINER = {"label": "🎮 Тренажёр", "href": "/trainer"}
A_FAMILY = {"label": "👨‍👩‍👧 Семейная защита", "href": "/family"}
A_PASSWORD = {"label": "🔑 Проверить пароль", "href": "/password"}
