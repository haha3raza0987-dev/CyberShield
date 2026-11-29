"""База данных SQLite: подключение, создание таблиц, журнал проверок."""
import sqlite3
import time

from .config import DB_PATH


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS checks(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, kind TEXT,
            score INTEGER, level TEXT, domain TEXT, reasons TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS leaderboard(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, name TEXT, score INTEGER)""")
        c.execute("""CREATE TABLE IF NOT EXISTS reports(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, kind TEXT, key TEXT,
            display TEXT, category TEXT, comment TEXT, status TEXT DEFAULT 'new')""")
        try:
            c.execute("ALTER TABLE reports ADD COLUMN ip TEXT")  # хэш IP автора жалобы
        except sqlite3.OperationalError:
            pass  # колонка уже есть
        c.execute("CREATE INDEX IF NOT EXISTS idx_rep ON reports(kind, key)")


def log_check(res):
    with db() as c:
        c.execute("INSERT INTO checks(ts,kind,score,level,domain,reasons) VALUES(?,?,?,?,?,?)",
                  (int(time.time()), res["kind"], res["score"], res["level"], res["domain"],
                   "|".join(r["title"] for r in res["reasons"][:6])))
        # сам текст сообщения НЕ сохраняется — приватность пользователя
