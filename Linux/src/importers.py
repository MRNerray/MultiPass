import base64
import json
import os
import time
from defusedxml import ElementTree as ET
import zipfile

import csv_import
import vault_core


MAX_IMPORT_BYTES = 50 * 1024 * 1024
MAX_IMPORT_ENTRIES = 20000
MAX_ZIP_MEMBERS = 2000
MAX_ZIP_TOTAL = 200 * 1024 * 1024
MAX_ZIP_RATIO = 250

def _limit_entries(entries):
    return list(entries or [])[:MAX_IMPORT_ENTRIES]

def _safe_zip_name(name):
    text = str(name or "")
    if len(text) > 4096 or text.startswith(("/", "\\")) or ".." in text.replace("\\", "/").split("/"):
        return False
    if len(text) >= 2 and text[1] == ":":
        return False
    return True

def _check_zip(zf):
    infos = zf.infolist()
    if len(infos) > MAX_ZIP_MEMBERS:
        raise ImportErrorSafe("import_err_zip_bomb")
    total = 0
    for info in infos:
        if not _safe_zip_name(info.filename):
            raise ImportErrorSafe("import_err_zip_unsafe")
        if info.flag_bits & 0x1:
            raise ImportErrorSafe("import_err_1pux_bad")
        total += int(info.file_size or 0)
        if total > MAX_ZIP_TOTAL:
            raise ImportErrorSafe("import_err_zip_bomb")
        if info.file_size > 1024 * 1024 and info.compress_size > 0:
            if info.file_size / max(1, info.compress_size) > MAX_ZIP_RATIO:
                raise ImportErrorSafe("import_err_zip_bomb")
    return infos


class ImportErrorSafe(Exception):
    def __init__(self, key, **params):
        self.key = key
        self.params = params
        super().__init__(key)


def _folder_name(data, folder_id):
    if not folder_id:
        return ""
    for folder in data.get("folders") or []:
        if isinstance(folder, dict) and folder.get("id") == folder_id:
            return str(folder.get("name") or "")
    return ""


def parse_bitwarden_json(data):
    now = time.time()
    entries = []
    for item in data.get("items") or []:
        if not isinstance(item, dict):
            continue
        item_type = item.get("type")
        name = str(item.get("name") or "")
        notes = str(item.get("notes") or "")
        folder = _folder_name(data, item.get("folderId"))
        favorite = bool(item.get("favorite"))
        if item_type == 1:
            login = item.get("login") or {}
            username = str(login.get("username") or "")
            password = str(login.get("password") or "")
            totp = str(login.get("totp") or "")
            uris = login.get("uris") or []
            url = ""
            if uris and isinstance(uris[0], dict):
                url = str(uris[0].get("uri") or "")
            entry = vault_core.new_entry(name or url, username, password, now, "password")
            entry["url"] = url
            entry["notes"] = notes
            entry["totp"] = totp
            entry["folder"] = folder
            entry["favorite"] = favorite
            entries.append(entry)
        elif item_type == 2:
            entry = vault_core.new_entry(name or "Заметка", "", "", now, "note")
            entry["notes"] = notes
            entry["folder"] = folder
            entry["favorite"] = favorite
            entries.append(entry)
        elif item_type == 3:
            card = item.get("card") or {}
            entry = vault_core.new_entry(name or "Банковская карта", str(card.get("number") or ""), "", now, "card")
            entry["notes"] = notes
            extra = []
            if card.get("cardholderName"):
                extra.append("Владелец: " + str(card.get("cardholderName")))
            if card.get("expMonth") or card.get("expYear"):
                extra.append("Срок: %02d/%s" % (int(card.get("expMonth") or 0), card.get("expYear") or ""))
            if card.get("code"):
                extra.append("CVC/CVV: " + str(card.get("code")))
            entry["notes"] = "\n".join(x for x in [notes] + extra if x)
            entry["folder"] = folder
            entry["favorite"] = favorite
            entries.append(entry)
        elif item_type == 4:
            ident = item.get("identity") or {}
            entry = vault_core.new_entry(name or "Документ", str(ident.get("passportNumber") or ident.get("lastName") or ""), "", now, "document")
            lines = []
            for key, label in (("firstName", "Имя"), ("middleName", "Отчество"), ("lastName", "Фамилия"),
                               ("passportNumber", "Паспорт"), ("company", "Компания"), ("phone", "Телефон"),
                               ("email", "Email")):
                if ident.get(key):
                    lines.append(f"{label}: {ident.get(key)}")
            entry["notes"] = "\n".join(x for x in [notes] + lines if x)
            entry["folder"] = folder
            entry["favorite"] = favorite
            entries.append(entry)
    return vault_core.normalize_entries(entries)


