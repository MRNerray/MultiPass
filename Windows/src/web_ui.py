import base64
import copy
import mimetypes
import os
import secrets
import time

import webview

import audit_tool
import brand
import clipboard_tool
import theme
import totp_tool
import vault_core
from desktop_integration import DesktopIntegration, type_sequence
from extra_i18n import EXTRA_EN, EXTRA_RU
from i18n import DEFAULT_LANG, LANGS, STRINGS, Translator
from passwords import generate_by_options, strength_bars, strength_key
from paths import ICON_PATH, RES_DIR
from profile import load_user_name, save_user_name
from services import SERVICES
from settings import load_settings, save_settings
from vault_core import (
    CATEGORIES,
    MAX_ATTACHMENT_BYTES,
    MAX_ATTACHMENTS_TOTAL,
    MAX_HISTORY,
    export_entries,
    import_entries,
    load_entries,
    load_legacy,
    new_entry,
    normalize_entries,
    save_entries,
)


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
        self.desktop = None
        self.maximized = False
        self._hidden = False
        self._force_exit = False
        self.master_password = None
        self.entries = []
        self._load_state()

    def _load_state(self):
        settings = load_settings()
        self.lang = settings["lang"]
        self.theme = settings["theme"]
        self.new_year = bool(settings.get("new_year", False))
        self.auto_lock_minutes = settings.get("auto_lock_minutes", 5)
        self.clipboard_seconds = settings.get("clipboard_seconds", 20)
        self.close_to_tray = bool(settings.get("close_to_tray", True))
        self.hotkeys_enabled = bool(settings.get("hotkeys_enabled", True))
        self.tr = Translator(self.lang)
        self.user_name = load_user_name()
        self.encrypted = vault_core.vault_exists()
        self.legacy_master, self.legacy_entries = (None, []) if self.encrypted else load_legacy()

    def _behavior(self):
        return {
            "auto_lock_minutes": self.auto_lock_minutes,
            "clipboard_seconds": self.clipboard_seconds,
            "close_to_tray": self.close_to_tray,
            "hotkeys_enabled": self.hotkeys_enabled,
        }

    def _strings(self, lang=None):
        code = lang or self.lang
        strings = dict(STRINGS.get(code, STRINGS[DEFAULT_LANG]))
        strings.update(EXTRA_EN)
        if code == "ru":
            strings.update(EXTRA_RU)
        return strings

    def _msg(self, key, **kwargs):
        table = EXTRA_RU if self.lang == "ru" else EXTRA_EN
        text = table.get(key) or EXTRA_EN.get(key) or STRINGS[DEFAULT_LANG].get(key, key)
        if kwargs:
            try:
                return text.format(**kwargs)
            except (KeyError, IndexError, ValueError):
                return text
        return text

    def _save_settings(self):
        save_settings({"lang": self.lang, "theme": self.theme, "new_year": self.new_year, **self._behavior()})

    def _palette_payload(self):
        return {"theme": self.theme, "new_year": self.new_year, "palette": theme.palette(self.theme), "base": theme.base_mode(self.theme)}

    def _level_name(self, password):
        return self.tr("lvl_" + strength_key(password))

    # --- bootstrap and settings ------------------------------------------------

    def bootstrap(self):
        self._load_state()
        return {
            "title": brand.APP_TITLE,
            "version": getattr(brand, "APP_VERSION", "1.2.0"),
            "lang": self.lang,
            "theme": self.theme,
            "new_year": self.new_year,
            "user_name": self.user_name,
            "has_vault": bool(self.encrypted or self.legacy_master),
            "encrypted": self.encrypted,
            "settings": self._behavior(),
            "categories": list(CATEGORIES),
            "services": list(SERVICES),
            "themes": [
                {"id": tid, "name": theme.theme_name(tid), "palette": theme.palette(tid), "base": theme.base_mode(tid)}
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

    def update_settings(self, payload):
        if not isinstance(payload, dict):
            return {"error": "Bad settings"}

        def clamp(value, low, high, old):
            try:
                return max(low, min(high, int(value)))
            except (TypeError, ValueError):
                return old

        if "auto_lock_minutes" in payload:
            self.auto_lock_minutes = clamp(payload.get("auto_lock_minutes"), 0, 120, self.auto_lock_minutes)
        if "clipboard_seconds" in payload:
            self.clipboard_seconds = clamp(payload.get("clipboard_seconds"), 0, 120, self.clipboard_seconds)
        if "close_to_tray" in payload:
            self.close_to_tray = bool(payload.get("close_to_tray"))
        if "hotkeys_enabled" in payload:
            self.hotkeys_enabled = bool(payload.get("hotkeys_enabled"))
        self._save_settings()
        return {"ok": True, "settings": self._behavior(), "status": self._msg("status_settings_saved")}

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
            self.entries = normalize_entries(self.legacy_entries)
            if len(password) < 6:
                return {"ok": True, "next": "reset"}
            try:
                save_entries(password, self.entries, cleanup_legacy=True)
            except OSError as exc:
                return {"error": self.tr("err_encrypt_failed", err=exc)}
            self.encrypted = True
            self.legacy_master, self.legacy_entries = None, []
            return {"ok": True, "next": "main", "entries": self.entries, "status": self.tr("status_encrypted_welcome")}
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
        clipboard_tool.clear_if_owned()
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

    def generate(self, payload):
        try:
            options = dict(payload) if isinstance(payload, dict) else {"preset": "custom", "length": int(str(payload).strip())}
        except (TypeError, ValueError):
            return {"error": self.tr("status_len")}
        if not isinstance(payload, dict):
            if not 8 <= options.get("length", 0) <= 64:
                return {"error": self.tr("status_len")}
        else:
            preset = options.get("preset", "custom")
            if preset == "custom":
                try:
                    length = int(options.get("length", 16))
                except (TypeError, ValueError):
                    return {"error": self.tr("status_len")}
                if not 8 <= length <= 64:
                    return {"error": self.tr("status_len")}
                options["length"] = length
            elif preset == "passphrase":
                try:
                    options["words"] = max(3, min(8, int(options.get("words", 4))))
                except (TypeError, ValueError):
                    options["words"] = 4
        password = generate_by_options(options, self.master_password)
        return {"ok": True, "password": password, "strength": self.strength(password), "status": self.tr("status_generated", n=len(password))}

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
        category = str(payload.get("category") or "other")
        if category not in CATEGORIES:
            category = "other"
        raw_tags = payload.get("tags") or []
        if isinstance(raw_tags, str):
            raw_tags = raw_tags.split(",")
        tags, seen = [], set()
        if isinstance(raw_tags, list):
            for tag in raw_tags:
                text = str(tag).strip()[:32]
                if text and text.lower() not in seen:
                    seen.add(text.lower())
                    tags.append(text)
        notes = str(payload.get("notes") or "")[:20000]
        totp = str(payload.get("totp") or "").strip()
        if totp and totp_tool.parse_secret(totp) is None:
            return {"error": self._msg("status_totp_invalid")}
        attachments, total_bytes = [], 0
        raw_attachments = payload.get("attachments") or []
        if isinstance(raw_attachments, list):
            for item in raw_attachments:
                if not isinstance(item, dict) or not item.get("name"):
                    continue
                data = str(item.get("data") or "")
                try:
                    raw = base64.b64decode(data, validate=True)
                except Exception:
                    continue
                size = len(raw)
                if size > MAX_ATTACHMENT_BYTES:
                    return {"error": self._msg("att_too_big")}
                total_bytes += size
                if total_bytes > MAX_ATTACHMENTS_TOTAL:
                    return {"error": self._msg("att_total_too_big")}
                attachments.append({"id": str(item.get("id") or secrets.token_hex(6)), "name": str(item.get("name"))[:200], "size": size, "mime": str(item.get("mime") or ""), "data": data})

        is_new = bool(payload.get("is_new"))
        index = payload.get("index")
        now = time.time()
        if is_new:
            record = new_entry(service, login, password, now)
            record.update({"category": category, "tags": tags, "notes": notes, "totp": totp, "attachments": attachments})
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
            old = copy.deepcopy(self.entries[index])
            record = copy.deepcopy(old)
            record.update({"service": service, "login": login, "password": password, "category": category, "tags": tags, "notes": notes, "totp": totp, "attachments": attachments, "updated": now})
            if old.get("password") != password:
                history = list(old.get("history") or [])
                history.append({"pwd": old.get("password", ""), "at": old.get("password_changed") or old.get("updated") or now})
                record["history"] = history[-MAX_HISTORY:]
                record["password_changed"] = now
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
        service = self.entries[index].get("service", "")
        removed = self.entries.pop(index)
        try:
            save_entries(self.master_password, self.entries)
        except OSError as exc:
            self.entries.insert(index, removed)
            return {"error": self.tr("status_delete_failed", err=exc)}
        next_index = min(index, len(self.entries) - 1) if self.entries else None
        return {"ok": True, "entries": self.entries, "index": next_index, "status": self.tr("status_deleted", service=service)}

    # --- TOTP, audit, clipboard, attachments -----------------------------------

    def totp_code(self, secret):
        if not (secret or "").strip():
            return {"empty": True}
        info = totp_tool.generate_code(secret)
        if info is None:
            return {"error": self._msg("status_totp_invalid")}
        return {"ok": True, **info}

    def audit(self):
        return audit_tool.analyze(self.entries)

    def copy_secret(self, text):
        if not text:
            return {"error": self.tr("status_need_pwd")}
        seconds = int(self.clipboard_seconds or 0)
        if clipboard_tool.available():
            if clipboard_tool.copy_with_autoclear(text, seconds):
                return {"ok": True, "seconds": seconds, "autoclear": seconds > 0, "native": True}
        return {"ok": False, "seconds": seconds}

    def pick_attachment(self):
        if self._window is None:
            return None
        try:
            result = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=("All files (*.*)",))
        except Exception:
            return None
        path = _file_path(result)
        if not path:
            return {"cancelled": True}
        try:
            size = os.path.getsize(path)
            if size > MAX_ATTACHMENT_BYTES:
                return {"error": self._msg("att_too_big")}
            with open(path, "rb") as f:
                raw = f.read()
        except OSError as exc:
            return {"error": str(exc)}
        mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
        return {"ok": True, "attachment": {"id": secrets.token_hex(6), "name": os.path.basename(path), "size": len(raw), "mime": mime, "data": base64.b64encode(raw).decode("ascii")}}

    def save_attachment(self, name, data):
        if self._window is None:
            return None
        safe_name = os.path.basename(str(name or "attachment.bin")) or "attachment.bin"
        try:
            result = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename=safe_name, file_types=("All files (*.*)",))
        except Exception:
            return None
        path = _file_path(result)
        if not path:
            return {"cancelled": True}
        try:
            with open(path, "wb") as f:
                f.write(base64.b64decode(data))
        except Exception as exc:
            return {"error": str(exc)}
        return {"ok": True, "status": self._msg("status_attachment_saved")}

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
            result = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename="multipass-export.mpvault", file_types=("MultiPass vault (*.mpvault)", "All files (*.*)"))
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
            result = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=("MultiPass vault (*.mpvault)", "All files (*.*)"))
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
        return {"ok": True, "entries": self.entries, "status": self.tr("status_imported", n=len(added))}

    # --- global actions, tray, auto-type ---------------------------------------

    def _eval_js(self, script):
        if self._window is None:
            return
        try:
            self._window.evaluate_js(script)
        except Exception:
            pass

    def _show_window(self):
        if self._window is not None:
            try:
                self._window.show()
                self._window.restore()
            except Exception:
                pass
        self._hidden = False

    def _hide_window(self):
        if self._window is not None:
            try:
                self._window.hide()
            except Exception:
                pass
        self._hidden = True

    def _tray_show(self):
        self._show_window()

    def _tray_hide(self):
        self._hide_window()

    def _tray_toggle(self):
        if self._hidden:
            self._show_window()
        else:
            self._hide_window()

    def _tray_lock(self):
        self.lock()
        self._show_window()
        self._eval_js("window.__externalAction && window.__externalAction('lock')")

    def _tray_autotype(self):
        self._eval_js("window.__externalAction && window.__externalAction('autotype')")

    def auto_type(self, login, password, totp_secret=""):
        if not self.master_password:
            return {"error": self._msg("status_autotype_locked")}
        code = ""
        if (totp_secret or "").strip():
            info = totp_tool.generate_code(totp_secret)
            if info:
                code = info["code"]
        if not login and not password and not code:
            return {"error": self.tr("status_need_password")}
        if desktop_integration_supported():
            self._hide_window()
            time.sleep(0.45)
            try:
                type_sequence(login or "", password or "", code)
            finally:
                time.sleep(0.15)
                self._show_window()
            return {"ok": True, "status": self._msg("status_autotype_done")}
        return {"error": "Auto-type is supported on Windows only"}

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
        if self.close_to_tray and self.desktop is not None and self.desktop.ready and not self._force_exit:
            self._hide_window()
            return {"ok": True, "hidden": True}
        self.exit_app()
        return {"ok": True, "hidden": False}

    def exit_app(self):
        self._force_exit = True
        if self.desktop is not None:
            try:
                self.desktop.stop()
            except Exception:
                pass
        if self._window is not None:
            try:
                self._window.destroy()
            except Exception:
                pass

    def _after_start(self):
        try:
            self.desktop = DesktopIntegration({
                "show": self._tray_show,
                "hide": self._tray_hide,
                "toggle": self._tray_toggle,
                "lock": self._tray_lock,
                "autotype": self._tray_autotype,
                "exit": self.exit_app,
                "lang": lambda: self.lang,
                "hotkeys_enabled": lambda: self.hotkeys_enabled,
            })
            self.desktop.start()
        except Exception:
            self.desktop = None


def desktop_integration_supported():
    import desktop_integration
    return desktop_integration._IS_WIN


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
    webview.start(debug=False, icon=icon, func=api._after_start)


if __name__ == "__main__":
    main()
