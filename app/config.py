"""Настройки сайта. Всё, что можно менять, лежит здесь."""
import os

# База лежит в корне проекта (рядом с run.py)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_env_file(path=os.path.join(BASE_DIR, ".env")):
    """Читает файл .env (строки вида ИМЯ=значение) и кладёт их в переменные окружения.
    Так ключи и пароли хранятся в отдельном файле, а не в коде. Пустые значения пропускаются,
    а переменные, уже заданные в консоли, не перезаписываются."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, _, value = line.partition("=")
            name, value = name.strip(), value.strip().strip("\"'").strip()
            if name and value and name not in os.environ:
                os.environ[name] = value


load_env_file()

APP_NAME = "КиберЧаха Худжанд"

# Пароль админ-панели. На настоящем сервере задайте через переменную окружения ADMIN_PASSWORD!
DEFAULT_PASSWORD = "khujand2026"
# Если пароль не задан, на каждый запуск создаётся случайный (стандартного пароля больше нет)
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
ADMIN_PASSWORD_GENERATED = not ADMIN_PASSWORD
if ADMIN_PASSWORD_GENERATED:
    import secrets
    ADMIN_PASSWORD = secrets.token_urlsafe(9)
ADMIN_SESSION_HOURS = int(os.environ.get("ADMIN_SESSION_HOURS", "4"))  # через сколько часов вход сгорает

# «Соль» для хэширования номеров карт и IP (в базе хранятся только хэши)
CARD_SALT = os.environ.get("CARD_SALT", "cybershield-khujand")

DB_PATH = os.environ.get("CYBER_DB") or os.path.join(BASE_DIR, "cybershield.db")  # CYBER_DB нужен тестам

# Меню сайта: (ключ активной страницы, ссылка, название)
NAV = [
    ("h", "/", "Главная"),
    ("c", "/check", "Проверка"),
    ("p", "/password", "Пароль"),
    ("q", "/trainer", "Тренажёр"),
    ("f", "/family", "Семья"),
    ("s", "/sos", "SOS"),
    ("r", "/report", "Сообщить"),
    ("a", "/admin", "Админ"),
]

# Живая проверка сайтов: сервер сам заходит на домен (DNS, ответ, HTTPS, содержимое страницы).
# Выключить: LIVE_CHECK=0. Проверка возраста домена через RDAP (rdap.org): LIVE_RDAP=0 отключает.
LIVE_CHECK = os.environ.get("LIVE_CHECK", "1") != "0"
LIVE_RDAP = os.environ.get("LIVE_RDAP", "1") != "0"
