"""API тренажёра «Распознай мошенника» и таблицы лидеров.

Баллы считает СЕРВЕР: он запоминает в сессии, какие вопросы выданы и как на них ответили.
Браузер присылает только имя, поэтому подделать результат (например, отправить «10 из 10») нельзя.
"""
import random
import re
import time

from flask import Blueprint, jsonify, request, session

from ..data.quiz import QUIZ, localized
from ..database import db
from ..i18n import get_lang, t
from ..security import rate_ok

bp = Blueprint("quiz_api", __name__)
GAME_SIZE = 10


@bp.get("/api/quiz")
def api_quiz():
    """Начало игры: выдаём 10 случайных вопросов и запоминаем их в сессии."""
    ids = random.sample(range(len(QUIZ)), GAME_SIZE)
    session["qz"] = {"ids": ids, "done": {}}
    lang = get_lang()
    return jsonify([{"id": i, "q": localized(i, lang)[0]} for i in ids])


@bp.post("/api/quiz/answer")
def api_quiz_answer():
    d = request.get_json(silent=True) or {}
    try:
        qid = int(d.get("id"))
        item = QUIZ[qid]
    except (TypeError, ValueError, IndexError):
        return jsonify({"error": "bad id"}), 400
    correct = bool(d.get("scam")) == item["scam"]
    game = session.get("qz")
    if game and qid in game["ids"]:
        # засчитывается только ПЕРВЫЙ ответ на каждый вопрос
        if str(qid) not in game["done"]:
            game["done"][str(qid)] = correct
            session["qz"] = game
        else:
            correct = game["done"][str(qid)]
    return jsonify({"correct": correct, "scam": item["scam"], "why": localized(qid, get_lang())[1]})


@bp.post("/api/quiz/score")
def api_quiz_score():
    if not rate_ok("score", 10, 600):
        return jsonify({"error": "limit"}), 429
    game = session.get("qz")
    if not game or len(game["done"]) < len(game["ids"]):
        return jsonify({"error": "Сначала ответьте на все вопросы игры"}), 400
    score = sum(1 for ok in game["done"].values() if ok)  # считает сервер, а не браузер
    session.pop("qz", None)                               # одна игра = одна запись в рейтинге
    d = request.get_json(silent=True) or {}
    anon = t("trn.js.anon")
    name = re.sub(r"[<>]", "", str(d.get("name", anon))).strip()[:20] or anon
    with db() as c:
        cur = c.execute("INSERT INTO leaderboard(ts,name,score) VALUES(?,?,?)", (int(time.time()), name, score))
        rid = cur.lastrowid
    return jsonify({"ok": True, "id": rid, "cert": score >= 7, "score": score})


@bp.get("/api/leaderboard")
def api_leaderboard():
    with db() as c:
        rows = c.execute("SELECT name,score FROM leaderboard ORDER BY score DESC, ts ASC LIMIT 10").fetchall()
    return jsonify([dict(r) for r in rows])
