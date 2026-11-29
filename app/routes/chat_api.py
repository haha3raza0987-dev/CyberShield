"""API чата с AI-помощником «CyberShield».

Порядок ответа:
  1) в сообщении есть ссылка / номер / подозрительный текст -> считаем риск анализатором;
  2) срочные и фиксированные темы -> готовый локальный ответ;
  3) свободный вопрос -> внешний ИИ (если подключён);
  4) иначе -> локальный ответ по теме или подсказка.
"""
from urllib.parse import quote

from flask import Blueprint, jsonify, request

from ..analyzer import analyze
from ..chatbot.ai_client import ai_remote
from ..chatbot.config import A_CHECK, A_SOS, SUG_RU, SUG_TJ, TJ_RE
from ..chatbot.replies import intent_text, match_intent, verdict_text
from ..database import log_check
from ..security import rate_ok

bp = Blueprint("chat_api", __name__)


@bp.post("/api/chat")
def api_chat():
    if not rate_ok("chat", 25, 60):
        return jsonify({"reply": "Слишком много сообщений. Подождите минуту и спросите снова.",
                        "actions": [], "suggestions": []}), 429
    d = request.get_json(silent=True) or {}
    msg = str(d.get("message", "")).strip()[:1500]
    if not msg:
        return jsonify({"error": "empty"}), 400
    history = d.get("history") if isinstance(d.get("history"), list) else []
    history = [h for h in history[-8:] if isinstance(h, dict)]
    tj = bool(TJ_RE.search(msg))
    intent = match_intent(msg)
    res = analyze(msg)

    # 1) сообщение похоже на мошенническое / есть ссылка, номер, карта -> проверка нашим анализатором
    scan = None
    if res:
        strong = bool(res["urls"] or res["entities"]["phones"] or res["entities"]["cards"])
        asks = "?" in msg
        if strong or res["score"] >= 55 or (res["score"] >= 40 and not asks) \
                or (res["score"] >= 25 and not intent and len(msg) > 40):
            scan = res
    if scan:
        log_check(scan)  # сохраняется только оценка и причины, текст не хранится
        actions = [{"label": "🔍 Подробный разбор", "href": "/check?t=" + quote(msg[:600])}]
        if scan.get("hint"):
            actions.append({"label": "🚩 Сообщить о мошенниках",
                            "href": "/report?kind=%s&value=%s" % (scan["hint"]["kind"], quote(scan["hint"]["value"]))})
        ent = scan["entities"]
        if not scan.get("hint") and not scan["urls"] and ent["phones"]:
            actions.append({"label": "🚩 Сообщить об этом номере",
                            "href": "/report?kind=phone&value=" + quote(ent["phones"][0])})
        if scan["level"] == "danger":
            actions.append(A_SOS)
        return jsonify({"reply": verdict_text(scan), "actions": actions, "source": "scan",
                        "suggestions": ["Я уже ввёл данные", "Как распознать фишинг?"]})

    # 2) любой известный сценарий (звонок из банка, код из SMS, .apk, приз...) отвечает проверенный локальный текст:
    #    он быстрее, без выдумок и работает даже без интернета. ИИ получает только то, чего нет в сценариях.
    if intent:
        return jsonify({"reply": intent_text(intent, tj), "actions": intent["actions"],
                        "suggestions": SUG_TJ if (tj and intent["id"] in ("greet", "thanks")) else intent["sug"],
                        "source": "local"})

    # 3) свободный вопрос, которого нет в сценариях -> бесплатный ИИ (если подключён)
    ai = ai_remote(history, msg)
    if ai:
        return jsonify({"reply": ai, "actions": [], "suggestions": SUG_RU, "source": "ai"})

    # 4) ИИ нет или он не ответил -> подсказка
    fallback = ("Ман дар масъалаҳои амнияти интернетӣ кӯмак мекунам. **Истинод, SMS ё рақам**-ро фиристед — хатарро "
                "месанҷам. Ё аз саволҳои поёнӣ интихоб кунед.") if tj else \
               ("Я помогаю с безопасностью в интернете. Пришлите **ссылку, SMS или номер** — оценю риск. "
                "Или выберите вопрос ниже.")
    return jsonify({"reply": fallback, "actions": [A_CHECK], "suggestions": SUG_TJ if tj else SUG_RU,
                    "source": "local"})
