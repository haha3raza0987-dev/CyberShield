"""Измерение точности анализатора.  Запуск:  python -m tests.evaluate

Считает, сколько мошеннических сообщений система пометила (подозрительно или опасно)
и сколько честных сообщений она по ошибке пометила. Живая проверка сайтов отключена,
чтобы результат не зависел от интернета: измеряется только анализ текста и ссылок.
"""
import os
import sys

os.environ["LIVE_CHECK"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.analyzer import analyze  # noqa: E402
from app.database import init_db  # noqa: E402
from tests.dataset import LEGIT, SCAM  # noqa: E402


def run(verbose=True):
    init_db()
    missed = [(t, analyze(t)) for t in SCAM]
    missed = [(t, r) for t, r in missed if r["level"] == "safe"]
    flagged = [(t, analyze(t)) for t in LEGIT]
    flagged = [(t, r) for t, r in flagged if r["level"] != "safe"]
    danger_hits = sum(1 for t in SCAM if analyze(t)["level"] == "danger")
    stats = {
        "scam_total": len(SCAM), "scam_caught": len(SCAM) - len(missed), "scam_danger": danger_hits,
        "legit_total": len(LEGIT), "legit_false_alarm": len(flagged),
    }
    if verbose:
        print("Мошеннических сообщений:  %d, поймано (подозрительно/опасно): %d (%.0f%%), из них «опасно»: %d"
              % (stats["scam_total"], stats["scam_caught"], 100 * stats["scam_caught"] / stats["scam_total"], danger_hits))
        print("Честных сообщений:        %d, ошибочно помечено: %d (%.0f%%)"
              % (stats["legit_total"], stats["legit_false_alarm"], 100 * stats["legit_false_alarm"] / stats["legit_total"]))
        for t, r in missed:
            print("  ПРОПУЩЕНО (счёт %d): %s" % (r["score"], t[:90]))
        for t, r in flagged:
            print("  ЛОЖНАЯ ТРЕВОГА (счёт %d, %s): %s" % (r["score"], r["level"], t[:90]))
    return stats


if __name__ == "__main__":
    run()
