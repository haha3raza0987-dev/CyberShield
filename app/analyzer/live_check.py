"""Живая проверка сайта: существует ли домен, что он отвечает и что просит ввести.

Обычный разбор ссылки (url_checker.py) смотрит только на текст адреса. Он не знает,
существует ли сайт. Этот модуль сам заходит на домен и смотрит, что там на самом деле.

Что проверяется:
  1. DNS: существует ли такой домен вообще;
  2. безопасность нашего сервера: не ведёт ли домен на внутренний адрес (защита от SSRF);
  3. ответ сайта: открывается ли, куда перенаправляет, действителен ли сертификат HTTPS;
  4. скачивание: отдаёт ли сайт .apk / .exe;
  5. страница: просит пароль или данные карты, выдаёт себя за банк, предлагает скачать .apk;
  6. возраст домена (RDAP): свежие домены мошенники любят.

Страница НЕ исполняется (никакого JavaScript), загружается только текст, не больше 200 КБ.
"""
import concurrent.futures
import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
import urllib.request
from urllib.parse import urljoin, urlparse

from ..config import LIVE_CHECK, LIVE_RDAP
from .rules import ALL_OFFICIAL, OFFICIAL

TOTAL_TIMEOUT = 7        # секунд на один сайт
MAX_BYTES = 200_000      # сколько байт страницы читаем
MAX_REDIRECTS = 4        # сколько перенаправлений проходим
ALLOWED_PORTS = {80, 443, 8080, 8443}
CACHE_SECONDS = 600      # один и тот же сайт повторно не проверяем 10 минут
UA = "Mozilla/5.0 (compatible; KiberChaha-Checker/1.0)"

# коды ошибок DNS «такого имени нет» (Linux: -2, -5; Windows: 11001, 11004)
_NOT_FOUND = {-2, -5, 8, 11001, 11004,
              getattr(socket, "EAI_NONAME", -2), getattr(socket, "EAI_NODATA", -5)}
_DOWNLOAD_TYPES = ("application/vnd.android.package-archive", "application/x-msdownload",
                   "application/x-msdos-program", "application/vnd.microsoft.portable-executable")

# Ссылки «на один раз» (сброс пароля, подтверждение почты, отписка, токены): открыв такую ссылку,
# мы могли бы её «сжечь» или выполнить действие за человека. Поэтому сервер их НЕ открывает.
_ONE_TIME_RE = re.compile(
    r"[?&](?:token|code|key|sig|signature|otp|session|auth|ticket|hash|uid)=[^&]{6,}"
    r"|unsubscribe|reset[-_]?password|password[-_]?reset|confirm[-_]?(?:email|subscription)|activat(?:e|ion)|magic[-_]?link"
    r"|/[A-Za-z0-9_-]{28,}(?:/|$|\?)", re.I)


def _looks_one_time(url):
    return bool(_ONE_TIME_RE.search(url))


_CACHE = {}
_DNS_STATE = [0.0, True]   # когда проверяли «работает ли DNS вообще» и результат


def _dns_works():
    """Проверка «не пропал ли интернет у сервера»: пробуем найти заведомо существующий домен.
    Без этого при обрыве связи все сайты выглядели бы «несуществующими»."""
    now = time.time()
    if now - _DNS_STATE[0] < 60:
        return _DNS_STATE[1]
    try:
        _resolve("google.com")
        ok = True
    except OSError:
        ok = False
    _DNS_STATE[0], _DNS_STATE[1] = now, ok
    return ok


# ---------------------------------------------------------------- сеть: DNS и защита

def _resolve(host):
    """Возвращает список IP-адресов домена. Если домена нет, бросает socket.gaierror."""
    infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    ips = []
    for info in infos:
        ip = info[4][0]
        if ip not in ips:
            ips.append(ip)
    return ips


def _is_public(ip):
    """True, если адрес обычный интернет-адрес (не localhost, не домашняя сеть, не служебный)."""
    try:
        return ipaddress.ip_address(ip).is_global
    except ValueError:
        return False


class _PinnedHTTP(http.client.HTTPConnection):
    """HTTP-соединение, которое идёт ровно на проверенный IP (защита от подмены DNS)."""

    def __init__(self, host, port, ip, timeout):
        super().__init__(host, port, timeout=timeout)
        self._ip = ip

    def connect(self):
        self.sock = socket.create_connection((self._ip, self.port), self.timeout)


