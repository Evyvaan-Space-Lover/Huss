import sqlite3
from datetime import datetime, timedelta, timezone
from threading import RLock

from core.storage import get_database_path

DB_PATH = get_database_path()
_lock = RLock()


class QuotaExhausted(Exception):
    pass


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH, timeout=20)


def _initialize():
    with _connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS quota_state (id INTEGER PRIMARY KEY CHECK (id = 1), blocked_until TEXT, reason TEXT)")
        db.execute("INSERT OR IGNORE INTO quota_state (id, blocked_until, reason) VALUES (1, NULL, NULL)")


def _read():
    _initialize()
    with _connect() as db:
        return db.execute("SELECT blocked_until, reason FROM quota_state WHERE id = 1").fetchone()


def is_quota_error(error):
    if getattr(error, "status_code", None) == 402:
        return True
    response = getattr(error, "response", None)
    if getattr(response, "status_code", None) == 402:
        return True
    return "error code: 402" in str(error).lower()


def mark_quota_exhausted(error=None):
    tomorrow = datetime.now(timezone.utc).date() + timedelta(days=1)
    reset = datetime.combine(tomorrow, datetime.min.time(), tzinfo=timezone.utc)
    with _lock:
        _initialize()
        with _connect() as db:
            db.execute("UPDATE quota_state SET blocked_until = ?, reason = ? WHERE id = 1", (reset.isoformat(), str(error or "Provider returned HTTP 402")[:500]))
    print("Huss AI quota exhausted until:", reset.isoformat())


def quota_blocked():
    with _lock:
        row = _read()
        if not row or not row[0]:
            return False
        try:
            reset = datetime.fromisoformat(row[0])
        except ValueError:
            return False
        if datetime.now(timezone.utc) >= reset:
            with _connect() as db:
                db.execute("UPDATE quota_state SET blocked_until = NULL, reason = NULL WHERE id = 1")
            print("Huss AI quota cooldown ended.")
            return False
        return True


def ensure_ai_available():
    if quota_blocked():
        row = _read()
        raise QuotaExhausted(f"AI quota exhausted. Requests resume after {row[0]} UTC.")


def quota_status():
    blocked = quota_blocked()
    row = _read()
    return {"blocked": blocked, "blocked_until": row[0] if blocked else None, "reason": row[1] if blocked else None}
