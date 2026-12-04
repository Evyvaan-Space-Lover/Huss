from datetime import datetime, timedelta, timezone

_blocked_until = None
_block_reason = None


class QuotaExhausted(Exception):
    pass


def is_quota_error(error):
    status = getattr(error, "status_code", None)

    if status == 402:
        return True

    return "error code: 402" in str(error).lower()


def mark_quota_exhausted(error=None):
    global _blocked_until, _block_reason

    now = datetime.now(timezone.utc)

    tomorrow = now.date() + timedelta(days=1)

    _blocked_until = datetime.combine(
        tomorrow,
        datetime.min.time(),
        tzinfo=timezone.utc
    )

    _block_reason = str(error or "Provider returned HTTP 402")

    print("Huss AI quota exhausted. " "Requests paused until:", _blocked_until.isoformat())


def quota_blocked():
    global _blocked_until, _block_reason

    if _blocked_until is None:
        return False

    if datetime.now(timezone.utc) >= _blocked_until:
        _blocked_until = None
        _block_reason = None

        print("Huss AI quota cooldown ended.")

        return False

    return True


def ensure_ai_available():
    if quota_blocked():
        raise QuotaExhausted(
            "Hack Club AI returned HTTP 402. "
            f"AI requests are paused until "
            f"{_blocked_until.isoformat()} UTC."
        )


def quota_status():
    return {
        "blocked": quota_blocked(),
        "blocked_until": (
            _blocked_until.isoformat()
            if _blocked_until else None
        ),
        "reason": _block_reason
    }
