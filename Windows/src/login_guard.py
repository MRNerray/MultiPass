"""Защита входа: лимит попыток и журнал попыток в машинно-привязанном файле.

Файл data/security.json шифруется AES-256-GCM ключом, выведенным из
идентификатора машины (MachineGuid / machine-id) и подписывается тегом GCM.
Удаление или повреждение файла при существующем сейфе считается попыткой
обхода блокировки: состояние пересоздаётся с блокировкой на 30 секунд.
"""
import base64
import hashlib
import json
import os
import platform
import subprocess
import threading
import time
import uuid

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from paths import DATA, VAULT_FILE, restrict_permissions

SECURITY_FILE = os.path.join(DATA, "security.json")
MAX_ATTEMPTS_LOG = 100
MAX_ATTEMPTS = 5
BASE_DELAY = 30
_LOCK = threading.RLock()
_AAD = b"MultiPass-security-v2"


def _machine_id():
    try:
        if os.name == "nt":
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
                value, _ = winreg.QueryValueEx(key, "MachineGuid")
                if value:
                    return str(value)
        else:
            for path in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
                try:
                    with open(path, encoding="utf-8") as f:
                        value = f.read().strip()
                    if value:
                        return value
                except OSError:
                    pass
    except Exception:
        pass
    return "%s|%s" % (platform.node(), uuid.getnode())


def _key():
    return hashlib.sha256(b"MultiPass security state v2|" + _machine_id().encode("utf-8")).digest()


def _machine_tag():
    return hashlib.sha256(b"MultiPass machine tag v3|" + _machine_id().encode("utf-8")).hexdigest()


def _encrypt(state):
    nonce = os.urandom(12)
    cipher = AESGCM(_key()).encrypt(nonce, json.dumps(state, ensure_ascii=False).encode("utf-8"), _AAD)
    return {"v": 3, "machine": _machine_tag(), "blob": base64.b64encode(nonce + cipher).decode("ascii")}


def _decrypt(raw):
    if not isinstance(raw, dict) or "blob" not in raw:
        return None
    try:
        blob = base64.b64decode(raw["blob"], validate=True)
        if len(blob) < 12 + 16:
            return None
        plain = AESGCM(_key()).decrypt(blob[:12], blob[12:], _AAD)
        data = json.loads(plain.decode("utf-8"))
        return data if isinstance(data, dict) else None
    except (InvalidTag, ValueError, Exception):
        return None


def _fresh_tamper_state(now):
    delay = BASE_DELAY
    return {"fails": MAX_ATTEMPTS, "locked_until": now + delay, "last_fail": now,
            "attempts": [{"at": now, "ok": False, "tamper": True}], "tampered": True}


def _write(state):
    try:
        os.makedirs(DATA, exist_ok=True)
        payload = json.dumps(_encrypt(state), ensure_ascii=False)
        tmp = SECURITY_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(payload)
        restrict_permissions(tmp)
        os.replace(tmp, SECURITY_FILE)
        restrict_permissions(SECURITY_FILE)
    except OSError:
        pass


def _read_ex():
    """Возвращает (state, status): ok / missing / moved / tampered."""
    try:
        with open(SECURITY_FILE, encoding="utf-8") as f:
            raw = json.load(f)
    except FileNotFoundError:
        return None, "missing"
    except OSError:
        return None, "missing"
    except ValueError:
        return None, "tampered"
    if not isinstance(raw, dict):
        return None, "tampered"
    # Миграция старого открытого security.json (без подписи/шифрования).
    if "blob" not in raw and any(k in raw for k in ("fails", "locked_until", "attempts")):
        state = {"fails": int(raw.get("fails") or 0), "locked_until": float(raw.get("locked_until") or 0),
                 "last_fail": float(raw.get("last_fail") or 0), "attempts": raw.get("attempts") if isinstance(raw.get("attempts"), list) else []}
        _write(state)
        return state, "ok"
    if "blob" not in raw:
        return None, "tampered"
    machine = raw.get("machine")
    if machine is not None and machine != _machine_tag():
        # Файл перенесён с другого компьютера: не блокируем вход, пересоздаём состояние.
        return None, "moved"
    state = _decrypt(raw)
    if state is None:
        if machine is None:
            # Старый v2 без метки машины: скорее всего файл с другого ПК.
            return None, "moved"
        return None, "tampered"
    if machine is None:
        try:
            _write(state)  # мягкая миграция v2 -> v3 с меткой машины
        except Exception:
            pass
    return state, "ok"


def _read():
    """Совместимый враппер: (state, ok)."""
    state, status = _read_ex()
    return state, status == "ok"


def _load(now=None):
    """Загружает состояние. Перенос на другой ПК не блокирует вход; повреждение
    зашифрованного файла на той же машине считается попыткой обхода."""
    now = time.time() if now is None else now
    state, status = _read_ex()
    if status == "ok":
        return state
    if not os.path.isfile(VAULT_FILE):
        return {}
    if status in ("missing", "moved"):
        # security.json мог не скопироваться вместе с сейфом или принадлежать другому ПК.
        fresh = {}
        _write(fresh)
        return fresh
    state = _fresh_tamper_state(now)
    _write(state)
    return state


def locked_for(now=None):
    now = time.time() if now is None else now
    with _LOCK:
        data = _load(now)
        until = float(data.get("locked_until") or 0)
        return max(0.0, until - now)


def register_failure(max_attempts=MAX_ATTEMPTS, base_delay=BASE_DELAY, now=None):
    now = time.time() if now is None else now
    with _LOCK:
        data = _load(now)
        fails = int(data.get("fails") or 0) + 1
        locked_until = float(data.get("locked_until") or 0)
        delay = 0
        if fails >= max_attempts:
            delay = min(900, base_delay * (2 ** max(0, fails - max_attempts)))
            locked_until = max(locked_until, now + delay)
        data.update({"fails": fails, "locked_until": locked_until, "last_fail": now, "tampered": False})
        _write(data)
        return fails, delay


def reset():
    with _LOCK:
        data = _load()
        if data is not None:
            data.update({"fails": 0, "locked_until": 0, "tampered": False})
            _write(data)


def record_attempt(ok, now=None):
    now = time.time() if now is None else now
    with _LOCK:
        data = _load(now)
        attempts = data.get("attempts")
        if not isinstance(attempts, list):
            attempts = []
        attempts.append({"at": now, "ok": bool(ok)})
        data["attempts"] = attempts[-MAX_ATTEMPTS_LOG:]
        _write(data)


def failed_attempts(limit=50):
    with _LOCK:
        data = _load()
    attempts = data.get("attempts")
    if not isinstance(attempts, list):
        return []
    out = [a for a in attempts if isinstance(a, dict) and not a.get("ok")]
    return list(reversed(out))[:limit]


def failures():
    with _LOCK:
        return int(_load().get("fails") or 0)
