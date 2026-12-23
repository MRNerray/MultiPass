import json
import os

from i18n import DEFAULT_LANG, LANGS
from paths import DATA
from theme import THEME_ORDER

SETTINGS_FILE = os.path.join(DATA, "settings.json")

DEFAULT_HOTKEYS = {
    "toggle": "Ctrl+Alt+M",
    "lock": "Ctrl+Alt+L",
    "autotype": "Ctrl+Alt+A",
    "search": "Ctrl+Alt+F",
}

DEFAULTS = {
    "lang": DEFAULT_LANG,
    "theme": "dark",
    "new_year": False,
    "auto_lock_minutes": 5,
    "clipboard_seconds": 20,
    "close_to_tray": True,
    "hotkeys_enabled": True,
    "hotkeys": dict(DEFAULT_HOTKEYS),
    "autostart": False,
    "password_reminder_days": 90,
    "sync_mode": "off",
    "sync_path": "",
    "sync_user": "",
    "sync_password": "",
    "sync_auto": False,
    "gen_profiles": [],
}


def _clamp_int(value, low, high, fallback):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return fallback
    return max(low, min(high, value))


def _clean_hotkeys(raw):
    data = dict(DEFAULT_HOTKEYS)
    if isinstance(raw, dict):
        for key in DEFAULT_HOTKEYS:
            text = str(raw.get(key) or "").strip()[:40]
            if text:
                data[key] = text
    return data


def _clean_profiles(raw):
    out = []
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()[:40]
            if not name:
                continue
            preset = str(item.get("preset") or "strong")
            if preset not in ("strong", "easy", "pin", "passphrase", "custom"):
                preset = "strong"
            entry = {
                "name": name,
                "preset": preset,
                "length": _clamp_int(item.get("length"), 4, 64, 16),
                "words": _clamp_int(item.get("words"), 3, 8, 4),
                "separator": str(item.get("separator") or "-")[:4],
                "capitalize": bool(item.get("capitalize", False)),
                "upper": bool(item.get("upper", True)),
                "lower": bool(item.get("lower", True)),
                "digits": bool(item.get("digits", True)),
                "symbols": bool(item.get("symbols", True)),
                "exclude_similar": bool(item.get("exclude_similar", False)),
            }
            out.append(entry)
            if len(out) >= 20:
                break
    return out


def _clean(raw):
    data = dict(DEFAULTS)
    data["hotkeys"] = dict(DEFAULT_HOTKEYS)
    data["gen_profiles"] = []
    if not isinstance(raw, dict):
        return data
    if raw.get("lang") in LANGS:
        data["lang"] = raw["lang"]
    if raw.get("theme") in THEME_ORDER:
        data["theme"] = raw["theme"]
    if bool(raw.get("new_year")):
        data["new_year"] = True
        data["theme"] = "midnight"
    data["auto_lock_minutes"] = _clamp_int(raw.get("auto_lock_minutes"), 0, 120, 5)
    data["clipboard_seconds"] = _clamp_int(raw.get("clipboard_seconds"), 0, 120, 20)
    data["close_to_tray"] = bool(raw.get("close_to_tray", True))
    data["hotkeys_enabled"] = bool(raw.get("hotkeys_enabled", True))
    data["hotkeys"] = _clean_hotkeys(raw.get("hotkeys"))
    data["autostart"] = bool(raw.get("autostart", False))
    data["password_reminder_days"] = _clamp_int(raw.get("password_reminder_days"), 0, 3650, 90)
    mode = raw.get("sync_mode", "off")
    data["sync_mode"] = mode if mode in ("off", "folder", "webdav") else "off"
    data["sync_path"] = str(raw.get("sync_path") or "")
    data["sync_user"] = str(raw.get("sync_user") or "")
    data["sync_password"] = str(raw.get("sync_password") or "")
    data["sync_auto"] = bool(raw.get("sync_auto", False))
    data["gen_profiles"] = _clean_profiles(raw.get("gen_profiles"))
    return data


def load_settings():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            return _clean(json.load(f))
    except (OSError, ValueError):
        return _clean({})


def save_settings(data):
    try:
        os.makedirs(DATA, exist_ok=True)
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_clean(data), f, ensure_ascii=False)
        os.replace(tmp, SETTINGS_FILE)
    except OSError:
        pass
