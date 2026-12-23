import json
import os

from i18n import DEFAULT_LANG, LANGS
from paths import DATA
from theme import THEME_ORDER

SETTINGS_FILE = os.path.join(DATA, "settings.json")
DEFAULTS = {
    "lang": DEFAULT_LANG,
    "theme": "dark",
    "new_year": False,
    "auto_lock_minutes": 5,
    "clipboard_seconds": 20,
    "close_to_tray": True,
    "hotkeys_enabled": True,
}


def _clamp_int(value, low, high, fallback):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return fallback
    return max(low, min(high, value))


def load_settings():
    data = dict(DEFAULTS)
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict):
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
    except (OSError, ValueError):
        pass
    return data


def save_settings(data):
    try:
        os.makedirs(DATA, exist_ok=True)
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({
                "lang": data.get("lang", DEFAULTS["lang"]),
                "theme": data.get("theme", DEFAULTS["theme"]),
                "new_year": bool(data.get("new_year", DEFAULTS["new_year"])),
                "auto_lock_minutes": _clamp_int(data.get("auto_lock_minutes"), 0, 120, 5),
                "clipboard_seconds": _clamp_int(data.get("clipboard_seconds"), 0, 120, 20),
                "close_to_tray": bool(data.get("close_to_tray", True)),
                "hotkeys_enabled": bool(data.get("hotkeys_enabled", True)),
            }, f)
        os.replace(tmp, SETTINGS_FILE)
    except OSError:
        pass
