import unittest

from tests import base  # noqa: F401  (должен быть первым)
from app.analyzer.qr_checker import analyze_qr, classify
from app.database import init_db


class QrTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        base.reset_limits()
        cls.c = base.client()

    def test_classify(self):
        self.assertEqual(classify("https://google.com"), "url")
        self.assertEqual(classify("WIFI:T:WPA;S:cafe;P:12345678;;"), "wifi")
        self.assertEqual(classify("bitcoin:1BoatSLRHtKNngkdXEeobR76b53LETtpyT"), "crypto")
        self.assertEqual(classify("otpauth://totp/x?secret=ABC"), "otp")
        self.assertEqual(classify("javascript:alert(1)"), "js")
        self.assertEqual(classify("просто текст"), "text")

    def test_official_url_safe(self):
        self.assertEqual(analyze_qr("https://google.com")["level"], "safe")

    def test_phishing_url_danger(self):
        r = analyze_qr("http://alif-bank-secure.top/login")
        self.assertEqual(r["level"], "danger")
        self.assertEqual(r["qr"]["type"], "url")

    def test_script_and_crypto_are_flagged(self):
        self.assertEqual(analyze_qr("javascript:alert(1)")["level"], "danger")
        self.assertIn(analyze_qr("bitcoin:1BoatSLRHtKNngkdXEeobR76b53LETtpyT")["level"], ("warn", "danger"))

    def test_open_wifi_warns(self):
        self.assertNotEqual(analyze_qr("WIFI:T:nopass;S:Free;;")["level"], "safe")

    def test_tajik_titles(self):
        r = analyze_qr("javascript:alert(1)", "tg")
        self.assertIn("пайванд", r["reasons"][0]["title"])

    def test_api(self):
        r = self.c.post("/api/qr/check", json={"text": "https://google.com"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["qr"]["type"], "url")
        self.assertEqual(self.c.post("/api/qr/check", json={"text": ""}).status_code, 400)
        self.assertEqual(self.c.get("/qr").status_code, 200)


if __name__ == "__main__":
    unittest.main()
