import hashlib
import hmac
import json
import os
import threading
import time

from crypto import _open, _seal
from paths import DATA, restrict_permissions

JOURNAL_FILE = os.path.join(DATA, "journal.dat")
MAGIC = b"MPJ4"
MAX_EVENTS = 1000
_lock = threading.Lock()
last_integrity_ok = True


def _key(password):
    return bytearray(hashlib.sha256(b"MultiPass-journal-chain|" + str(password).encode("utf-8")).digest())


def _mac(key, item):
    body = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hmac.new(bytes(key), body, hashlib.sha256).hexdigest()


def _chain(password, events):
    key = _key(password)
    try:
        out, prev = [], "0" * 64
        for index, event in enumerate(list(events or [])[-MAX_EVENTS:]):
            item = dict(event) if isinstance(event, dict) else {"at": time.time(), "kind": "event", "text": str(event), "meta": {}}
            item.pop("mac", None)
            item["seq"] = index
            item["prev"] = prev
            item["mac"] = _mac(key, item)
            prev = item["mac"]
            out.append(item)
        return out, prev
    finally:
        for i in range(len(key)):
            key[i] = 0


def _verify(password, events, head=None):
    key = _key(password)
    try:
        prev = "0" * 64
        for index, item in enumerate(events):
            if not isinstance(item, dict) or item.get("seq") != index or item.get("prev") != prev:
                return False
            mac = item.get("mac")
            copy = {k: v for k, v in item.items() if k != "mac"}
            if not isinstance(mac, str) or not hmac.compare_digest(mac, _mac(key, copy)):
                return False
            prev = mac
        if head is not None and head != prev:
            return False
        return True
    except Exception:
        return False
    finally:
        for i in range(len(key)):
            key[i] = 0


def load(password):
    global last_integrity_ok
    last_integrity_ok = True
    try:
        with open(JOURNAL_FILE, "rb") as f:
            blob = f.read()
    except OSError:
        return []
    raw = _open(password, blob, MAGIC)
    if raw is None:
        # Старый журнал MPJ3 читается для миграции.
        raw = _open(password, blob, b"MPJ3")
    if raw is None:
        return []
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception:
        last_integrity_ok = False
        return []
    if isinstance(data, dict):
        events = data.get("events") if isinstance(data.get("events"), list) else []
        head = data.get("head")
        if not _verify(password, events, head):
            last_integrity_ok = False
        return events
    events = data if isinstance(data, list) else []
    # Миграция старого списка событий: перестраиваем цепочку.
    save(password, events)
    return load(password)


def save(password, events):
    chained, head = _chain(password, events)
    payload = json.dumps({"v": 2, "events": chained, "head": head}, ensure_ascii=False).encode("utf-8")
    blob = _seal(password, payload, MAGIC)
    try:
        os.makedirs(DATA, exist_ok=True)
        tmp = JOURNAL_FILE + ".tmp"
        with open(tmp, "wb") as f:
            f.write(blob)
        restrict_permissions(tmp)
        os.replace(tmp, JOURNAL_FILE)
        restrict_permissions(JOURNAL_FILE)
    except OSError:
        pass


def add(password, kind, text, meta=None):
    if not password:
        return
    with _lock:
        events = load(password)
        events.append({"at": time.time(), "kind": str(kind), "text": str(text), "meta": meta or {}})
        save(password, events)


def recent(password, limit=200):
    events = load(password)
    return list(reversed(events))[:max(1, int(limit or 200))]


def verify(password):
    return bool(load(password) is not None and last_integrity_ok)
