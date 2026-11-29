"""QR-Shield: разбор содержимого QR-кода и (запасной) серверный декодер картинок.

Основной путь — браузер сам читает QR (BarcodeDetector). Если браузер не умеет, картинка
отправляется на /api/qr/decode, где её читает OpenCV (необязательная зависимость).
"""
from flask import Blueprint, jsonify, request

from ..analyzer.qr_checker import MAX_QR_LEN, analyze_qr
from ..database import log_check
from ..i18n import get_lang, t
from ..security import rate_ok

bp = Blueprint("qr_api", __name__)
MAX_IMAGE = 3 * 1024 * 1024  # 3 МБ

try:  # OpenCV нужен только для запасного серверного чтения картинок
    import cv2
    import numpy as np
except Exception:  # noqa: BLE001
    cv2 = np = None


@bp.post("/api/qr/check")
def api_qr_check():
    if not rate_ok("qr", 40, 60):
        return jsonify({"error": t("qr.srv.limit")}), 429
    data = request.get_json(silent=True) or {}
    res = analyze_qr(str(data.get("text", ""))[:MAX_QR_LEN], get_lang())
    if not res:
        return jsonify({"error": t("qr.srv.empty")}), 400
    log_check(res)  # сохраняются только оценка и причины, содержимое QR — нет
    return jsonify(res)


def _decode(raw):
    arr = np.frombuffer(raw, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return None
    det = cv2.QRCodeDetector()
    # пробуем исходный размер, затем увеличение/уменьшение: мелкие и крупные коды читаются по-разному
    for scale in (1.0, 0.5, 2.0, 0.3):
        im = img if scale == 1.0 else cv2.resize(img, None, fx=scale, fy=scale)
        text, _, _ = det.detectAndDecode(im)
        if text:
            return text
        gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        text, _, _ = det.detectAndDecode(cv2.equalizeHist(gray))
        if text:
            return text
    return None


@bp.post("/api/qr/decode")
def api_qr_decode():
    if not rate_ok("qrdec", 20, 60):
        return jsonify({"error": t("qr.srv.limit")}), 429
    if cv2 is None:
        return jsonify({"error": t("qr.srv.nodecoder"), "code": "no_decoder"}), 501
    try:
        request.max_content_length = MAX_IMAGE  # общий лимит сайта (64 КБ) мал для фото
    except Exception:  # noqa: BLE001
        pass
    raw = request.get_data(cache=False)[:MAX_IMAGE]
    if not raw:
        return jsonify({"error": t("qr.srv.noimg")}), 400
    text = _decode(raw)
    if not text:
        return jsonify({"error": t("qr.srv.notfound"), "code": "not_found"}), 404
    return jsonify({"text": text[:MAX_QR_LEN]})
