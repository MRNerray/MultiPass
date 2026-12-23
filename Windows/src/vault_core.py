import json
import os
import shutil

from crypto import HEADER, MAGIC_EXPORT, MAGIC_VAULT, _open, _seal
from paths import BACKUP_FILE, BACKUPS, BASE, DATA, ICON_PATH, LEGACY_FILE, NAME_FILE, VAULT_FILE
from services import SERVICES


def _hide(path):
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(str(path), 0x2)
        except Exception:
            pass


def _decode(raw):
    try:
        entries = json.loads(raw.decode("utf-8")).get("entries", []) if raw is not None else None
        if not isinstance(entries, list):
            return None
        return [[str(x) for x in e] for e in entries if isinstance(e, list) and len(e) == 3]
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
    return json.dumps({"version": 1, "entries": entries}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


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
