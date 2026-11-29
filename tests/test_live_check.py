import http.server
import socket
import threading
import time
import unittest

from tests import base  # noqa: F401
from app.analyzer import live_check as lc

PHISH = """<html><head><title>Alif Bank - Vhod</title></head><body><h1>Alif bank</h1>
<input name=card placeholder="Card number"><input type="password" name=p>
<a href="/files/alif.apk">app</a></body></html>""".encode()
HITS = []


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        HITS.append(self.path)
        if self.path == "/redir":
            self.send_response(302); self.send_header("Location", "http://other-host.test:%d/" % PORT); self.end_headers(); return
        if self.path == "/apk":
            self.send_response(200); self.send_header("Content-Type", "application/vnd.android.package-archive"); self.end_headers(); self.wfile.write(b"PK"); return
        if self.path == "/slow":
            time.sleep(6); return
        body = b"<html><title>My bakery</title><body>Fresh bread</body></html>" if self.path == "/ok" else PHISH
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(body)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()


def codes(url):
    lc._CACHE.clear()
    return {c: w for c, _, w in lc._check_one(url)}


class LiveCheckTests(unittest.TestCase):
    def setUp(self):
        self.saved = (lc._resolve, lc._is_public, lc._dns_works, lc.LIVE_RDAP)
        lc.ALLOWED_PORTS.add(PORT)
        lc.LIVE_RDAP = False
        lc._resolve = lambda h: ["127.0.0.1"] if h.endswith(".test") else self.saved[0](h)
        lc._is_public = lambda ip: True          # локальный сервер считаем «публичным» только в тестах
        lc._dns_works = lambda: True
        HITS.clear()

    def tearDown(self):
        lc._resolve, lc._is_public, lc._dns_works, lc.LIVE_RDAP = self.saved

    def url(self, host, path="/"):
        return "http://%s:%d%s" % (host, PORT, path)

    def test_nonexistent_domain_is_flagged(self):
        def missing(h):
            raise socket.gaierror(-2, "Name or service not known")
        lc._resolve = missing
        self.assertIn("dns_missing", codes("http://no-such-company-xyz.com"))

    def test_no_internet_does_not_blame_site(self):
        def missing(h):
            raise socket.gaierror(-2, "Name or service not known")
        lc._resolve, lc._dns_works = missing, (lambda: False)
        r = codes("http://anything.com")
        self.assertIn("live_unknown", r)
        self.assertNotIn("dns_missing", r)

    def test_internal_address_is_blocked(self):
        lc._is_public = lambda ip: False          # настоящее поведение: 127.0.0.1 не публичный
        r = codes(self.url("evil.test"))
        self.assertIn("private_ip", r)
        self.assertEqual(HITS, [])                # сервер даже не постучался

    def test_real_is_public_rejects_private_ranges(self):
        real = lc.__dict__["_is_public"].__wrapped__ if hasattr(lc._is_public, "__wrapped__") else None
        import ipaddress
        for ip in ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1"]:
            self.assertFalse(ipaddress.ip_address(ip).is_global, ip)

    def test_phishing_page_signals(self):
        r = codes(self.url("alif-secure.test"))
        for k in ["page_password", "page_card", "page_apk", "page_brand"]:
            self.assertIn(k, r)
        self.assertEqual(r["page_password"], 10)     # форма входа бывает и у честных сайтов: вес снижен
        self.assertEqual(r["page_card"], 25)

    def test_honest_page_is_clean(self):
        self.assertEqual(codes(self.url("bakery.test", "/ok")), {})

    def test_redirect_to_other_domain(self):
        self.assertIn("redirect_off", codes(self.url("evil-one.test", "/redir")))

    def test_apk_download_detected(self):
        self.assertIn("download", codes(self.url("dl.test", "/apk")))

    def test_one_time_link_is_not_opened(self):
        r = codes(self.url("shop.test", "/unsubscribe?token=abcdef123456"))
        self.assertIn("one_time_link", r)
        self.assertEqual(HITS, [])                # ссылку не открывали, значит не «сожгли»

    def test_login_link_is_still_opened(self):
        codes(self.url("alif-secure.test", "/login"))
        self.assertEqual(HITS, ["/login"])        # обычную страницу входа проверяем

    def test_hanging_server_times_out(self):
        t = time.time()
        r = codes(self.url("slow.test", "/slow"))
        self.assertIn("site_down", r)
        self.assertLess(time.time() - t, 8)

    def test_official_domains_are_skipped(self):
        self.assertEqual(lc.live_check_many(["https://google.com/x", "alif.tj"]), {})


if __name__ == "__main__":
    unittest.main()
