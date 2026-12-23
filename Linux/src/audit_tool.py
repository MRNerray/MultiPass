import time

from passwords import strength_key

OLD_DAYS = 180
SHORT_LEN = 10


def analyze(entries, now=None, old_days=OLD_DAYS):
    now = time.time() if now is None else now
    real = [e for e in entries if e.get("type") != "note"]
    total = len(real)
    if not total:
        return {"total": 0, "weak": 0, "reused": 0, "old": 0, "short": 0, "score": 100, "issues": [], "good": True}
    pwd_count = {}
    for entry in entries:
        if entry.get("type") == "note":
            continue
        pwd = entry.get("password", "")
        if pwd:
            pwd_count[pwd] = pwd_count.get(pwd, 0) + 1
    weak = reused = old_count = short = 0
    issues = []
    for index, entry in enumerate(entries):
        if entry.get("type") == "note":
            continue
        password = entry.get("password", "")
        codes, details = [], {}
        if password and strength_key(password) in ("low", "medium"):
            weak += 1; codes.append("weak")
        count = pwd_count.get(password, 0)
        if password and count > 1:
            reused += 1; codes.append("reused"); details["reuse_count"] = count
        stamp = entry.get("password_changed") or entry.get("updated") or entry.get("created") or now
        age_days = int(max(0, (now - float(stamp)) // 86400))
        if age_days >= old_days:
            old_count += 1; codes.append("old"); details["days"] = age_days
        if password and len(password) < SHORT_LEN:
            short += 1; codes.append("short")
        if codes:
            issues.append({"index": index, "service": entry.get("service", ""), "login": entry.get("login", ""), "codes": codes, **details})
    penalty = weak * 12 + reused * 8 + old_count * 4 + short * 6
    score = max(0, min(100, 100 - penalty))
    return {"total": total, "weak": weak, "reused": reused, "old": old_count, "short": short, "score": score, "issues": issues, "good": not issues}


def reminders(entries, days, now=None):
    """Записи с паролем, не менявшимся дольше days дней (0 — выключено)."""
    if not days or days <= 0:
        return []
    now = time.time() if now is None else now
    out = []
    for index, entry in enumerate(entries):
        if entry.get("type") == "note" or not entry.get("password"):
            continue
        stamp = entry.get("password_changed") or entry.get("updated") or entry.get("created") or now
        age_days = int(max(0, (now - float(stamp)) // 86400))
        if age_days >= days:
            out.append({"index": index, "service": entry.get("service", ""), "login": entry.get("login", ""), "days": age_days})
    return out
