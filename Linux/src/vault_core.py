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
ENTRY_TYPES = ["password", "note", "card", "document", "api", "ssh", "license"]
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
MAX_ATTACHMENTS_TOTAL = 25 * 1024 * 1024
MAX_HISTORY = 20
MAX_TRASH = 200
BACKUP_KEEP = 10


def _hide(path):
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(str(path), 0x2)
        except Exception:
            pass


def new_entry(service, login, password, now=None, entry_type="password"):
    now = time.time() if now is None else now
    etype = entry_type if entry_type in ENTRY_TYPES else "password"
    return {
        "id": secrets.token_hex(8),
        "type": etype,
        "service": str(service or ""),
        "login": str(login or ""),
        "password": str(password or ""),
        "url": "",
        "category": "other",
        "folder": "",
        "tags": [],
        "notes": "",
        "totp": "",
        "attachments": [],
        "history": [],
        "favorite": False,
        "pinned": False,
        "created": now,
        "updated": now,
        "password_changed": now,
    }


def normalize_entry(raw, now=None):
    now = time.time() if now is None else now
    if isinstance(raw, dict):
        etype = raw.get("type") if raw.get("type") in ENTRY_TYPES else ("note" if raw.get("type") == "note" else "password")
        base = new_entry(raw.get("service", ""), raw.get("login", ""), raw.get("password", ""), now, etype)
        for key in ("id", "category", "notes", "totp", "url", "folder", "created", "updated", "password_changed", "deleted_at", "breach"):
            if key in raw and raw[key] is not None:
                base[key] = raw[key]
        try:
            base["breach"] = max(0, int(base.get("breach") or 0))
        except (TypeError, ValueError):
            base["breach"] = 0
        if base.get("category") not in CATEGORIES:
            base["category"] = "other"
        base["folder"] = str(base.get("folder") or "").strip()[:64]
        if base.get("deleted_at") is not None:
            try:
                base["deleted_at"] = float(base["deleted_at"])
            except (TypeError, ValueError):
                base["deleted_at"] = now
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
        base["url"] = str(base.get("url") or "")
        base["favorite"] = bool(raw.get("favorite", False))
        base["pinned"] = bool(raw.get("pinned", False))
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


def entry_key(e):
    """Ключ дедупликации: тип, сервис, логин, пароль (и текст заметки для заметок)."""
    if e.get("type") == "note":
        return ("note", str(e.get("service", "")).strip().lower(), str(e.get("notes", "")).strip())
    return (
        "password",
        str(e.get("service", "")).strip().lower(),
        str(e.get("login", "")).strip().lower(),
        str(e.get("password", "")),
    )


def dedupe_entries(entries, existing=None):
    seen = {entry_key(e) for e in (existing or [])}
    added, skipped = [], 0
    for e in entries:
        k = entry_key(e)
        if k in seen:
            skipped += 1
            continue
        seen.add(k)
        added.append(e)
    return added, skipped


def can_merge_duplicate(new_entry_obj, old):
    """True, если новая запись отличается от старой только служебными/новыми полями."""
    return entry_key(new_entry_obj) == entry_key(old)


def _decode_all(raw):
    """Возвращает dict(entries, trash) или None."""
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
        trash_raw = payload.get("trash", [])
        trash = normalize_entries(trash_raw if isinstance(trash_raw, list) else [])
        return {"entries": normalized, "trash": trash[:MAX_TRASH]}
    except Exception:
        return None


def _load_blob_all(path, password, magic):
    try:
        with open(path, "rb") as f:
            blob = f.read()
    except OSError:
        return None
    return _decode_all(_open(password, blob, magic))


def _load_blob(path, password, magic):
    data = _load_blob_all(path, password, magic)
    return None if data is None else data["entries"]


vault_exists = lambda: os.path.isfile(VAULT_FILE)
legacy_exists = lambda: os.path.isfile(LEGACY_FILE)


def load_all(password):
    return _load_blob_all(VAULT_FILE, password, MAGIC_VAULT)


def load_entries(password):
    data = load_all(password)
    return None if data is None else data["entries"]


def load_trash(password):
    data = load_all(password)
    return [] if data is None else data["trash"]


def load_legacy():
    try:
        with open(LEGACY_FILE, encoding="utf-8-sig") as f:
            lines = [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        return "", []
    return (lines[0] if lines else ""), [x.split("|") for x in lines[1:] if x.count("|") == 2]


def _blob(entries, trash=None):
    payload = {"version": 2, "entries": normalize_entries(entries)}
    if trash:
        payload["trash"] = normalize_entries(trash)[:MAX_TRASH]
    else:
        payload["trash"] = []
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _rotate_backups():
    """Ротация резервных копий: оставляет BACKUP_KEEP последних снимков."""
    if not os.path.isfile(VAULT_FILE):
        return
    try:
        os.makedirs(BACKUPS, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        target = os.path.join(BACKUPS, f"multipass-{stamp}.bak")
        shutil.copy2(VAULT_FILE, target)
        _hide(target)
    except OSError:
        pass
    try:
        items = []
        for name in os.listdir(BACKUPS):
            if name.startswith("multipass-") and name.endswith(".bak"):
                full = os.path.join(BACKUPS, name)
                try:
                    items.append((os.path.getmtime(full), full))
                except OSError:
                    pass
        items.sort(reverse=True)
        for _, full in items[BACKUP_KEEP:]:
            try:
                os.remove(full)
            except OSError:
                pass
    except OSError:
        pass


def list_backups():
    out = []
    try:
        for name in os.listdir(BACKUPS):
            if name.startswith("multipass-") and name.endswith(".bak"):
                full = os.path.join(BACKUPS, name)
                try:
                    out.append({"name": name, "size": os.path.getsize(full), "mtime": os.path.getmtime(full)})
                except OSError:
                    pass
    except OSError:
        pass
    out.sort(key=lambda x: x["mtime"], reverse=True)
    return out


def restore_backup(name, password):
    """Восстанавливает сейф из резервной копии (проверяет пароль)."""
    name = os.path.basename(str(name or ""))
    if not (name.startswith("multipass-") and name.endswith(".bak")):
        return None
    full = os.path.join(BACKUPS, name)
    data = _load_blob_all(full, password, MAGIC_VAULT)
    if data is None:
        return None
    save_entries(password, data["entries"], data["trash"], _skip_backup=True)
    return data


def save_entries(password, entries, trash=None, cleanup_legacy=False, _skip_backup=False):
    if trash is None:
        data = load_all(password)
        trash = data["trash"] if data else []
    blob = _seal(password, _blob(entries, trash), MAGIC_VAULT)
    if os.path.isfile(VAULT_FILE):
        if not _skip_backup:
            _rotate_backups()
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