class _PinnedHTTPS(http.client.HTTPSConnection):
    """То же для HTTPS: IP проверенный, а сертификат проверяется по имени сайта."""

    def __init__(self, host, port, ip, timeout):
        self._ctx = ssl.create_default_context()
        super().__init__(host, port, timeout=timeout, context=self._ctx)
        self._ip = ip

    def connect(self):
        raw = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._ctx.wrap_socket(raw, server_hostname=self.host)


def _get(scheme, host, port, ip, target, timeout):
    """Один запрос GET. Возвращает (статус, заголовки, начало страницы в байтах)."""
    cls = _PinnedHTTPS if scheme == "https" else _PinnedHTTP
    conn = cls(host, port, ip, timeout)
    try:
        conn.request("GET", target, headers={"User-Agent": UA, "Accept": "text/html,*/*;q=0.5",
                                              "Accept-Encoding": "identity", "Connection": "close"})
        resp = conn.getresponse()
        headers = {k.lower(): v for k, v in resp.getheaders()}
        body = b""
        ctype = headers.get("content-type", "text/html").lower()
        if resp.status < 300 and ("text/html" in ctype or "text/plain" in ctype):
            body = resp.read(MAX_BYTES)  # читаем только текст, и только начало
        return resp.status, headers, body
    finally:
        conn.close()


# ---------------------------------------------------------------- возраст домена

