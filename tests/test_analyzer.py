import unittest

from tests import base  # noqa: F401  (должен быть первым)
from app.analyzer import analyze
from app.database import init_db
from tests import evaluate


class AnalyzerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()

    def test_accuracy_on_labeled_set(self):
        """На размеченном наборе ловим не менее 95% обмана и ошибаемся не более чем на одном честном сообщении."""
        st = evaluate.run(verbose=False)
        self.assertGreaterEqual(st["scam_caught"] / st["scam_total"], 0.95)
        self.assertLessEqual(st["legit_false_alarm"], 1)

    def test_phishing_is_danger(self):
        r = analyze("Ваша карта заблокирована! Срочно подтвердите данные: http://alif-bank-secure.top/login")
        self.assertEqual(r["level"], "danger")

    def test_official_site_is_safe(self):
        self.assertEqual(analyze("https://google.com")["level"], "safe")

    def test_real_otp_sms_is_not_flagged(self):
        for t in ["Ваш код подтверждения Alif Mobi: 4821. Никому не сообщайте.",
                  "Код для входа в Telegram: 55321. Не сообщайте его никому."]:
            self.assertEqual(analyze(t)["level"], "safe", t)

    def test_bank_warning_is_not_flagged(self):
        self.assertEqual(analyze("Банк никогда не просит назвать код. Никому не сообщайте код из SMS.")["level"], "safe")

    def test_code_request_is_flagged(self):
        self.assertNotEqual(analyze("Служба безопасности банка. Назовите код из SMS, иначе деньги спишут.")["level"], "safe")

    def test_secrecy_about_conversation_still_flagged(self):
        titles = [r["title"] for r in analyze("Я из службы безопасности. Никому не говорите о нашем разговоре.")["reasons"]]
        self.assertTrue(any("секрете" in t for t in titles), titles)

    def test_pay_in_advance_flagged(self):
        self.assertNotEqual(analyze("Работа на дому! Для оформления внесите залог 200 сомони.")["level"], "safe")

    def test_breakdown_is_consistent(self):
        r = analyze("Срочно обновите приложение банка: http://bank-update.click/app/bank_update.apk")
        b = r["breakdown"]
        self.assertEqual(r["score"], min(100, b["url"] + b["text"] + b["entities"] + b["combo"]))

    def test_safe_advice_is_not_a_guarantee(self):
        self.assertIn("не гарантия", analyze("привет, как дела")["advice"][0])

    def test_empty_text(self):
        self.assertFalse(analyze(""))


if __name__ == "__main__":
    unittest.main()
