import os
import sqlite3
import unittest

from tests import base  # noqa: F401
from app import backup
from app.database import init_db


class BackupTests(unittest.TestCase):
    def setUp(self):
        init_db()
        for f in backup.list_backups():
            os.remove(f)

    def test_backup_creates_valid_copy(self):
        path = backup.backup_db()
        self.assertTrue(os.path.exists(path))
        con = sqlite3.connect(path)
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        con.close()
        self.assertTrue({"checks", "reports", "leaderboard"} <= tables)

    def test_only_last_copies_are_kept(self):
        old = backup.KEEP
        backup.KEEP = 3
        try:
            for _ in range(6):
                backup.backup_db()
            self.assertEqual(len(backup.list_backups()), 3)
        finally:
            backup.KEEP = old

    def test_same_second_does_not_overwrite(self):
        a, b = backup.backup_db(), backup.backup_db()
        self.assertNotEqual(a, b)


if __name__ == "__main__":
    unittest.main()