def _domain_age_days(reg):
    """Сколько дней назад зарегистрирован домен (через открытую службу RDAP) или None."""
    if not LIVE_RDAP or not re.fullmatch(r"[a-z0-9.\-]+", reg):
        return None
    try:
        req = urllib.request.Request("https://rdap.org/domain/" + reg,
                                     headers={"User-Agent": UA, "Accept": "application/rdap+json"})
        with urllib.request.urlopen(req, timeout=3) as r:
            data = json.loads(r.read(300_000).decode("utf-8", "ignore"))
        for ev in data.get("events", []):
            if ev.get("eventAction") == "registration":
                ts = time.mktime(time.strptime(ev["eventDate"][:10], "%Y-%m-%d"))
                return max(0, int((time.time() - ts) // 86400))
    except Exception:
        pass
    return None


# ---------------------------------------------------------------- анализ страницы

def _analyze_page(html, host_reg, add):
    """Ищет в тексте страницы признаки фишинга."""
    low = html.lower()
    title_m = re.search(r"<title[^>]*>(.*?)</title>", low, re.S)
    head = (title_m.group(1) if title_m else "") + " " + " ".join(re.findall(r"<h1[^>]*>(.*?)</h1>", low, re.S)[:2])

    if re.search(r"<input[^>]+type\s*=\s*[\"']?password", low):
        add("page_password", "Страница просит ввести пароль (форма входа есть и у честных сайтов)", 10)
    if re.search(r"cvv|cvc|card[\s_\-]*number|cardnumber|cc-number|номер карты|срок действия карты|рақами корт", low):
        add("page_card", "Страница просит данные банковской карты", 25)
    if re.search(r"href\s*=\s*[\"'][^\"']+\.apk(\?[^\"']*)?[\"']", low):
        add("page_apk", "Страница предлагает скачать файл .apk", 35)
    for brand, doms in OFFICIAL.items():
        if len(brand) >= 4 and re.search(r"\b" + re.escape(brand) + r"\b", head) and host_reg not in doms:
            add("page_brand", "Страница выдаёт себя за «%s», но это не его сайт" % brand, 40)
            break


# ---------------------------------------------------------------- проверка одного сайта

def _check_one(url):
    """Возвращает список причин [(код, текст, вес)]."""
    reasons = []

    def add(code, title, w):
        if code not in [r[0] for r in reasons]:
            reasons.append((code, title, w))

    deadline = time.time() + TOTAL_TIMEOUT - 0.5
    left = lambda: max(1.0, min(3.0, deadline - time.time()))

    cur = url if re.match(r"^https?://", url, re.I) else "http://" + url
    first = urlparse(cur)
    host = (first.hostname or "").lower()
    if not host:
        return reasons
    labels = host[4:].split(".") if host.startswith("www.") else host.split(".")
    reg = ".".join(labels[-2:])

    # 1) DNS: есть ли такой домен
    try:
        ips = _resolve(host)
    except socket.gaierror as e:
        if e.errno in _NOT_FOUND and _dns_works():
            add("dns_missing", "Такого домена не существует: он не найден в DNS. Либо опечатка, либо мошеннический сайт уже заблокировали", 30)
        else:
            add("live_unknown", "Не удалось автоматически проверить сайт (нет ответа DNS)", 5)
        return reasons

    # 2) защита нашего сервера: не ходим на внутренние адреса
    if not all(_is_public(ip) for ip in ips):
        add("private_ip", "Домен указывает на внутренний адрес сети — так прячут вредные сайты", 40)
        return reasons

    # 3) заходим на сайт, проходя перенаправления вручную (каждый шаг проверяем)
    status = headers = body = None
    final = cur
    one_time = _looks_one_time(cur)
    if one_time:
        add("one_time_link", "Ссылка похожа на одноразовую (токен, подтверждение, отписка): сервер её не открывал, чтобы не сжечь", 5)
    try:
        for _ in range(0 if one_time else MAX_REDIRECTS + 1):
            pu = urlparse(final)
            h = (pu.hostname or "").lower()
            port = pu.port or (443 if pu.scheme == "https" else 80)
            if port not in ALLOWED_PORTS:
                add("live_unknown", "Сайт использует необычный порт, автоматическая проверка пропущена", 5)
                break
            hips = ips if h == host else _resolve(h)
            if not all(_is_public(ip) for ip in hips):
                add("private_ip", "Сайт перенаправляет на внутренний адрес сети", 40)
                break
            target = (pu.path or "/") + ("?" + pu.query if pu.query else "")
            status, headers, body = _get(pu.scheme, h, port, hips[0], target, left())
            if status in (301, 302, 303, 307, 308) and headers.get("location"):
                final = urljoin(final, headers["location"])
                continue
            break
    except ssl.SSLCertVerificationError:
        add("cert_bad", "Сертификат HTTPS недействителен или не подходит этому сайту", 25)
        return reasons
    except socket.gaierror:
        add("dns_missing", "Сайт перенаправляет на домен, которого не существует", 30)
        return reasons
    except (OSError, http.client.HTTPException):
        add("site_down", "Сайт не открывается: нет ответа сервера", 15)
        return reasons

    if status is None:
        return reasons

    # 4) куда привело перенаправление
    fh = (urlparse(final).hostname or "").lower()
    flab = fh[4:].split(".") if fh.startswith("www.") else fh.split(".")
    freg = ".".join(flab[-2:])
    if freg != reg:
        add("redirect_off", "Сайт перенаправляет на другой домен: %s" % fh, 20)

    # 5) скачивание программы
    ctype = (headers or {}).get("content-type", "").lower()
    disp = (headers or {}).get("content-disposition", "").lower()
    if any(t in ctype for t in _DOWNLOAD_TYPES) or re.search(r"\.(apk|exe|msi|scr)\b", disp):
        add("download", "Ссылка скачивает программу (.apk / .exe) — возможен вирус", 45)

    # 6) страница
    if body:
        _analyze_page(body.decode("utf-8", "ignore"), freg, add)

    # 7) возраст домена
    age = _domain_age_days(reg)
    if age is not None:
        if age < 30:
            add("young_domain", "Домен зарегистрирован всего %d дн. назад — мошенники часто создают новые" % age, 30)
        elif age < 180:
            add("young_domain", "Домен молодой: ему меньше полугода", 15)
    return reasons


def _cached_check(url):
    now = time.time()
    hit = _CACHE.get(url)
    if hit and now - hit[0] < CACHE_SECONDS:
        return hit[1]
    res = _check_one(url)
    # «не получилось проверить» не запоминаем: в следующий раз попробуем снова
    if not any(r[0] == "live_unknown" for r in res):
        _CACHE[url] = (now, res)
        if len(_CACHE) > 500:
            _CACHE.pop(next(iter(_CACHE)))
    return res


# ---------------------------------------------------------------- вход для analyze()

def _reg_domain(url):
    u = url if re.match(r"^https?://", url, re.I) else "http://" + url
    try:
        host = (urlparse(u).hostname or "").lower()
    except ValueError:
        return "", ""
    host = host[4:] if host.startswith("www.") else host
    return host, ".".join(host.split(".")[-2:])


def live_check_many(urls):
    """Проверяет до двух неофициальных сайтов одновременно. Возвращает {ссылка: [причины]}."""
    if not LIVE_CHECK:
        return {}
    targets = []
    for u in urls:
        host, reg = _reg_domain(u)
        if host and reg not in ALL_OFFICIAL and u not in targets:
            targets.append(u)
    targets = targets[:2]
    if not targets:
        return {}
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=2)
    futures = {u: pool.submit(_cached_check, u) for u in targets}
    out = {}
    for u, f in futures.items():
        try:
            out[u] = f.result(timeout=TOTAL_TIMEOUT)
        except Exception:
            out[u] = [("live_unknown", "Сайт не удалось проверить вовремя", 5)]
    pool.shutdown(wait=False)
    return out
