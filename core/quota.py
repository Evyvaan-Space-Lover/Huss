from datetime import datetime, timedelta, timezone
from threading import RLock

_lock = RLock()
_blocked_until = None
_block_reason = None


class QuotaExhausted(Exception):
    pass


def is_quota_error(error):
    status = getattr(error, "status_code", None)

    if status == 402:
        return True

    response = getattr(error, "response", None)

    if getattr(response, "status_code", None) == 402:
        return True

    return "error code: 402" in str(error).lower()


def mark_quota_exhausted(error=None):
    global _blocked_until, _block_reason

    now = datetime.now(timezone.utc)
    tomorrow = now.date() + timedelta(days=1)

    reset = datetime.combine(tomorrow, datetime.min.time(),tzinfo=timezone.utc)

    with _lock:
        _blocked_until = reset
        _block_reason = str(
            error or "Provider returned HTTP 402")[:500]

    print("Huss AI quota exhausted. " "AI requests paused until:",reset.isoformat())


def quota_blocked():
    global _blocked_until, _block_reason

    with _lock:
        if _blocked_until is None:
            return False

        if datetime.now(timezone.utc) >= _blocked_until:
            _blocked_until = None
            _block_reason = None

            print("Huss AI quota cooldown ended.")
            return False

        return True


def ensure_ai_available():
    with _lock:
        if (
            _blocked_until is not None
            and datetime.now(timezone.utc) < _blocked_until
        ):
            raise QuotaExhausted(
                "Hack Club AI returned HTTP 402. "
                f"Requests resume after "
                f"{_blocked_until.isoformat()} UTC."
            )

    # Clears an expired cooldown.
    quota_blocked()


def quota_status():
    blocked = quota_blocked()

    with _lock:
        return {
            "blocked": blocked,
            "blocked_until": (
                _blocked_until.isoformat()
                if _blocked_until else None
            ),
            "reason": _block_reason}
