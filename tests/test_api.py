import unittest
from unittest import mock

from tests import base  # noqa: F401
from app.data.quiz import QUIZ


def play(c, answers_correct=True, name="Тест"):
    """Проходит игру целиком. Возвращает ответ на отправку результата."""
    qs = c.get("/api/quiz").get_json()
    for q in qs:
        scam = QUIZ[q["id"]]["scam"]
        c.post("/api/quiz/answer", json={"id": q["id"], "scam": scam if answers_correct else (not scam)})
    return c.post("/api/quiz/score", json={"name": name, "score": 10})


class ApiTests(unittest.TestCase):
    def setUp(self):
        base.reset_limits()
        self.c = base.client()

    # ---------- проверка ----------
    def test_check_api(self):
        r = self.c.post("/api/check", json={"text": "Карта заблокирована! http://alif-bank-secure.top/login"})
        self.assertEqual(r.get_json()["level"], "danger")
        self.assertEqual(self.c.post("/api/check", json={"text": ""}).status_code, 400)

    def test_pages_open(self):
        for u in ["/", "/check", "/password", "/trainer", "/report", "/sos", "/family", "/admin"]:
            self.assertEqual(self.c.get(u).status_code, 200, u)

    def test_security_headers(self):
        h = self.c.get("/").headers
        self.assertEqual(h["X-Frame-Options"], "DENY")
        self.assertIn("default-src 'self'", h["Content-Security-Policy"])

    # ---------- тренажёр: баллы считает сервер ----------
    def test_quiz_hides_answers(self):
        qs = self.c.get("/api/quiz").get_json()
        self.assertEqual(len(qs), 10)
        self.assertNotIn("scam", qs[0])

    def test_quiz_cannot_submit_before_answering(self):
        self.c.get("/api/quiz")
        r = self.c.post("/api/quiz/score", json={"name": "Хакер", "score": 10})
        self.assertEqual(r.status_code, 400)

    def test_quiz_fake_score_is_ignored(self):
        r = play(self.c, answers_correct=False).get_json()
        self.assertEqual(r["score"], 0)       # браузер прислал 10, сервер посчитал сам
        self.assertFalse(r["cert"])

    def test_quiz_perfect_game_gets_certificate(self):
        r = play(self.c, answers_correct=True).get_json()
        self.assertEqual(r["score"], 10)
        self.assertTrue(r["cert"])
        self.assertEqual(self.c.get("/certificate/%d" % r["id"]).status_code, 200)

    def test_quiz_one_game_one_record(self):
        play(self.c)
        r = self.c.post("/api/quiz/score", json={"name": "Повтор", "score": 10})
        self.assertEqual(r.status_code, 400)

    def test_quiz_first_answer_counts(self):
        qs = self.c.get("/api/quiz").get_json()
        q = qs[0]; scam = QUIZ[q["id"]]["scam"]
        self.c.post("/api/quiz/answer", json={"id": q["id"], "scam": not scam})        # неверно
        r = self.c.post("/api/quiz/answer", json={"id": q["id"], "scam": scam}).get_json()  # попытка исправить
        self.assertFalse(r["correct"])

    # ---------- жалобы и репутация ----------
    def test_one_complaint_counts_once(self):
        d = "tests-unique-scam-site.top"
        before = self.c.post("/api/check", json={"text": d}).get_json()["score"]
        self.c.post("/api/report", json={"kind": "domain", "value": d, "category": "Фишинг-сайт"})
        after = self.c.post("/api/check", json={"text": d}).get_json()["score"]
        self.assertEqual(after - before, 20)   # раньше одна жалоба засчитывалась дважды (+30)

    def test_official_domain_cannot_be_reported(self):
        r = self.c.post("/api/report", json={"kind": "domain", "value": "google.com", "category": "Другое"})
        self.assertNotEqual(r.status_code, 200)

    # ---------- админка ----------
    def login(self):
        return self.c.post("/api/login", json={"password": base.ADMIN_PASSWORD})

    def test_admin_requires_login(self):
        self.assertEqual(self.c.get("/api/stats").status_code, 401)
        self.assertEqual(self.c.post("/api/admin/backup").status_code, 401)
        self.assertEqual(self.c.post("/api/admin/ai-test").status_code, 401)

    def test_admin_wrong_password(self):
        self.assertEqual(self.c.post("/api/login", json={"password": "nope"}).status_code, 401)

    def test_admin_lockout_after_five_failures(self):
        for _ in range(5):
            self.c.post("/api/login", json={"password": "bad"})
        self.assertEqual(self.login().status_code, 429)

    def test_admin_stats_backup_and_ai_test(self):
        self.assertTrue(self.login().get_json()["ok"])
        self.assertEqual(self.c.get("/api/stats").status_code, 200)
        b = self.c.post("/api/admin/backup").get_json()
        self.assertTrue(b["ok"] and b["file"].endswith(".db"))
        self.assertFalse(self.c.post("/api/admin/ai-test").get_json()["ok"])   # ключа в тестах нет

    def test_generated_password_is_not_default(self):
        import importlib, os
        from app import config
        saved = os.environ.pop("ADMIN_PASSWORD")
        try:
            importlib.reload(config)
            self.assertTrue(config.ADMIN_PASSWORD_GENERATED)
            self.assertNotEqual(config.ADMIN_PASSWORD, config.DEFAULT_PASSWORD)
            self.assertGreaterEqual(len(config.ADMIN_PASSWORD), 10)
        finally:
            os.environ["ADMIN_PASSWORD"] = saved
            importlib.reload(config)

    # ---------- чат: порядок ответов ----------
    def test_chat_known_scenario_is_local_even_with_ai(self):
        with mock.patch("app.routes.chat_api.ai_remote", return_value="ОТВЕТ ИИ") as ai:
            r = self.c.post("/api/chat", json={"message": "Мне позвонили из банка", "history": []}).get_json()
        self.assertEqual(r["source"], "local")
        ai.assert_not_called()

    def test_chat_free_question_goes_to_ai(self):
        with mock.patch("app.routes.chat_api.ai_remote", return_value="ОТВЕТ ИИ") as ai:
            r = self.c.post("/api/chat", json={"message": "что посоветуешь для безопасности домашнего роутера", "history": []}).get_json()
        self.assertEqual(r["source"], "ai")
        ai.assert_called_once()

    def test_chat_falls_back_when_ai_fails(self):
        with mock.patch("app.routes.chat_api.ai_remote", return_value=None):
            r = self.c.post("/api/chat", json={"message": "расскажи про звёзды", "history": []}).get_json()
        self.assertEqual(r["source"], "local")
        self.assertTrue(r["reply"])

    def test_chat_link_is_scanned(self):
        r = self.c.post("/api/chat", json={"message": "http://alif-bank-secure.top/login", "history": []}).get_json()
        self.assertEqual(r["source"], "scan")


if __name__ == "__main__":
    unittest.main()
