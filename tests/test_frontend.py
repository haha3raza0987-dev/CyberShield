import glob
import os
import re
import subprocess
import unittest

from tests import base  # noqa: F401

JS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "static", "js")


class FrontendTests(unittest.TestCase):
    def test_no_duplicate_top_level_functions(self):
        """Одна и та же функция, объявленная дважды, молча перекрывает первую (так однажды сломались фильтры истории)."""
        for path in glob.glob(os.path.join(JS_DIR, "*.js")):
            names = re.findall(r"^function (\w+)\(", open(path, encoding="utf-8").read(), re.M)
            dups = {n for n in names if names.count(n) > 1}
            self.assertFalse(dups, "%s: повторы %s" % (os.path.basename(path), dups))

    def test_js_syntax(self):
        node = subprocess.run(["node", "--version"], capture_output=True)
        if node.returncode != 0:
            self.skipTest("Node.js не установлен")
        for path in glob.glob(os.path.join(JS_DIR, "*.js")):
            r = subprocess.run(["node", "--check", path], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, "%s: %s" % (os.path.basename(path), r.stderr[:200]))


if __name__ == "__main__":
    unittest.main()
