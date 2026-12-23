import os
import sys

import webview

import brand
import theme
import vault_core
from i18n import DEFAULT_LANG, LANGS, STRINGS, Translator
from passwords import generate_password, strength_bars, strength_key
from paths import ICON_PATH, RES_DIR
from profile import load_user_name, save_user_name
from services import SERVICES
from settings import load_settings, save_settings
from vault_core import export_entries, import_entries, load_entries, load_legacy, save_entries


def _file_path(result):
    if not result:
        return None
    if isinstance(result, (list, tuple)):
        return result[0] if result else None
    return result


class WebApi:
    """Python-бэкенд для Liquid Glass интерфейса MultiPass (pywebview)."""

    def __init__(self):
        self._window = None
        self.maximized = False
        self.master_password = None
        self.entries = []
        self._load_state()

    def _load_state(self):
        settings = load_settings()
        self.lang = settings["lang"]
        self.theme = settings["theme"]
        self.new_year = bool(settings.get("new_year", False))
        self.tr = Translator(self.lang)
        self.user_name = load_user_name()
        self.encrypted = vault_core.vault_exists()
        self.legacy_master, self.legacy_entries = (None, []) if self.encrypted else load_legacy()

    def _strings(self, lang=None):
        code = lang or self.lang
        return dict(STRINGS.get(code, STRINGS[DEFAULT_LANG]))

    def _save_settings(self):
        save_settings({"lang": self.lang, "theme": self.theme, "new_year": self.new_year})

    def _palette_payload(self):
        return {
            "theme": self.theme,
            "new_year": self.new_year,
            "palette": theme.palette(self.theme),
            "base": theme.base_mode(self.theme),
        }

    def _level_name(self, password):
        return self.tr("lvl_" + strength_key(password))

    # --- bootstrap and settings ------------------------------------------------

    def bootstrap(self):
        self._load_state()
        return {
            "title": brand.APP_TITLE,
            "version": getattr(brand, "APP_VERSION", "1.1.2"),
            "lang": self.lang,
            "theme": self.theme,
            "new_year": self.new_year,
            "user_name": self.user_name,
            "has_vault": bool(self.encrypted or self.legacy_master),
            "encrypted": self.encrypted,
            "services": list(SERVICES),
            "themes": [
                {
                    "id": tid,
                    "name": theme.theme_name(tid),
                    "palette": theme.palette(tid),
                    "base": theme.base_mode(tid),
                }
                for tid in theme.THEME_ORDER if tid in theme.PALETTES
            ],
            "langs": [{"code": code, "name": name} for code, name in LANGS.items()],
            "strings": self._strings(),
            "default_lang": DEFAULT_LANG,
        }

    def set_language(self, code):
        if code not in LANGS:
            return {"error": "Unknown language"}
        self.lang = code
        self.tr = Translator(code)
        self._save_settings()
        return {"lang": code, "strings": self._strings()}

    def set_theme(self, theme_id):
        if theme_id not in theme.THEME_ORDER:
            return {"error": "Unknown theme"}
        if self.new_year and theme_id != "midnight":
            self.new_year = False
        self.theme = theme_id
        self._save_settings()
        return self._palette_payload()

    def set_new_year(self, enabled):
        self.new_year = bool(enabled)
        if self.new_year:
            self.theme = "midnight"
        self._save_settings()
        return self._palette_payload()

    # --- auth -------------------------------------------------------------------

    def save_name(self, name):
        name = (name or "").strip()
        if not name:
            return {"error": self.tr("err_name_empty")}
        save_user_name(name)
        self.user_name = name
        next_mode = "login" if (self.encrypted or self.legacy_master) else "create"
        return {"ok": True, "user_name": name, "next": next_mode}

    def auth(self, mode, password, repeat=""):
        if mode == "login":
            if not password:
                return {"error": self.tr("err_master_empty")}
            if self.encrypted:
                entries = load_entries(password)
                if entries is None:
                    return {"error": self.tr("err_master_wrong")}
                self.master_password = password
                self.entries = entries
                return {"ok": True, "next": "main", "entries": entries, "status": ""}
            if password != (self.legacy_master or ""):
                return {"error": self.tr("err_master_wrong")}
            self.master_password = password
            self.entries = [list(e) for e in self.legacy_entries]
            if len(password) < 6:
                return {"ok": True, "next": "reset"}
            try:
                save_entries(password, self.entries, cleanup_legacy=True)
            except OSError as exc:
                return {"error": self.tr("err_encrypt_failed", err=exc)}
            self.encrypted = True
            self.legacy_master, self.legacy_entries = None, []
            return {
                "ok": True, "next": "main", "entries": self.entries,
                "status": self.tr("status_encrypted_welcome"),
            }
        if mode in ("create", "reset"):
            if len(password) < 6:
                return {"error": self.tr("err_master_short")}
            if password != repeat:
                return {"error": self.tr("err_repeat_mismatch")}
            entries = [] if mode == "create" else self.entries
            status = self.tr("status_master_saved") if mode == "create" else self.tr("status_master_changed")
            try:
                save_entries(password, entries, cleanup_legacy=True)
            except OSError as exc:
                return {"error": self.tr("err_save_failed", err=exc)}
            self.master_password = password
            self.entries = entries
            self.encrypted = True
            self.legacy_master, self.legacy_entries = None, []
            return {"ok": True, "next": "main", "entries": entries, "status": status}
        return {"error": "Unknown mode"}

    def lock(self):
        self.master_password = None
        self.entries = []
        return {"ok": True, "next": "login"}

    # --- password helpers -------------------------------------------------------

    def strength(self, password):
        if not password:
            return {"label": self.tr("strength_none"), "filled": 0, "key": ""}
        key = strength_key(password)
        filled = strength_bars(key)
        return {"key": key, "filled": filled, "label": self.tr("strength", level=self.tr("lvl_" + key))}

    def generate(self, length):
        try:
            value = int(str(length).strip())
        except (TypeError, ValueError):
            return {"error": self.tr("status_len")}
        if not 8 <= value <= 64:
            return {"error": self.tr("status_len")}
        password = generate_password(value, self.master_password)
        return {
            "ok": True,
            "password": password,
            "strength": self.strength(password),
            "status": self.tr("status_generated", n=value),
        }

    # --- entries ----------------------------------------------------------------

    def save_entry(self, payload):
        service = (payload.get("service") or "").strip()
        login = (payload.get("login") or "").strip()
        password = payload.get("password") or ""
        if not service:
            return {"error": self.tr("status_need_service")}
        if not password:
            return {"error": self.tr("status_need_password")}
        if password == self.master_password:
            return {"error": self.tr("status_same_master")}
        record = [service, login, password]
        is_new = bool(payload.get("is_new"))
        index = payload.get("index")
        if is_new:
            self.entries.append(record)
            index = len(self.entries) - 1
            try:
                save_entries(self.master_password, self.entries)
            except OSError as exc:
                self.entries.pop()
                return {"error": self.tr("status_save_failed", err=exc)}
            action = self.tr("status_added")
        else:
            if not isinstance(index, int) or not (0 <= index < len(self.entries)):
                return {"error": self.tr("status_save_failed", err="index")}
            old = self.entries[index]
            self.entries[index] = record
            try:
                save_entries(self.master_password, self.entries)
            except OSError as exc:
                self.entries[index] = old
                return {"error": self.tr("status_save_failed", err=exc)}
            action = self.tr("status_updated")
        status = self.tr("status_saved_strength", action=action, level=self._level_name(password))
        return {"ok": True, "entries": self.entries, "index": index, "is_new": False, "status": status}

    def delete_entry(self, index):
        if not isinstance(index, int) or not (0 <= index < len(self.entries)):
            return {"error": self.tr("status_delete_failed", err="index")}
        service = self.entries[index][0]
        removed = self.entries.pop(index)
        try:
            save_entries(self.master_password, self.entries)
        except OSError as exc:
            self.entries.insert(index, removed)
            return {"error": self.tr("status_delete_failed", err=exc)}
        next_index = min(index, len(self.entries) - 1) if self.entries else None
        return {
            "ok": True, "entries": self.entries, "index": next_index,
            "status": self.tr("status_deleted", service=service),
        }

    # --- settings actions -------------------------------------------------------

    def change_master(self, current, new, repeat):
        if current != self.master_password:
            return {"error": self.tr("err_change_cur")}
        if len(new) < 6:
            return {"error": self.tr("err_change_short")}
        if new != repeat:
            return {"error": self.tr("err_change_mismatch")}
        if new == current:
            return {"error": self.tr("err_change_same")}
        try:
            save_entries(new, self.entries)
        except OSError as exc:
            return {"error": self.tr("err_save_failed", err=exc)}
        self.master_password = new
        return {"ok": True, "status": self.tr("status_changed")}

    def choose_export_path(self):
        if self._window is None:
            return None
        try:
            result = self._window.create_file_dialog(
                webview.FileDialog.SAVE,
                save_filename="multipass-export.mpvault",
                file_types=("MultiPass vault (*.mpvault)", "All files (*.*)"),
            )
        except Exception:
            return None
        return _file_path(result)

    def export_vault(self, path, password, repeat):
        if len(password) < 6:
            return {"error": self.tr("err_export_short")}
        if password != repeat:
            return {"error": self.tr("err_export_mismatch")}
        try:
            export_entries(path, password, self.entries)
        except OSError as exc:
            return {"error": self.tr("err_export_failed", err=exc)}
        return {"ok": True, "status": self.tr("status_exported", n=len(self.entries))}

    def choose_import_path(self):
        if self._window is None:
            return None
        try:
            result = self._window.create_file_dialog(
                webview.FileDialog.OPEN,
                file_types=("MultiPass vault (*.mpvault)", "All files (*.*)"),
            )
        except Exception:
            return None
        return _file_path(result)

    def import_vault(self, path, password):
        incoming = import_entries(path, password)
        if incoming is None:
            return {"error": self.tr("err_import_bad")}
        added = [e for e in incoming if e not in self.entries]
        if not added:
            return {"ok": True, "entries": self.entries, "status": self.tr("status_import_none")}
        self.entries.extend(added)
        try:
            save_entries(self.master_password, self.entries)
        except OSError as exc:
            del self.entries[-len(added):]
            return {"error": self.tr("err_save_failed", err=exc)}
        return {
            "ok": True, "entries": self.entries,
            "status": self.tr("status_imported", n=len(added)),
        }

    # --- window controls --------------------------------------------------------

    def minimize(self):
        if self._window is not None:
            self._window.minimize()

    def toggle_maximize(self):
        if self._window is None:
            return False
        try:
            if self.maximized:
                self._window.restore()
                self.maximized = False
            else:
                self._window.maximize()
                self.maximized = True
        except Exception:
            pass
        return self.maximized

    def close(self):
        if self._window is not None:
            self._window.destroy()


def main():
    api = WebApi()
    web_dir = os.path.join(RES_DIR, "web")
    index = os.path.join(web_dir, "index.html")
    icon = ICON_PATH if os.path.exists(ICON_PATH) else None
    window = webview.create_window(
        brand.APP_TITLE,
        url=index,
        js_api=api,
        width=1240,
        height=820,
        min_size=(1060, 720),
        frameless=True,
        easy_drag=True,
        background_color="#090812",
        text_select=False,
        confirm_close=False,
    )
    api._window = window
    webview.start(debug=False, icon=icon)


if __name__ == "__main__":
    main()