def _one_password_items_from_data(data):
    entries = []
    now = time.time()
    accounts = data.get("accounts") if isinstance(data, dict) else None
    for account in accounts or []:
        for vault in account.get("vaults") or []:
            vault_name = str(vault.get("attrs", {}).get("name") or vault.get("name") or "")
            for item in vault.get("items") or []:
                overview = item.get("overview") or {}
                title = str(overview.get("title") or "")
                tags = overview.get("tags") or []
                item_type = str(item.get("itemType") or item.get("category") or "")
                details = item.get("details") or {}
                fields = {}
                login_fields = details.get("loginFields") or []
                for f in login_fields:
                    if isinstance(f, dict):
                        key = str(f.get("designation") or f.get("name") or "")
                        if key:
                            fields[key] = str(f.get("value") or "")
                notes = str(details.get("notesPlain") or "")
                for section in details.get("sections") or []:
                    for f in section.get("fields") or []:
                        if isinstance(f, dict) and f.get("value"):
                            notes += ("\n" if notes else "") + "%s: %s" % (f.get("title") or f.get("id") or "", f.get("value"))
                for f in details.get("fields") or []:
                    if isinstance(f, dict) and f.get("value"):
                        notes += ("\n" if notes else "") + "%s: %s" % (f.get("designation") or f.get("name") or "", f.get("value"))
                if not title and not fields and not notes:
                    continue
                is_note = "note" in item_type.lower() or not (fields or login_fields)
                if is_note and not fields:
                    entry = vault_core.new_entry(title or "Заметка", "", "", now, "note")
                    entry["notes"] = notes
                else:
                    username = fields.get("username") or fields.get("login") or ""
                    password = fields.get("password") or ""
                    entry = vault_core.new_entry(title, username, password, now, "password")
                    entry["url"] = fields.get("url") or fields.get("website") or ""
                    entry["notes"] = notes
                entry["folder"] = vault_name
                entry["tags"] = [str(t) for t in tags if str(t).strip()]
                entries.append(entry)
    return vault_core.normalize_entries(entries)


def parse_1pux(path):
    try:
        with zipfile.ZipFile(path) as zf:
            infos = _check_zip(zf)
            target = None
            for info in infos:
                if info.filename.endswith("export.data"):
                    target = info
                    break
            if target is None:
                raise ImportErrorSafe("import_err_1pux_no_data")
            if target.file_size > MAX_IMPORT_BYTES:
                raise ImportErrorSafe("import_err_too_big")
            data = json.loads(zf.read(target).decode("utf-8", "ignore"))
    except zipfile.BadZipFile:
        raise ImportErrorSafe("import_err_1pux_bad")
    return _limit_entries(_one_password_items_from_data(data))


def _kp_value(elem):
    value = elem.findtext("Value") or ""
    if elem.get("Protected") == "True":
        try:
            return base64.b64decode(value).decode("utf-8", "ignore")
        except Exception:
            return value
    return value


