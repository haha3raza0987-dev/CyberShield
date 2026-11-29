"""Резервные копии базы SQLite.

Копирование идёт через встроенный механизм sqlite3 (backup): оно безопасно, даже если в базу
в этот момент кто-то пишет. Хранятся последние KEEP копий в папке backups/ рядом с базой.
Ручной запуск:  python -m app.backup
"""
import glob
import os
import sqlite3
import time

from .config import DB_PATH

KEEP = 10


def backup_dir():
    return os.path.join(os.path.dirname(os.path.abspath(DB_PATH)), "backups")


def backup_db():
    """Делает копию базы. Возвращает путь к файлу или None, если базы ещё нет."""
    if not os.path.exists(DB_PATH):
        return None
    os.makedirs(backup_dir(), exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    path, n = os.path.join(backup_dir(), "cybershield_%s.db" % stamp), 1
    while os.path.exists(path):  # две копии за одну секунду не затирают друг друга
        n += 1
        path = os.path.join(backup_dir(), "cybershield_%s_%d.db" % (stamp, n))
    src, dst = sqlite3.connect(DB_PATH), sqlite3.connect(path)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    for old in list_backups()[:-KEEP]:  # удаляем самые старые
        os.remove(old)
    return path


def list_backups():
    return sorted(glob.glob(os.path.join(backup_dir(), "cybershield_*.db")))


if __name__ == "__main__":
    print("Копия сохранена:", backup_db())
