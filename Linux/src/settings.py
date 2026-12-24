import json
import os

from i18n import DEFAULT_LANG, LANGS
from paths import DATA, restrict_permissions

# Порядок тем совпадает с theme.THEME_ORDER; константа продублирована, чтобы
# настройки (и консольная версия) не импортировали CustomTkinter/Pillow.
THEME_ORDER = ("dark", "midnight", "forest", "sunset", "light", "sand", "ocean", "rose", "lavender", "mint", "arctic", "graphite", "amber", "crimson", "nord", "coffee", "neon")

SETTINGS_FILE = os.path.join(DATA, "settings.json")

UI_KEYS = ("lang", "theme", "new_year")
PRIVATE_KEYS = (
    "auto_lock_minutes",
    "clipboard_seconds",
    "close_to_tray",
    "hotkeys_enabled",
    "hotkeys",
    "autostart",
    "password_reminder_days",
    "sync_mode",
    "sync_path",
    "sync_user",
    "sync_auto",
    "gen_profiles",
)

DEFAULT_HOTKEYS = {
    "toggle": "Ctrl+Alt+M",
    "lock": "Ctrl+Alt+L",
    "autotype": "Ctrl+Alt+A",
    "search": "Ctrl+Alt+F",
    "panic": "Ctrl+Alt+P",
}

DEFAULTS = {
    "lang": DEFAULT_LANG,
    "theme": "dark",
    "new_year": False,
    "auto_lock_minutes": 5,
    "clipboard_seconds": 15,
    "close_to_tray": True,
    "hotkeys_enabled": True,
    "hotkeys": dict(DEFAULT_HOTKEYS),
    "autostart": False,
    "password_reminder_days": 90,
    "sync_mode": "off",
    "sync_path": "",
    "sync_user": "",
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
                "words": _clamp_int(item.get("words"), 3, 10, 6),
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


def clean_ui(raw):
    data = {"lang": DEFAULT_LANG, "theme": "dark", "new_year": False}
    if not isinstance(raw, dict):
        return data
    if raw.get("lang") in LANGS:
        data["lang"] = raw["lang"]
    if raw.get("theme") in THEME_ORDER:
        data["theme"] = raw["theme"]
    if bool(raw.get("new_year")):
        data["new_year"] = True
        data["theme"] = "midnight"
    return data


def clean_private(raw):
    data = {
        "auto_lock_minutes": 5,
        "clipboard_seconds": 15,
        "close_to_tray": True,
        "hotkeys_enabled": True,
        "hotkeys": dict(DEFAULT_HOTKEYS),
        "autostart": False,
        "password_reminder_days": 90,
        "sync_mode": "off",
        "sync_path": "",
        "sync_user": "",
        "sync_auto": False,
        "gen_profiles": [],
    }
    if not isinstance(raw, dict):
        return data
    data["auto_lock_minutes"] = _clamp_int(raw.get("auto_lock_minutes"), 0, 120, 5)
    data["clipboard_seconds"] = _clamp_int(raw.get("clipboard_seconds"), 0, 120, 15)
    data["close_to_tray"] = bool(raw.get("close_to_tray", True))
    data["hotkeys_enabled"] = bool(raw.get("hotkeys_enabled", True))
    data["hotkeys"] = _clean_hotkeys(raw.get("hotkeys"))
    data["autostart"] = bool(raw.get("autostart", False))
    data["password_reminder_days"] = _clamp_int(raw.get("password_reminder_days"), 0, 3650, 90)
    mode = raw.get("sync_mode", "off")
    data["sync_mode"] = mode if mode in ("off", "folder", "webdav") else "off"
    data["sync_path"] = str(raw.get("sync_path") or "")
    data["sync_user"] = str(raw.get("sync_user") or "")
    data["sync_auto"] = bool(raw.get("sync_auto", False))
    data["gen_profiles"] = _clean_profiles(raw.get("gen_profiles"))
    return data


def _clean(raw):
    data = clean_ui(raw)
    data.update(clean_private(raw))
    return data


def _read_raw():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _write_raw(data):
    try:
        os.makedirs(DATA, exist_ok=True)
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        restrict_permissions(tmp)
        os.replace(tmp, SETTINGS_FILE)
        restrict_permissions(SETTINGS_FILE)
    except OSError:
        pass


def load_settings():
    raw = _read_raw()
    if raw is None:
        return clean_ui({})
    if raw.get("sync_password"):
        # Миграция: пароль WebDAV из открытого settings.json в хранилище ОС.
        try:
            import secret_store
            secret_store.set_password(str(raw.get("sync_password") or ""))
        except Exception:
            pass
        raw = {k: v for k, v in raw.items() if k != "sync_password"}
        _write_raw(raw)
    return clean_ui(raw)


def load_legacy_private():
    """Личные поля из старого открытого settings.json (только для миграции в сейф)."""
    raw = _read_raw()
    if not isinstance(raw, dict):
        return {}
    return {key: raw[key] for key in PRIVATE_KEYS if key in raw}


def save_settings(data, extra_private=None):
    """Пишет только интерфейсные настройки (язык, тема, новогодний режим).

    extra_private используется лишь до миграции, чтобы не потерять старые
    открытые поля при смене темы/языка до входа в сейф.
    """
    out = clean_ui(data)
    if isinstance(extra_private, dict):
        for key in PRIVATE_KEYS:
            if key in extra_private:
                out[key] = extra_private[key]
    _write_raw(out)
