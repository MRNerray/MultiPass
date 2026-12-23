import json
import os
import time

from paths import DATA

SECURITY_FILE = os.path.join(DATA, "security.json")
MAX_ATTEMPTS_LOG = 100


def _load():
    try:
        with open(SECURITY_FILE, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data):
    try:
        os.makedirs(DATA, exist_ok=True)
        tmp = SECURITY_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, SECURITY_FILE)
    except OSError:
        pass


def locked_for(now=None):
    now = time.time() if now is None else now
    data = _load()
    until = float(data.get("locked_until") or 0)
    return max(0.0, until - now)


def register_failure(max_attempts=5, base_delay=30, now=None):
    now = time.time() if now is None else now
    data = _load()
    fails = int(data.get("fails") or 0) + 1
    locked_until = float(data.get("locked_until") or 0)
    delay = 0
    if fails >= max_attempts:
        delay = min(900, base_delay * (2 ** max(0, fails - max_attempts)))
        locked_until = max(locked_until, now + delay)
    data.update({"fails": fails, "locked_until": locked_until, "last_fail": now})
    _save(data)
    return fails, delay


def reset():
    data = _load()
    if data:
        data.update({"fails": 0, "locked_until": 0})
        _save(data)


def record_attempt(ok, now=None):
    now = time.time() if now is None else now
    data = _load()
    attempts = data.get("attempts")
    if not isinstance(attempts, list):
        attempts = []
    attempts.append({"at": now, "ok": bool(ok)})
    data["attempts"] = attempts[-MAX_ATTEMPTS_LOG:]
    _save(data)


def failed_attempts(limit=50):
    data = _load()
    attempts = data.get("attempts")
    if not isinstance(attempts, list):
        return []
    out = [a for a in attempts if isinstance(a, dict) and not a.get("ok")]
    return list(reversed(out))[:limit]


def failures():
    return int(_load().get("fails") or 0)