def parse_keepass_xml(path):
    try:
        tree = ET.parse(path)
    except Exception:
        raise ImportErrorSafe("import_err_xml_bad")
    root = tree.getroot()
    entries = []
    now = time.time()

    def walk(group, folder=""):
        group_name = (group.findtext("Name") or "").strip()
        current_folder = (folder + "/" + group_name) if (folder and group_name) else (group_name or folder)
        for entry_el in group.findall("Entry"):
            values = {}
            for string_el in entry_el.findall("String"):
                key = (string_el.findtext("Key") or "").strip()
                if key:
                    values[key] = _kp_value(string_el)
            title = values.get("Title") or ""
            username = values.get("UserName") or values.get("Login Name") or ""
            password = values.get("Password") or ""
            url = values.get("URL") or values.get("Web Site") or ""
            notes = values.get("Notes") or values.get("Comments") or ""
            totp = values.get("TOTP") or values.get("otp") or ""
            if not title and not username and not password and not url and not notes:
                continue
            entry = vault_core.new_entry(title or url or "Запись", username, password, now, "password")
            entry["url"] = url
            entry["notes"] = notes
            entry["totp"] = totp
            entry["folder"] = current_folder
            entries.append(entry)
        for sub in group.findall("Group"):
            walk(sub, current_folder)

    root_el = root.find("Root")
    if root_el is None:
        return []
    for group in root_el.findall("Group"):
        walk(group)
    if not entries:
        direct = root_el.find("Group")
        if direct is not None:
            walk(direct)
    return vault_core.normalize_entries(entries)


def parse_one_password_pif(path):
    entries = []
    now = time.time()
    with open(path, "r", encoding="utf-8-sig", errors="ignore") as f:
        text = f.read().strip()
    items = []
    if text.startswith("["):
        try:
            items = json.loads(text)
        except ValueError:
            items = []
    else:
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    items.append(json.loads(line))
                except ValueError:
                    pass
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or item.get("name") or "")
        fields = {}
        for f in item.get("fields") or []:
            if isinstance(f, dict):
                key = str(f.get("designation") or f.get("name") or "").lower()
                if key:
                    fields[key] = str(f.get("value") or "")
        if not title and not fields:
            continue
        entry = vault_core.new_entry(title, fields.get("username", ""), fields.get("password", ""), now, "password")
        entry["url"] = str(item.get("location") or fields.get("url") or "")
        entry["notes"] = str(item.get("notesPlain") or "")
        entries.append(entry)
    return vault_core.normalize_entries(entries)


def parse_file(path):
    path = str(path or "")
    try:
        if os.path.getsize(path) > MAX_IMPORT_BYTES:
            raise ImportErrorSafe("import_err_too_big")
    except OSError:
        raise ImportErrorSafe("import_err_not_found")
    ext = os.path.splitext(path)[1].lower()
    if ext == ".csv":
        return _limit_entries(csv_import.parse_csv(path))
    if ext in (".json", ".txt"):
        try:
            with open(path, "r", encoding="utf-8-sig", errors="ignore") as f:
                data = json.load(f)
        except ValueError:
            return _limit_entries(parse_one_password_pif(path))
        if isinstance(data, dict):
            if "items" in data and ("folders" in data or "encrypted" in data):
                if data.get("encrypted"):
                    raise ImportErrorSafe("import_err_bitwarden_encrypted")
                return _limit_entries(parse_bitwarden_json(data))
            if "accounts" in data:
                return _limit_entries(_one_password_items_from_data(data))
            if "vaults" in data:
                return _limit_entries(_one_password_items_from_data({"accounts": [{"vaults": data["vaults"]}]}))
        if isinstance(data, list):
            return _limit_entries(parse_one_password_pif(path))
        raise ImportErrorSafe("import_err_json_unknown")
    if ext == ".1pux":
        return parse_1pux(path)
    if ext == ".xml":
        return _limit_entries(parse_keepass_xml(path))
    if ext == ".kdbx":
        raise ImportErrorSafe("import_err_kdbx_hint")
    raise ImportErrorSafe("import_err_unsupported")
