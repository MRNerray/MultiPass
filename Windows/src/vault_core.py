import copy
import json
import os
import secrets
import shutil
import time

from crypto import HEADER, MAGIC_EXPORT, MAGIC_VAULT, _open, _seal
from paths import BACKUP_FILE, BACKUPS, BASE, DATA, ICON_PATH, LEGACY_FILE, NAME_FILE, VAULT_FILE
from services import SERVICES

CATEGORIES = [
    "other", "work", "personal", "finance", "social",
    "email", "games", "shopping", "entertainment", "education",
]
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
MAX_ATTACHMENTS_TOTAL = 25 * 1024 * 1024
MAX_HISTORY = 20


def _hide(path):
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(str(path), 0x2)
        except Exception:
            pass


def new_entry(service, login, password, now=None):
    now = time.time() if now is None else now
    return {
        "id": secrets.token_hex(8),
        "service": str(service or ""),
        "login": str(login or ""),
        "password": str(password or ""),
        "category": "other",
        "tags": [],
        "notes": "",
        "totp": "",
        "attachments": [],
        "history": [],
        "created": now,
        "updated": now,
        "password_changed": now,
    }


def normalize_entry(raw, now=None):
    now = time.time() if now is None else now
    if isinstance(raw, dict):
        base = new_entry(raw.get("service", ""), raw.get("login", ""), raw.get("password", ""), now)
        for key in ("id", "category", "notes", "totp", "created", "updated", "password_changed"):
            if key in raw and raw[key] is not None:
                base[key] = raw[key]
        if base.get("category") not in CATEGORIES:
            base["category"] = "other"
        tags = raw.get("tags", [])
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        base["tags"] = [str(t).strip() for t in tags if str(t).strip()] if isinstance(tags, list) else []
        attachments = raw.get("attachments", [])
        base["attachments"] = [a for a in attachments if isinstance(a, dict) and a.get("name")] if isinstance(attachments, list) else []
        history = raw.get("history", [])
        base["history"] = [h for h in history if isinstance(h, dict) and h.get("pwd") is not None] if isinstance(history, list) else []
        base["notes"] = str(base.get("notes") or "")
        base["totp"] = str(base.get("totp") or "")
        try:
            base["created"] = float(base.get("created") or now)
            base["updated"] = float(base.get("updated") or now)
            base["password_changed"] = float(base.get("password_changed") or base["updated"])
        except (TypeError, ValueError):
            base["created"] = base["updated"] = base["password_changed"] = now
        return base
    if isinstance(raw, list) and len(raw) >= 3:
        entry = new_entry(raw[0], raw[1], raw[2], now)
        if len(raw) > 3 and isinstance(raw[3], dict):
            entry = normalize_entry({**entry, **raw[3]}, now)
        return entry
    return None


def normalize_entries(entries, now=None):
    result = []
    for item in entries or []:
        item = normalize_entry(item, now)
        if item is not None:
            result.append(item)
    return result


def _decode(raw):
    try:
        payload = json.loads(raw.decode("utf-8")) if raw is not None else None
        if not isinstance(payload, dict):
            return None
        entries = payload.get("entries", [])
        if not isinstance(entries, list):
            return None
        normalized = normalize_entries(entries)
        if len(normalized) != len(entries):
            return None
        return normalized
    except Exception:
        return None


def _load_blob(path, password, magic):
    try:
        with open(path, "rb") as f:
            blob = f.read()
    except OSError:
        return None
    return _decode(_open(password, blob, magic))


vault_exists = lambda: os.path.isfile(VAULT_FILE)
legacy_exists = lambda: os.path.isfile(LEGACY_FILE)


def load_entries(password):
    return _load_blob(VAULT_FILE, password, MAGIC_VAULT)


def load_legacy():
    try:
        with open(LEGACY_FILE, encoding="utf-8-sig") as f:
            lines = [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        return "", []
    return (lines[0] if lines else ""), [x.split("|") for x in lines[1:] if x.count("|") == 2]


def _blob(entries):
    return json.dumps({"version": 2, "entries": normalize_entries(entries)}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def save_entries(password, entries, cleanup_legacy=False):
    blob = _seal(password, _blob(entries), MAGIC_VAULT)
    if os.path.isfile(VAULT_FILE):
        try:
            shutil.copy2(VAULT_FILE, BACKUP_FILE)
        except OSError:
            pass
    else:
        with open(BACKUP_FILE, "wb") as f:
            f.write(blob)
        _hide(BACKUP_FILE)
    tmp = VAULT_FILE + ".tmp"
    with open(tmp, "wb") as f:
        f.write(blob)
    os.replace(tmp, VAULT_FILE)
    _hide(VAULT_FILE)
    if cleanup_legacy and os.path.isfile(LEGACY_FILE):
        try:
            os.remove(LEGACY_FILE)
        except OSError:
            pass


def export_entries(path, password, entries):
    with open(path, "wb") as f:
        f.write(_seal(password, _blob(entries), MAGIC_EXPORT))
    _hide(path)


def import_entries(path, password):
    return _load_blob(path, password, MAGIC_EXPORT)
