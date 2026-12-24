import json
import os
import threading
import time

from crypto import _open, _seal
from paths import DATA, restrict_permissions

JOURNAL_FILE = os.path.join(DATA, "journal.dat")
MAGIC = b"MPJ3"
MAX_EVENTS = 1000
_lock = threading.Lock()


def load(password):
    try:
        with open(JOURNAL_FILE, "rb") as f:
            blob = f.read()
    except OSError:
        return []
    raw = _open(password, blob, MAGIC)
    if raw is None:
        return []
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception:
        return []
    events = data if isinstance(data, list) else []
    if not blob.startswith(MAGIC):
        save(password, events)
    return events


def save(password, events):
    events = list(events or [])[-MAX_EVENTS:]
    blob = _seal(password, json.dumps(events, ensure_ascii=False).encode("utf-8"), MAGIC)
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
