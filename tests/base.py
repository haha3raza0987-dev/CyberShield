"""Общая подготовка тестов: отдельная временная база и безопасные настройки.
Импортируйте этот файл ПЕРВЫМ: переменные окружения должны быть заданы до импорта приложения."""
import os
import tempfile

TMP = tempfile.mkdtemp(prefix="cyberchaha_test_")
for _k in [k for k in os.environ if k.endswith("_API_KEY")] + ["AI_PROVIDER", "AI_API_KEY"]:
    os.environ.pop(_k, None)
os.environ.update({"CYBER_DB": os.path.join(TMP, "test.db"), "LIVE_CHECK": "0", "LIVE_RDAP": "0",
                   "ADMIN_PASSWORD": "test-pass-123", "SECRET_KEY": "test-secret"})

ADMIN_PASSWORD = "test-pass-123"


def client():
    from app import create_app
    return create_app().test_client()


def reset_limits():
    """Сбрасывает счётчики лимитов, чтобы тесты не мешали друг другу."""
    from app import security
    security.RATE.clear()
    security.FAILS.clear()
