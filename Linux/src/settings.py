import json
import os

from i18n import DEFAULT_LANG, LANGS
from paths import DATA, IS_LINUX
from theme import THEME_ORDER

SETTINGS_FILE = os.path.join(DATA, "settings.json")
DEFAULTS = {"lang": DEFAULT_LANG, "theme": "linux" if IS_LINUX else "dark", "new_year": False}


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
            }, f)
        os.replace(tmp, SETTINGS_FILE)
    except OSError:
        pass
