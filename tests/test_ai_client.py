import http.server
import json
import threading
import unittest

from tests import base  # noqa: F401
from app.chatbot import ai_client as ai

STATE = {"fail503_once": False, "bad_key": False, "calls": []}


class FakeProvider(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(json.dumps(obj).encode())

    def do_GET(self):  # список моделей
        self._send(200, {"data": [{"id": "models/gemini-2.5-flash-image"}, {"id": "models/gemini-3.5-flash-lite"},
                                  {"id": "models/gemini-3.8-flash"}, {"id": "models/gemini-3.9-flash-preview"},
                                  {"id": "models/gemini-3.8-pro"}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        STATE["calls"].append(body["model"])
        if STATE["bad_key"]:
            return self._send(400, {"error": {"message": "Please pass a valid API key", "status": "INVALID_ARGUMENT"}})
        if STATE["fail503_once"]:
            STATE["fail503_once"] = False
            return self._send(503, {"error": {"message": "overloaded"}})
        if body["model"] != "gemini-3.8-flash":
            return self._send(404, {"error": {"message": "This model is no longer available to new users"}})
        self._send(200, {"choices": [{"message": {"content": "# Совет\n- Включите двухфакторную защиту"}}]})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeProvider)
threading.Thread(target=srv.serve_forever, daemon=True).start()


class AIClientTests(unittest.TestCase):
    def setUp(self):
        self.saved = (ai.AI_KEY, ai.AI_BASE_URL, dict(ai.STATS))
        ai.AI_KEY, ai.AI_BASE_URL = "test-key", "http://127.0.0.1:%d" % srv.server_address[1]
        ai.STATS.update({"ok": 0, "fail": 0, "last_ok": 0, "last_error": "", "model": "gemini-2.5-flash", "switched": 0})
        STATE.update({"fail503_once": False, "bad_key": False, "calls": []})

    def tearDown(self):
        ai.AI_KEY, ai.AI_BASE_URL = self.saved[0], self.saved[1]
        ai.STATS.clear(); ai.STATS.update(self.saved[2])

    def test_no_key_means_no_ai(self):
        ai.AI_KEY = ""
        self.assertIsNone(ai.ai_remote([], "вопрос"))

    def test_retired_model_is_replaced_automatically(self):
        out = ai.ai_remote([], "Как защитить аккаунт?")
        self.assertIn("двухфакторную", out)
        self.assertEqual(ai.STATS["model"], "gemini-3.8-flash")     # выбрана новая обычная flash, не lite/image/preview
        self.assertEqual(ai.STATS["switched"], 1)
        self.assertEqual(STATE["calls"], ["gemini-2.5-flash", "gemini-3.8-flash"])

    def test_markdown_is_cleaned(self):
        out = ai.ai_remote([], "вопрос")
        self.assertNotIn("#", out)
        self.assertIn("• Включите", out)

    def test_one_retry_on_overload(self):
        ai.STATS["model"] = "gemini-3.8-flash"
        STATE["fail503_once"] = True
        self.assertIsNotNone(ai.ai_remote([], "вопрос"))
        self.assertEqual(ai.STATS["ok"], 1)

    def test_bad_key_gives_none_and_readable_selftest(self):
        STATE["bad_key"] = True
        self.assertIsNone(ai.ai_remote([], "вопрос"))
        self.assertEqual(ai.STATS["fail"], 1)
        ok, msg = ai.ai_selftest()
        self.assertFalse(ok)
        self.assertIn("ключ неверный", msg)

    def test_selftest_ok_and_status(self):
        ok, msg = ai.ai_selftest()
        self.assertTrue(ok, msg)
        st = ai.ai_status()
        self.assertTrue(st["enabled"])
        self.assertEqual(st["last_error"], "")
        self.assertEqual(st["model"], "gemini-3.8-flash")


if __name__ == "__main__":
    unittest.main()
