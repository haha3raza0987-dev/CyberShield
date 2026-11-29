"""Запуск сайта:  python run.py"""
import os

from app import create_app
from app.chatbot.ai_client import ai_selftest
from app.chatbot.config import AI_KEY, AI_LABEL, AI_MODEL
from app.config import ADMIN_PASSWORD, ADMIN_PASSWORD_GENERATED, APP_NAME

app = create_app()

if __name__ == "__main__":
    print("\n🛡️  %s v3 запущен: http://127.0.0.1:5000" % APP_NAME)
    if AI_KEY:
        ok, msg = ai_selftest()
        print("AI-помощник: %s / %s: %s %s" % (AI_LABEL, AI_MODEL, "✅" if ok else "❌", msg))
    else:
        print("AI-помощник: локальный режим (ключ не найден: впишите его в файл .env)")
    print("Админ-панель: http://127.0.0.1:5000/admin")
    if ADMIN_PASSWORD_GENERATED:
        print("🔑 Пароль админ-панели на этот запуск: %s" % ADMIN_PASSWORD)
        print("   (чтобы пароль не менялся, задайте ADMIN_PASSWORD в файле .env)")
    print()
    app.run(host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "5000")), debug=False)
