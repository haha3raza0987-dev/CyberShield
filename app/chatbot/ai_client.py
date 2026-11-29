"""Запрос к внешнему ИИ (любой OpenAI-совместимый API) со страховками и мониторингом.

Что умеет:
  • если провайдер снял модель с поддержки (ошибка 404), сам находит и пробует актуальную flash-модель;
  • при таймауте, перегрузке сервиса или лимите делает ещё одну попытку;
  • считает успешные и неудачные ответы и запоминает последнюю ошибку (видно в админ-панели);
  • любая ошибка = None, чат тогда отвечает локально и никогда не падает.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

from .config import AI_BASE_URL, AI_KEY, AI_LABEL, AI_MODEL, AI_SYSTEM

TIMEOUT = int(os.environ.get("AI_TIMEOUT", "45"))   # секунд на один запрос
STATS = {"ok": 0, "fail": 0, "last_ok": 0, "last_error": "", "last_ms": 0, "model": AI_MODEL, "switched": 0}
_SKIP = ("image", "tts", "audio", "live", "embed", "vision", "exp", "thinking", "robotics", "learnlm", "gemma", "preview")


def ai_clean(txt):
    """Убирает markdown, который чат не показывает (заголовки #, маркеры - и *)."""
    out = []
    for line in str(txt).split("\n"):
        line = re.sub(r"^\s*#{1,6}\s*", "", line)
        line = re.sub(r"^\s*[-*]\s+", "• ", line)
        out.append(line.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


class AIError(Exception):
    def __init__(self, code, text):
        super().__init__("%s: %s" % (code, text))
        self.code, self.text = code, text


def _call(path, payload=None, timeout=TIMEOUT):
    """Один запрос к API. Бросает AIError(код, текст)."""
    headers = {"Authorization": "Bearer " + AI_KEY, "User-Agent": "cyber-chaha/1.0"}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(AI_BASE_URL + path, data=data, method="POST" if data else "GET", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise AIError(e.code, e.read().decode("utf-8", "ignore")[:300])
    except Exception as e:  # таймаут, нет сети, DNS...
        raise AIError("net", str(e))


def find_model(exclude=None):
    """Спрашивает у провайдера список моделей и выбирает самую новую быструю (flash)."""
    data = _call("/models", timeout=15)
    found = []
    for m in data.get("data", []):
        mid = str(m.get("id", "")).replace("models/", "")
        if "flash" in mid and not any(w in mid for w in _SKIP) and mid != exclude:
            version = tuple(int(x) for x in re.findall(r"\d+", mid))
            found.append((version, "lite" not in mid, mid))
    found.sort(reverse=True)
    return found[0][2] if found else None


def _chat(messages, max_tokens=500):
    """Запрос ответа с автоматической заменой модели и повтором. Возвращает текст."""
    last = None
    for attempt in range(3):
        try:
            data = _call("/chat/completions", {"model": STATS["model"], "messages": messages,
                                                "max_tokens": max_tokens, "temperature": 0.4})
            return str(data["choices"][0]["message"]["content"] or "")
        except AIError as e:
            last = e
            if e.code == 404 or (e.code == 400 and "model" in e.text.lower() and "key" not in e.text.lower()):
                try:  # модель снята с поддержки или названа неверно: ищем актуальную
                    new = find_model(exclude=STATS["model"])
                except AIError:
                    new = None
                if not new:
                    break
                STATS["model"] = new
                STATS["switched"] += 1
                continue
            if e.code in ("net", 429, 500, 502, 503, 504):
                time.sleep(0.6)  # перегрузка или обрыв: одна повторная попытка
                continue
            break
        except (KeyError, IndexError, TypeError, ValueError) as e:
            last = AIError("format", "неожиданный ответ сервиса: %s" % e)
            break
    raise last or AIError("unknown", "нет ответа")


def _record(ok, started, error=""):
    STATS["last_ms"] = int((time.time() - started) * 1000)
    if ok:
        STATS["ok"] += 1
        STATS["last_ok"] = int(time.time())
        STATS["last_error"] = ""
    else:
        STATS["fail"] += 1
        STATS["last_error"] = error[:200]


def ai_remote(history, msg):
    """Свободный вопрос -> бесплатный ИИ. Любая ошибка = None (отвечает локальный режим)."""
    if not AI_KEY:
        return None
    messages = [{"role": "system", "content": AI_SYSTEM}]
    for h in history:
        role = "assistant" if h.get("role") == "assistant" else "user"
        text = str(h.get("text", ""))[:1500].strip()
        if text:
            messages.append({"role": role, "content": text})
    messages.append({"role": "user", "content": msg})
    started = time.time()
    try:
        txt = ai_clean(_chat(messages))[:2000]
    except AIError as e:
        _record(False, started, str(e))
        print("[AI] Ошибка:", e)
        return None
    _record(bool(txt), started, "" if txt else "пустой ответ")
    return txt or None


def ai_selftest():
    """Проверка ключа и модели. Возвращает (получилось ли, понятное сообщение)."""
    if not AI_KEY:
        return False, "ключ не задан, работает локальный режим"
    hints = {400: "ключ неверный: скопируйте его заново целиком, без лишних символов в начале",
             401: "ключ неверный или отозван", 403: "у ключа нет доступа к этой модели",
             404: "модель не найдена и актуальную подобрать не удалось", 429: "исчерпан бесплатный лимит, подождите минуту",
             "net": "нет связи с сервисом (интернет, VPN или фаервол)"}
    started = time.time()
    try:
        _chat([{"role": "user", "content": "Привет"}], max_tokens=5)
    except AIError as e:
        _record(False, started, str(e))
        return False, "ошибка %s: %s" % (e.code, hints.get(e.code, e.text[:120]))
    _record(True, started)
    note = " (модель заменена автоматически на %s)" % STATS["model"] if STATS["switched"] else ""
    return True, "ключ работает, ответ за %d мс%s" % (STATS["last_ms"], note)


def ai_status():
    """Сводка для админ-панели."""
    ago = int(time.time() - STATS["last_ok"]) if STATS["last_ok"] else None
    return {"enabled": bool(AI_KEY), "provider": AI_LABEL, "model": STATS["model"], "ok": STATS["ok"],
            "fail": STATS["fail"], "last_error": STATS["last_error"], "last_ok_seconds_ago": ago,
            "last_ms": STATS["last_ms"], "switched": STATS["switched"]}
