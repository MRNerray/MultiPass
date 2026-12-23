import csv
import io
import os
import time

import vault_core


def _read_text(path):
    for enc in ("utf-8-sig", "utf-8", "cp1251", "latin-1"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    return ""


def _get(row, *names):
    for name in names:
        for k, v in row.items():
            if k and k.strip().lower() == name:
                return (v or "").strip()
    return ""


def parse_csv(path):
    """Читает CSV из Chrome/Edge/Firefox/Bitwarden/KeePass и возвращает записи MultiPass."""
    text = _read_text(path)
    if not text.strip():
        return []
    sample = text[:4096]
    delimiter = ","
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
    except Exception:
        pass
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    now = time.time()
    entries = []
    for row in reader:
        row = {str(k).strip(): v for k, v in row.items() if k}
        etype = _get(row, "type").lower()
        if etype and etype not in ("login", "password", "web", "website"):
            # заметки/карты Bitwarden пока пропускаем
            if etype in ("note", "securenote"):
                title = _get(row, "name", "title")
                notes = _get(row, "notes", "note")
                if title or notes:
                    e = vault_core.new_entry(title or "Заметка", "", "", now, entry_type="note")
                    e["notes"] = notes
                    entries.append(e)
            continue
        service = _get(row, "name", "title", "account", "origin") or ""
        login = _get(row, "username", "login", "login_username", "login name", "user") or ""
        password = _get(row, "password", "login_password") or ""
        url = _get(row, "url", "uri", "login_uri", "website", "web site", "site") or ""
        notes = _get(row, "notes", "note", "comments", "comment") or ""
        folder = _get(row, "folder", "group", "grouping", "category")
        totp = _get(row, "totp", "login_totp")
        if not service and url:
            service = url
        if not (service or login or password):
            continue
        e = vault_core.new_entry(service or "Без названия", login, password, now)
        e["url"] = url
        e["notes"] = notes
        if folder:
            e["tags"] = [t.strip() for t in folder.split(",") if t.strip()]
        e["totp"] = totp
        fav = _get(row, "favorite")
        e["favorite"] = fav.lower() in ("1", "true", "yes", "да")
        entries.append(e)
    return vault_core.normalize_entries(entries)
