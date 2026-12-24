import base64
import copy
import hashlib
import mimetypes
import os
import secrets
import threading
import time
import urllib.request
import webbrowser

import webview

import audit_tool
import autostart
import brand
import clipboard_tool
import theme
import totp_tool
import vault_core
from desktop_integration import (
    DesktopIntegration,
    autotype_target_allowed,
    parse_hotkey,
    run_session_lock_monitor,
    system_idle_seconds,
    type_sequence,
)
import csv_import
import importers
import journal_tool
import login_guard
import secret_store
import crypto
import recovery
import security_extra
import sync_tool
import updater
from extra_i18n import EXTRA_EN, EXTRA_RU
from extra_i18n_data import EXTRA_I18N
from i18n import DEFAULT_LANG, LANGS, STRINGS, Translator
from passwords import DEFAULT_PASSPHRASE_WORDS, MIN_MASTER_LENGTH, generate_by_options, master_password_problem, passphrase_entropy, strength_bars, strength_key
from paths import BACKUP_FILE, BACKUPS, ICON_PATH, LEGACY_FILE, RES_DIR, VAULT_FILE
from profile import load_user_name, remove_user_name
from services import SERVICES
from settings import DEFAULT_HOTKEYS, PRIVATE_KEYS, clean_private, load_legacy_private, load_settings, save_settings
from vault_core import (
    CATEGORIES,
    ENTRY_TYPES,
    MAX_ATTACHMENT_BYTES,
    MAX_ATTACHMENTS_TOTAL,
    MAX_HISTORY,
    export_entries,
    import_entries,
    load_all,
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
        self.reauth_until = 0.0
        self.entries = []
        self.trash = []
        self._reminders_notified = False
        self._load_state()

    def _apply_behavior(self, raw):
        cleaned = clean_private(raw if isinstance(raw, dict) else {})
        self.auto_lock_minutes = cleaned["auto_lock_minutes"]
        self.clipboard_seconds = cleaned["clipboard_seconds"]
        self.close_to_tray = cleaned["close_to_tray"]
        self.hotkeys_enabled = cleaned["hotkeys_enabled"]
        self.hotkeys = dict(cleaned["hotkeys"])
        self.autostart = cleaned["autostart"]
        self.password_reminder_days = cleaned["password_reminder_days"]
        self.sync_mode = cleaned["sync_mode"]
        self.sync_path = cleaned["sync_path"]
        self.sync_user = cleaned["sync_user"]
        self.sync_auto = cleaned["sync_auto"]
        self.gen_profiles = list(cleaned["gen_profiles"])

    def _apply_meta(self, meta):
        meta = meta if isinstance(meta, dict) else {}
        self._apply_behavior(meta)
        self.user_name = str(meta.get("name") or "").strip()[:200]

    def _private_meta(self):
        return {
            "name": self.user_name,
            "auto_lock_minutes": self.auto_lock_minutes,
            "clipboard_seconds": self.clipboard_seconds,
            "close_to_tray": self.close_to_tray,
            "hotkeys_enabled": self.hotkeys_enabled,
            "hotkeys": dict(self.hotkeys),
            "autostart": self.autostart,
            "password_reminder_days": self.password_reminder_days,
            "sync_mode": self.sync_mode,
            "sync_path": self.sync_path,
            "sync_user": self.sync_user,
            "sync_auto": self.sync_auto,
            "gen_profiles": list(self.gen_profiles),
        }

    def _build_private_meta(self, meta=None):
        combined = {}
        if isinstance(self._legacy_private, dict):
            combined.update(self._legacy_private)
        if isinstance(meta, dict):
            combined.update(meta)
        cleaned = clean_private(combined)
        name = ""
        if isinstance(meta, dict):
            name = str(meta.get("name") or "").strip()[:200]
        if not name:
            name = load_user_name()
        if not name:
            name = self.user_name or ""
        cleaned["name"] = name[:200]
        return cleaned

    def _save_private_meta(self, password=None, meta=None):
        pwd = password or self.master_password
        if not pwd:
            return False
        try:
            return bool(vault_core.save_meta(pwd, self._private_meta() if meta is None else meta))
        except Exception:
            return False

    def _cleanup_legacy_private_files(self):
        self._legacy_private = {}
        self._private_migrated = True
        remove_user_name()
        try:
            if os.path.isfile(LEGACY_FILE) and os.path.isfile(VAULT_FILE):
                os.remove(LEGACY_FILE)
        except OSError:
            pass
        self._save_settings()

    def _reload_hotkeys(self):
        if self.desktop is not None:
            try:
                self.desktop.reload_hotkeys()
            except Exception:
                pass

    def _localized(self, ru, en):
        return ru if self.lang == "ru" else en

    def choose_keyfile_path(self):
        if self._window is None:
            return None
        try:
            result = self._window.create_file_dialog(
                webview.FileDialog.SAVE, save_filename="multipass.key",
                file_types=(self._msg("files_all"),),
            )
        except Exception:
            return None
        return _file_path(result)

    def enable_second_factor(self, keyfile_path):
        if not self.master_password:
            return {"error": self._msg("status_auto_locked")}
        if recovery.factor_required():
            return {"error": self._localized("Второй фактор уже включён.", "Second factor is already enabled.")}
        if not keyfile_path:
            return {"error": self._localized("Не выбран путь для ключевого файла.", "No keyfile path selected.")}
        secret, codes = recovery.generate_second_factor()
        try:
            recovery.write_keyfile(keyfile_path, secret)
            events = journal_tool.load(self.master_password)
            crypto.set_second_factor(secret)
            self.factor_secret = secret
            save_entries(self.master_password, self.entries, self.trash, meta=self._private_meta())
            journal_tool.save(self.master_password, events)
            recovery.set_factor_enabled(True, recovery.factor_fingerprint(secret))
        except Exception as exc:
            crypto.set_second_factor(None)
            self.factor_secret = None
            return {"error": str(exc)}
        journal_tool.add(self.master_password, "second_factor_enabled", "")
        return {"ok": True, "path": keyfile_path, "codes": codes,
                "status": self._localized("Второй фактор включён. Сохраните три кода восстановления.", "Second factor enabled. Save the three recovery codes.")}

    def disable_second_factor(self, factor_spec):
        if not self.master_password:
            return {"error": self._msg("status_auto_locked")}
        if not recovery.factor_required():
            return {"error": self._localized("Второй фактор не включён.", "Second factor is not enabled.")}
        try:
            secret = recovery.resolve_factor_spec(factor_spec)
            crypto.set_second_factor(secret)
        except Exception:
            crypto.set_second_factor(None)
            return {"error": self._localized("Не удалось прочитать ключевой файл или коды.", "Could not read keyfile or codes.")}
        try:
            events = journal_tool.load(self.master_password)
            crypto.set_second_factor(None)
            self.factor_secret = None
            save_entries(self.master_password, self.entries, self.trash, meta=self._private_meta())
            journal_tool.save(self.master_password, events)
            recovery.set_factor_enabled(False, "")
        except Exception as exc:
            return {"error": str(exc)}
        return {"ok": True, "status": self._localized("Второй фактор отключён.", "Second factor disabled.")}

    def reauth(self, password):
        if not self.master_password:
            return {"error": self._localized("Сначала войдите в хранилище.", "Please sign in first.")}
        if password != self.master_password:
            return {"error": self._localized("Неверный мастер-пароль.", "Wrong master password.")}
        self.reauth_until = time.time() + 300
        journal_tool.add(self.master_password, "reauth", "")
        return {"ok": True, "seconds": 300}

    def _reauth_ok(self):
        return time.time() <= float(getattr(self, "reauth_until", 0) or 0)

    def _reauth_error(self):
        return self._localized("Подтвердите мастер-пароль для этого действия.", "Confirm your master password for this action.")

    def backups_verify(self):
        if not self.master_password:
            return {"error": self._msg("status_auto_locked")}
        return {"ok": True, "backups": vault_core.verify_all_backups(self.master_password)}

    def verify_update_manifest(self, path):
        return updater.verify_manifest(path, version=getattr(brand, "APP_VERSION", "1.3.0"))

    def download_update(self, manifest_path):
        res = updater.verify_manifest(manifest_path, version=getattr(brand, "APP_VERSION", "1.3.0"))
        if not res.get("ok"):
            return res
        out = updater.download_verified(res["manifest"])
        if out.get("ok") and self.master_password:
            journal_tool.add(self.master_password, "update_downloaded", res["manifest"]["version"])
        return out

    def _load_state(self):
        settings = load_settings()
        self.lang = settings["lang"]
        self.theme = settings["theme"]
        self.new_year = bool(settings.get("new_year", False))
        try:
            self._legacy_private = load_legacy_private()
        except Exception:
            self._legacy_private = {}
        self._private_migrated = False
        self._apply_behavior({})
        try:
            self.sync_password = secret_store.get_password() or ""
        except Exception:
            self.sync_password = ""
        self._session_stop = None
        self.tr = Translator(self.lang)
        self.encrypted = vault_core.vault_exists()
        self.legacy_master, self.legacy_entries = (None, []) if self.encrypted else load_legacy()
        self.user_name = "" if self.encrypted else load_user_name()

    def _behavior(self):
        return {
            "auto_lock_minutes": self.auto_lock_minutes,
            "clipboard_seconds": self.clipboard_seconds,
            "close_to_tray": self.close_to_tray,
            "hotkeys_enabled": self.hotkeys_enabled,
            "hotkeys": dict(self.hotkeys),
            "autostart": self.autostart,
            "password_reminder_days": self.password_reminder_days,
            "sync_mode": self.sync_mode,
            "sync_path": self.sync_path,
            "sync_user": self.sync_user,
            "has_sync_password": bool(self.sync_password),
            "sync_auto": self.sync_auto,
            "gen_profiles": list(self.gen_profiles),
        }

    def _strings(self, lang=None):
        code = lang or self.lang
        strings = dict(STRINGS.get(code, STRINGS[DEFAULT_LANG]))
        strings.update(EXTRA_I18N.get(code, {}))
        for key, value in EXTRA_EN.items():
            strings.setdefault(key, value)
        if code == "ru":
            strings.update(EXTRA_RU)
        return strings

    def _msg(self, msg_key, **kwargs):
        code = self.lang
        text = EXTRA_I18N.get(code, {}).get(msg_key)
        if text is None:
            if code == "ru":
                text = EXTRA_RU.get(msg_key)
            if text is None:
                text = EXTRA_EN.get(msg_key)
            if text is None:
                text = STRINGS.get(code, {}).get(msg_key) or STRINGS[DEFAULT_LANG].get(msg_key, msg_key)
        if kwargs:
            try:
                return text.format(**kwargs)
            except (KeyError, IndexError, ValueError):
                return text
        return text

    def _save_settings(self):
        save_settings(
            {"lang": self.lang, "theme": self.theme, "new_year": self.new_year},
            extra_private=(None if self._private_migrated else self._legacy_private),
        )

    def _palette_payload(self):
        return {"theme": self.theme, "new_year": self.new_year, "palette": theme.palette(self.theme), "base": theme.base_mode(self.theme)}

    def _level_name(self, password):
        return self.tr("lvl_" + strength_key(password))

    # --- bootstrap and settings ------------------------------------------------

    def bootstrap(self):
        self._load_state()
        return {
            "title": brand.APP_TITLE,
            "version": getattr(brand, "APP_VERSION", "1.3.0"),
            "lang": self.lang,
            "theme": self.theme,
            "new_year": self.new_year,
            "user_name": self.user_name,
            "has_vault": bool(self.encrypted or self.legacy_master),
            "factor_required": recovery.factor_required(),
            "encrypted": self.encrypted,
            "settings": self._behavior(),
            "categories": list(CATEGORIES),
            "entry_types": list(ENTRY_TYPES),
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
            return {"error": self._msg("err_unknown_lang")}
        self.lang = code
        self.tr = Translator(code)
        self._save_settings()
        return {"lang": code, "strings": self._strings()}

    def set_theme(self, theme_id):
        if theme_id not in theme.THEME_ORDER:
            return {"error": self._msg("err_unknown_theme")}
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
            return {"error": self._msg("err_bad_settings")}
        private_payload = any(k in payload for k in PRIVATE_KEYS) or "sync_password" in payload
        if private_payload and not self.master_password:
            return {"error": self._msg("status_auto_locked")}

        prospective_mode = payload.get("sync_mode", self.sync_mode)
        prospective_path = str(payload.get("sync_path", self.sync_path) or "").strip()
        if prospective_mode == "webdav" and prospective_path and not prospective_path.lower().startswith("https://"):
            return {"error": self._msg("err_webdav_https")}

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
        if "hotkeys" in payload and isinstance(payload.get("hotkeys"), dict):
            incoming = payload["hotkeys"]
            for action in ("toggle", "lock", "autotype", "search"):
                if action in incoming:
                    spec = str(incoming.get(action) or "").strip()[:40]
                    if not parse_hotkey(spec):
                        return {"error": self._msg("err_bad_hotkey", key=action)}
                    self.hotkeys[action] = spec
            if self.desktop is not None:
                try:
                    self.desktop.reload_hotkeys()
                except Exception:
                    pass
        if "autostart" in payload:
            value = bool(payload.get("autostart"))
            if value != self.autostart:
                autostart.set_autostart(value)
            self.autostart = value
        if "password_reminder_days" in payload:
            self.password_reminder_days = clamp(payload.get("password_reminder_days"), 0, 3650, self.password_reminder_days)
        if "sync_mode" in payload:
            mode = payload.get("sync_mode")
            if mode in ("off", "folder", "webdav"):
                self.sync_mode = mode
        if "sync_path" in payload:
            self.sync_path = str(payload.get("sync_path") or "").strip()
        if "sync_user" in payload:
            self.sync_user = str(payload.get("sync_user") or "").strip()
        secret_ok = True
        if "sync_password" in payload:
            new_secret = str(payload.get("sync_password") or "")
            if new_secret:
                self.sync_password = new_secret
                try:
                    secret_ok = bool(secret_store.set_password(new_secret))
                except Exception:
                    secret_ok = False
        if "sync_auto" in payload:
            self.sync_auto = bool(payload.get("sync_auto"))
        changed_private = any(k in payload for k in PRIVATE_KEYS)
        meta_ok = True
        if changed_private:
            meta_ok = self._save_private_meta()
        self._save_settings()
        if not meta_ok:
            return {"error": self._msg("err_meta_save")}
        if not secret_ok:
            return {"ok": True, "settings": self._behavior(), "status": self._msg("err_secure_store")}
        return {"ok": True, "settings": self._behavior(), "status": self._msg("status_settings_saved")}

    # --- auth -------------------------------------------------------------------

    def save_name(self, name):
        name = (name or "").strip()[:200]
        if not name:
            return {"error": self.tr("err_name_empty")}
        # Имя остаётся только в памяти до создания/открытия сейфа и попадёт
        # в зашифрованные метаданные data/multipass.dat — без name.txt.
        self.user_name = name
        next_mode = "login" if (self.encrypted or self.legacy_master) else "create"
        return {"ok": True, "user_name": name, "next": next_mode}

    def _login_failed(self):
        fails, delay = login_guard.register_failure()
        login_guard.record_attempt(False)
        if fails >= 3:
            desktop = getattr(self, "desktop", None)
            if desktop is not None and getattr(desktop, "ready", False):
                try:
                    desktop.notify("MultiPass", self._localized("Серия неудачных попыток входа: %d" % fails, "Failed login attempts: %d" % fails))
                except Exception:
                    pass
        if delay:
            return {"error": self._msg("err_login_locked", sec=int(delay)), "locked_for": delay, "fails": fails}
        return {"error": self.tr("err_master_wrong"), "fails": fails}

    def _notify_reminders(self):
        try:
            if self._reminders_notified or self.desktop is None or not getattr(self.desktop, "ready", False):
                return
            reminders = audit_tool.reminders(self.entries, self.password_reminder_days)
            if not reminders:
                return
            self._reminders_notified = True
            self.desktop.notify(self._msg("notify_reminders_title"), self._msg("reminders_toast", n=len(reminders)))
        except Exception:
            pass

    def auth(self, mode, password, repeat="", factor=""):
        if mode == "login":
            remaining = login_guard.locked_for()
            if remaining > 0:
                return {"error": self._msg("err_login_locked", sec=int(remaining) + 1), "locked_for": remaining}
            if not password:
                return {"error": self.tr("err_master_empty")}
            factor_secret = None
            if recovery.factor_required():
                if not factor:
                    return {"error": self._localized("Введите путь к ключевому файлу или два кода восстановления MPR1-...", "Enter keyfile path or two MPR1-... recovery codes."), "needs_factor": True}
                try:
                    factor_secret = recovery.resolve_factor_spec(factor)
                    crypto.set_second_factor(factor_secret)
                except Exception:
                    crypto.set_second_factor(None)
                    return {"error": self._localized("Не удалось прочитать ключевой файл или коды восстановления.", "Could not read keyfile or recovery codes."), "needs_factor": True}
            else:
                crypto.set_second_factor(None)
            self.factor_secret = factor_secret
            if self.encrypted:
                data = load_all(password)
                if data is None:
                    crypto.set_second_factor(None)
                    self.factor_secret = None
                    return self._login_failed()
                login_guard.reset()
                login_guard.record_attempt(True)
                self.master_password = password
                self.entries = data["entries"]
                self.trash = data["trash"]
                stored_meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
                meta = self._build_private_meta(stored_meta)
                meta_saved = True
                if meta != stored_meta:
                    try:
                        meta_saved = bool(vault_core.save_meta(password, meta))
                    except Exception:
                        meta_saved = False
                if meta_saved:
                    self._apply_meta(meta)
                    self._cleanup_legacy_private_files()
                else:
                    fallback = dict(stored_meta)
                    if not fallback.get("name"):
                        fallback["name"] = load_user_name()
                    self._apply_meta(fallback)
                self._reload_hotkeys()
                self._reminders_notified = False
                journal_tool.add(password, "login_ok", self.user_name or "")
                self._notify_reminders()
                return {"ok": True, "next": "main", "entries": self.entries, "trash": self.trash,
                        "user_name": self.user_name, "settings": self._behavior(), "status": ""}
            if password != (self.legacy_master or ""):
                return self._login_failed()
            login_guard.reset()
            login_guard.record_attempt(True)
            self.master_password = password
            self.entries = normalize_entries(self.legacy_entries)
            self.trash = []
            meta = self._build_private_meta({})
            if master_password_problem(password):
                return {"ok": True, "next": "reset"}
            try:
                save_entries(password, self.entries, self.trash, cleanup_legacy=True, meta=meta)
            except OSError as exc:
                return {"error": self.tr("err_encrypt_failed", err=exc)}
            self.encrypted = True
            self.legacy_master, self.legacy_entries = None, []
            self._apply_meta(meta)
            self._cleanup_legacy_private_files()
            self._reload_hotkeys()
            journal_tool.add(password, "login_ok", self.user_name or "")
            self._notify_reminders()
            return {"ok": True, "next": "main", "entries": self.entries, "trash": self.trash,
                    "user_name": self.user_name, "settings": self._behavior(), "status": self.tr("status_encrypted_welcome")}
        if mode in ("create", "reset"):
            crypto.set_second_factor(None)
            self.factor_secret = None
            problem = master_password_problem(password)
            if problem == "short":
                return {"error": self._msg("err_master_min", n=MIN_MASTER_LENGTH)}
            if problem == "weak":
                return {"error": self._msg("err_master_weak")}
            breach = security_extra.hibp_count(password)
            if breach:
                return {"error": self._localized("Мастер-пароль найден в утечках (%d раз). Придумайте другой." % breach, "This master password appears in breaches (%d times). Choose another." % breach)}
            if password != repeat:
                return {"error": self.tr("err_repeat_mismatch")}
            entries = [] if mode == "create" else self.entries
            trash = [] if mode == "create" else self.trash
            status = self.tr("status_master_saved") if mode == "create" else self.tr("status_master_changed")
            meta = self._build_private_meta({})
            try:
                save_entries(password, entries, trash, cleanup_legacy=True, meta=meta)
            except OSError as exc:
                return {"error": self.tr("err_save_failed", err=exc)}
            self.master_password = password
            self.entries = entries
            self.trash = trash
            self.encrypted = True
            self.legacy_master, self.legacy_entries = None, []
            self._apply_meta(meta)
            self._cleanup_legacy_private_files()
            self._reload_hotkeys()
            login_guard.reset()
            login_guard.record_attempt(True)
            journal_tool.add(password, "master_set" if mode == "create" else "master_changed", "")
            return {"ok": True, "next": "main", "entries": entries, "trash": trash,
                    "user_name": self.user_name, "settings": self._behavior(), "status": status}
        return {"error": self._msg("err_unknown_mode")}

    def panic(self):
        try:
            clipboard_tool.clear_if_owned()
        except Exception:
            pass
        self.lock()
        try:
            self._hide_window()
        except Exception:
            pass
        self._eval_js("window.__externalAction && window.__externalAction('lock')")
        return {"ok": True, "next": "login"}

    def lock(self):
        clipboard_tool.clear_if_owned()
        self.master_password = None
        self.factor_secret = None
        crypto.set_second_factor(None)
        self.reauth_until = 0.0
        self.entries = []
        self.trash = []
        self._reminders_notified = False
        self._apply_behavior({})
        self.user_name = ""
        return {"ok": True, "next": "login"}

    def system_idle_seconds(self):
        return system_idle_seconds()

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
                    options["words"] = max(3, min(10, int(options.get("words", DEFAULT_PASSPHRASE_WORDS))))
                except (TypeError, ValueError):
                    options["words"] = DEFAULT_PASSPHRASE_WORDS
                options["separator"] = str(options.get("separator") or "-")[:4]
                options["capitalize"] = bool(options.get("capitalize", False))
                options["digits_tail"] = bool(options.get("digits_tail", False))
        password = generate_by_options(options, self.master_password)
        result = {"ok": True, "password": password, "strength": self.strength(password), "status": self.tr("status_generated", n=len(password))}
        if isinstance(payload, dict) and options.get("preset") == "passphrase":
            result["entropy_bits"] = passphrase_entropy(options.get("words", DEFAULT_PASSPHRASE_WORDS), bool(options.get("digits_tail")))
        return result

    # --- entries ----------------------------------------------------------------

    def save_entry(self, payload):
        service = (payload.get("service") or "").strip()
        login = (payload.get("login") or "").strip()
        password = payload.get("password") or ""
        raw_type = payload.get("type")
        if raw_type in ENTRY_TYPES:
            entry_type = raw_type
        else:
            entry_type = "note" if raw_type == "note" else "password"
        if entry_type == "note":
            if not service:
                service = self._msg("note_default_title")
        elif not service:
            return {"error": self.tr("status_need_service")}
        if entry_type != "note":
            if entry_type == "password" and not password:
                return {"error": self.tr("status_need_password")}
            if password and password == self.master_password:
                return {"error": self.tr("status_same_master")}
        category = str(payload.get("category") or "other")
        if category not in CATEGORIES:
            category = "other"
        folder = str(payload.get("folder") or "").strip()[:64]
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
        totp = str(payload.get("totp") or "").strip() if entry_type != "note" else ""
        if totp and totp_tool.parse_secret(totp) is None:
            return {"error": self._msg("status_totp_invalid")}
        url = str(payload.get("url") or "").strip()[:500]
        favorite = bool(payload.get("favorite", False))
        pinned = bool(payload.get("pinned", False))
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
                if len(attachments) >= vault_core.MAX_ATTACHMENTS:
                    return {"error": self._localized("Слишком много вложений.", "Too many attachments.")}
                if size > MAX_ATTACHMENT_BYTES:
                    return {"error": self._msg("att_too_big")}
                total_bytes += size
                if total_bytes > MAX_ATTACHMENTS_TOTAL:
                    return {"error": self._msg("att_total_too_big")}
                safe_name = security_extra.safe_attachment_name(item.get("name"))
                attachments.append({"id": str(item.get("id") or secrets.token_hex(6)), "name": safe_name, "size": size, "mime": str(item.get("mime") or ""), "data": data, "dangerous": security_extra.suspicious_attachment(safe_name)})

        is_new = bool(payload.get("is_new"))
        index = payload.get("index")
        now = time.time()
        if is_new:
            record = new_entry(service, login, password, now, entry_type=entry_type)
            record.update({"category": category, "folder": folder, "tags": tags, "notes": notes, "totp": totp, "attachments": attachments, "url": url, "favorite": favorite, "pinned": pinned})
            self.entries.append(record)
            index = len(self.entries) - 1
            try:
                save_entries(self.master_password, self.entries, self.trash)
            except OSError as exc:
                self.entries.pop()
                return {"error": self.tr("status_save_failed", err=exc)}
            action = self.tr("status_added")
            journal_tool.add(self.master_password, "entry_add", service)
        else:
            if not isinstance(index, int) or not (0 <= index < len(self.entries)):
                return {"error": self.tr("status_save_failed", err="index")}
            old = copy.deepcopy(self.entries[index])
            record = copy.deepcopy(old)
            record.update({"type": entry_type, "service": service, "login": login, "password": password, "category": category, "folder": folder, "tags": tags, "notes": notes, "totp": totp, "attachments": attachments, "url": url, "favorite": favorite, "pinned": pinned, "updated": now})
            if entry_type != "note" and old.get("password") != password:
                history = list(old.get("history") or [])
                history.append({"pwd": old.get("password", ""), "at": old.get("password_changed") or old.get("updated") or now})
                record["history"] = history[-MAX_HISTORY:]
                record["password_changed"] = now
            self.entries[index] = record
            try:
                save_entries(self.master_password, self.entries, self.trash)
            except OSError as exc:
                self.entries[index] = old
                return {"error": self.tr("status_save_failed", err=exc)}
            action = self.tr("status_updated")
            journal_tool.add(self.master_password, "entry_update", service)
        if self.sync_auto and self.sync_mode != "off":
            try:
                sync_res = self._do_sync()
                if sync_res and sync_res.get("ok") and sync_res.get("entries") is not None:
                    self.entries = sync_res["entries"]
                    index = min(index, len(self.entries) - 1) if self.entries else index
            except Exception:
                pass
        if entry_type == "note":
            status = self._msg("status_note_saved")
        else:
            status = self.tr("status_saved_strength", action=action, level=self._level_name(password))
        return {"ok": True, "entries": self.entries, "index": index, "is_new": False, "status": status}

    def delete_entry(self, index):
        if not self._reauth_ok():
            return {"error": self._reauth_error()}
        if not isinstance(index, int) or not (0 <= index < len(self.entries)):
            return {"error": self.tr("status_delete_failed", err="index")}
        service = self.entries[index].get("service", "")
        removed = copy.deepcopy(self.entries.pop(index))
        removed["deleted_at"] = time.time()
        previous_trash = list(self.trash)
        self.trash = ([removed] + self.trash)[:vault_core.MAX_TRASH]
        try:
            save_entries(self.master_password, self.entries, self.trash)
        except OSError as exc:
            self.entries.insert(index, removed)
            self.trash = previous_trash
            return {"error": self.tr("status_delete_failed", err=exc)}
        journal_tool.add(self.master_password, "entry_delete", service)
        next_index = min(index, len(self.entries) - 1) if self.entries else None
        return {"ok": True, "entries": self.entries, "trash": self.trash_list(), "index": next_index, "status": self._msg("status_moved_trash", service=service)}

    # --- trash ------------------------------------------------------------------

    def trash_list(self):
        out = []
        for index, entry in enumerate(self.trash):
            out.append({
                "index": index,
                "service": entry.get("service", ""),
                "login": entry.get("login", ""),
                "type": entry.get("type", "password"),
                "deleted_at": entry.get("deleted_at"),
            })
        return out

    def restore_trash(self, index):
        if not isinstance(index, int) or not (0 <= index < len(self.trash)):
            return {"error": self._msg("status_trash_failed")}
        entry = copy.deepcopy(self.trash[index])
        entry.pop("deleted_at", None)
        entry["updated"] = time.time()
        self.trash.pop(index)
        self.entries.append(entry)
        try:
            save_entries(self.master_password, self.entries, self.trash)
        except OSError as exc:
            self.entries.pop()
            self.trash.insert(index, entry)
            return {"error": self.tr("status_save_failed", err=exc)}
        journal_tool.add(self.master_password, "entry_restore", entry.get("service", ""))
        return {"ok": True, "entries": self.entries, "trash": self.trash_list(), "status": self._msg("status_restored", service=entry.get("service", ""))}

    def purge_trash(self, index):
        if not isinstance(index, int) or not (0 <= index < len(self.trash)):
            return {"error": self._msg("status_trash_failed")}
        removed = self.trash.pop(index)
        try:
            save_entries(self.master_password, self.entries, self.trash)
        except OSError as exc:
            self.trash.insert(index, removed)
            return {"error": self.tr("status_save_failed", err=exc)}
        journal_tool.add(self.master_password, "trash_purge", removed.get("service", ""))
        return {"ok": True, "trash": self.trash_list(), "status": self._msg("status_purged")}

    def empty_trash(self):
        previous = list(self.trash)
        self.trash = []
        try:
            save_entries(self.master_password, self.entries, self.trash)
        except OSError as exc:
            self.trash = previous
            return {"error": self.tr("status_save_failed", err=exc)}
        journal_tool.add(self.master_password, "trash_empty", str(len(previous)))
        return {"ok": True, "trash": [], "status": self._msg("status_trash_emptied")}

    # --- journal ----------------------------------------------------------------

    def journal(self, limit=200):
        if not self.master_password:
            return {"events": []}
        events = journal_tool.recent(self.master_password, limit)
        for attempt in login_guard.failed_attempts(limit):
            events.append({"at": attempt.get("at"), "kind": "login_fail", "text": "", "meta": {}})
        events.sort(key=lambda item: item.get("at") or 0, reverse=True)
        return {"events": events[:limit]}

    def clear_journal(self):
        if not self.master_password:
            return {"error": self._msg("status_auto_locked")}
        journal_tool.save(self.master_password, [])
        return {"ok": True, "status": self._msg("status_journal_cleared")}

    # --- TOTP, audit, clipboard, attachments -----------------------------------

    def totp_code(self, secret):
        if not (secret or "").strip():
            return {"empty": True}
        info = totp_tool.generate_code(secret)
        if info is None:
            return {"error": self._msg("status_totp_invalid")}
        return {"ok": True, **info}

    def audit(self):
        days = self.password_reminder_days if self.password_reminder_days and self.password_reminder_days > 0 else 180
        return audit_tool.analyze(self.entries, old_days=days)

    def reminders(self):
        return audit_tool.reminders(self.entries, self.password_reminder_days)

    def breach_check(self):
        seen = {}
        for index, entry in enumerate(self.entries):
            if entry.get("type") == "note":
                continue
            pwd = entry.get("password") or ""
            if pwd and pwd not in seen:
                seen[pwd] = [index]
            elif pwd:
                seen[pwd].append(index)
        issues = []
        cache = {}
        for pwd, idxs in seen.items():
            digest = hashlib.sha1(pwd.encode("utf-8")).hexdigest().upper()
            prefix, suffix = digest[:5], digest[5:]
            if prefix not in cache:
                try:
                    req = urllib.request.Request("https://api.pwnedpasswords.com/range/" + prefix, headers={"User-Agent": "MultiPass/1.2.2"})
                    with urllib.request.urlopen(req, timeout=15) as resp:
                        text = resp.read().decode("ascii", "ignore")
                    counts = {}
                    for line in text.splitlines():
                        if ":" in line:
                            s_part, cnt = line.split(":", 1)
                            try:
                                counts[s_part.strip().upper()] = int(cnt.strip())
                            except ValueError:
                                pass
                    cache[prefix] = counts
                except Exception as exc:
                    return {"error": str(exc)}
            count = cache[prefix].get(suffix, 0)
            if count:
                for i in idxs:
                    e = self.entries[i]
                    issues.append({"index": i, "service": e.get("service", ""), "login": e.get("login", ""), "count": count})
        for entry in self.entries:
            entry["breach"] = 0
        for issue in issues:
            self.entries[issue["index"]]["breach"] = issue["count"]
        try:
            save_entries(self.master_password, self.entries, self.trash)
        except OSError:
            pass
        return {"ok": True, "breached": len(issues), "checked": len(seen), "issues": issues, "entries": self.entries}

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
            result = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=(self._msg("files_all"),))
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
        safe_name = security_extra.safe_attachment_name(os.path.basename(path))
        return {"ok": True, "attachment": {"id": secrets.token_hex(6), "name": safe_name, "size": len(raw), "mime": mime, "data": base64.b64encode(raw).decode("ascii"), "dangerous": security_extra.suspicious_attachment(safe_name)}}

    def save_attachment(self, name, data):
        if self._window is None:
            return None
        safe_name = security_extra.safe_attachment_name(name)
        try:
            result = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename=safe_name, file_types=(self._msg("files_all"),))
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
        problem = master_password_problem(new)
        if problem == "short":
            return {"error": self._msg("err_master_min", n=MIN_MASTER_LENGTH)}
        if problem == "weak":
            return {"error": self._msg("err_master_weak")}
        breach = security_extra.hibp_count(new)
        if breach:
            return {"error": self._localized("Новый мастер-пароль найден в утечках (%d раз). Придумайте другой." % breach, "This new master password appears in breaches (%d times). Choose another." % breach)}
        if new != repeat:
            return {"error": self.tr("err_change_mismatch")}
        if new == current:
            return {"error": self.tr("err_change_same")}
        try:
            save_entries(new, self.entries, self.trash, meta=self._private_meta())
        except OSError as exc:
            return {"error": self.tr("err_save_failed", err=exc)}
        old_password = self.master_password
        self.master_password = new
        if old_password:
            events = journal_tool.load(old_password)
            journal_tool.save(new, events)
        journal_tool.add(new, "master_changed", "")
        return {"ok": True, "status": self.tr("status_changed")}

    def choose_export_path(self):
        if self._window is None:
            return None
        try:
            result = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename="multipass-export.mpvault", file_types=(self._msg("files_vault"), self._msg("files_all")))
        except Exception:
            return None
        return _file_path(result)

    def export_vault(self, path, password, repeat):
        if not self._reauth_ok():
            return {"error": self._reauth_error()}
        problem = master_password_problem(password)
        if problem == "short":
            return {"error": self._msg("err_master_min", n=MIN_MASTER_LENGTH)}
        if problem == "weak":
            return {"error": self._msg("err_master_weak")}
        if password != repeat:
            return {"error": self.tr("err_export_mismatch")}
        try:
            export_entries(path, password, self.entries)
        except OSError as exc:
            return {"error": self.tr("err_export_failed", err=exc)}
        journal_tool.add(self.master_password, "export", os.path.basename(str(path or "")))
        self.reauth_until = 0.0
        return {"ok": True, "status": self.tr("status_exported", n=len(self.entries))}

    def choose_import_path(self):
        if self._window is None:
            return None
        try:
            result = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=(self._msg("files_vault"), self._msg("files_all")))
        except Exception:
            return None
        return _file_path(result)

    def import_vault(self, path, password):
        incoming = import_entries(path, password)
        if incoming is None:
            return {"error": self.tr("err_import_bad")}
        added, skipped = vault_core.dedupe_entries(incoming, self.entries)
        if not added:
            msg = self.tr("status_import_none")
            if skipped:
                msg += self._msg("import_duplicates", skipped=skipped)
            return {"ok": True, "entries": self.entries, "status": msg}
        self.entries.extend(added)
        try:
            save_entries(self.master_password, self.entries, self.trash)
        except OSError as exc:
            del self.entries[-len(added):]
            return {"error": self.tr("err_save_failed", err=exc)}
        journal_tool.add(self.master_password, "import", "mpvault")
        return {"ok": True, "entries": self.entries, "status": self.tr("status_imported", n=len(added))}

    # --- templates, URL, CSV, sync, tray shortcuts ------------------------------

    def open_url(self, url):
        url = str(url or "").strip()
        if not url:
            return {"error": self._msg("err_url_empty")}
        if not url.lower().startswith(("http://", "https://")):
            url = "https://" + url
        try:
            webbrowser.open(url)
        except Exception as exc:
            return {"error": str(exc)}
        return {"ok": True}

    def choose_csv_path(self):
        if self._window is None:
            return None
        try:
            result = self._window.create_file_dialog(
                webview.FileDialog.OPEN,
                file_types=(self._msg("files_csv"), self._msg("files_all")),
            )
        except Exception:
            return None
        return _file_path(result)

    def _localize_imported_entries(self, entries):
        defaults = {
            "Заметка": "import_default_note", "Note": "import_default_note",
            "Банковская карта": "import_default_card", "Bank card": "import_default_card",
            "Документ": "import_default_document", "Document": "import_default_document",
            "Запись": "import_default_entry", "Entry": "import_default_entry",
            "Без названия": "import_default_untitled", "Untitled": "import_default_untitled",
        }
        for entry in entries or []:
            key = defaults.get(str(entry.get("service") or "").strip())
            if key:
                entry["service"] = self._msg(key)

    def import_csv(self, path):
        try:
            incoming = csv_import.parse_csv(path)
            self._localize_imported_entries(incoming)
        except importers.ImportErrorSafe as exc:
            return {"error": self._msg(exc.key, **exc.params)}
        except Exception as exc:
            return {"error": str(exc)}
        added, skipped = vault_core.dedupe_entries(incoming, self.entries)
        if not added:
            return {"ok": True, "entries": self.entries, "status": self._msg("status_import_none_mgr", skipped=skipped)}
        self.entries.extend(added)
        try:
            save_entries(self.master_password, self.entries, self.trash)
        except OSError as exc:
            del self.entries[-len(added):]
            return {"error": self.tr("err_save_failed", err=exc)}
        journal_tool.add(self.master_password, "import", os.path.basename(str(path or "")))
        return {"ok": True, "entries": self.entries, "status": self._msg("status_imported_mgr", n=len(added), skipped=skipped)}

    def choose_import_file(self):
        if self._window is None:
            return None
        try:
            result = self._window.create_file_dialog(
                webview.FileDialog.OPEN,
                file_types=(
                    self._msg("files_managers"),
                    self._msg("files_csv"),
                    self._msg("files_json"),
                    self._msg("files_xml"),
                    self._msg("files_1pux"),
                    self._msg("files_kdbx"),
                    self._msg("files_all"),
                ),
            )
        except Exception:
            return None
        return _file_path(result)

    def import_manager(self, path):
        try:
            incoming = importers.parse_file(path)
            self._localize_imported_entries(incoming)
        except importers.ImportErrorSafe as exc:
            return {"error": self._msg(exc.key, **exc.params)}
        except Exception as exc:
            return {"error": str(exc)}
        added, skipped = vault_core.dedupe_entries(incoming, self.entries)
        if not added:
            return {"ok": True, "entries": self.entries, "status": self._msg("status_import_none_mgr", skipped=skipped)}
        self.entries.extend(added)
        try:
            save_entries(self.master_password, self.entries, self.trash)
        except OSError as exc:
            del self.entries[-len(added):]
            return {"error": self.tr("err_save_failed", err=exc)}
        journal_tool.add(self.master_password, "import", os.path.basename(str(path or "")))
        return {"ok": True, "entries": self.entries, "status": self._msg("status_imported_mgr", n=len(added), skipped=skipped)}

    # --- generator profiles, report, emergency kit, backups ---------------------

    def save_gen_profile(self, name, options):
        if not self.master_password:
            return {"error": self._msg("status_auto_locked")}
        name = str(name or "").strip()[:40]
        if not name:
            return {"error": self._msg("gen_profile_name")}
        if not isinstance(options, dict):
            return {"error": self._msg("err_bad_options")}

        def clamp(value, low, high, fallback):
            try:
                return max(low, min(high, int(value)))
            except (TypeError, ValueError):
                return fallback

        preset = str(options.get("preset") or "strong")
        if preset not in ("strong", "easy", "pin", "passphrase", "custom"):
            preset = "strong"
        profile = {
            "name": name,
            "preset": preset,
            "length": clamp(options.get("length"), 4, 64, 16),
            "words": clamp(options.get("words"), 3, 10, 6),
            "separator": str(options.get("separator") or "-")[:4],
            "capitalize": bool(options.get("capitalize", False)),
            "upper": bool(options.get("upper", True)),
            "lower": bool(options.get("lower", True)),
            "digits": bool(options.get("digits", True)),
            "symbols": bool(options.get("symbols", True)),
            "exclude_similar": bool(options.get("exclude_similar", False)),
        }
        self.gen_profiles = [p for p in self.gen_profiles if str(p.get("name", "")).lower() != name.lower()]
        self.gen_profiles.append(profile)
        self.gen_profiles = self.gen_profiles[-20:]
        if not self._save_private_meta():
            return {"error": self._msg("err_meta_save")}
        return {"ok": True, "gen_profiles": self.gen_profiles, "status": self._msg("status_profile_saved")}

    def delete_gen_profile(self, name):
        if not self.master_password:
            return {"error": self._msg("status_auto_locked")}
        name = str(name or "")
        self.gen_profiles = [p for p in self.gen_profiles if str(p.get("name", "")) != name]
        if not self._save_private_meta():
            return {"error": self._msg("err_meta_save")}
        return {"ok": True, "gen_profiles": self.gen_profiles, "status": self._msg("status_profile_deleted")}

    def _report_html(self):
        days = self.password_reminder_days if self.password_reminder_days and self.password_reminder_days > 0 else 180
        result = audit_tool.analyze(self.entries, old_days=days)
        reminders = audit_tool.reminders(self.entries, self.password_reminder_days)
        esc = lambda s: str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        rows = []
        for issue in result.get("issues") or []:
            parts = []
            for code in issue.get("codes") or []:
                if code == "weak":
                    parts.append(self._msg("audit_issue_weak"))
                elif code == "reused":
                    parts.append(self._msg("audit_issue_reused", n=issue.get("reuse_count") or 2))
                elif code == "old":
                    parts.append(self._msg("audit_issue_old", days=issue.get("days") or days))
                elif code == "short":
                    parts.append(self._msg("audit_issue_short"))
            rows.append("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (esc(issue.get("service")), esc(issue.get("login")), esc("; ".join(parts))))
        rem_rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (esc(r.get("service")), esc(r.get("login")), esc(r.get("days"))) for r in reminders)
        stamp = time.strftime("%d.%m.%Y %H:%M")
        return f"""<!DOCTYPE html>
<html lang="{esc(self.lang)}"><head><meta charset="utf-8"><title>{esc(self._msg('report_title'))}</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:32px;color:#111}}
h1{{font-size:22px}} h2{{font-size:16px;margin-top:24px}}
table{{border-collapse:collapse;width:100%;margin-top:8px}}
th,td{{border:1px solid #bbb;padding:6px 8px;text-align:left;font-size:13px}}
th{{background:#eee}} .muted{{color:#555;font-size:12px}}
@media print{{body{{margin:12mm}}}}
</style></head><body>
<h1>MultiPass — {esc(self._msg('report_title'))}</h1>
<p class="muted">{esc(self._msg('report_generated'))}: {esc(stamp)} · {esc(brand.APP_TITLE)} {esc(getattr(brand, 'APP_VERSION', '1.2.2'))}</p>
<p>{esc(self._msg('audit_total'))}: {esc(result.get('total', 0))} · {esc(self._msg('audit_weak'))}: {esc(result.get('weak', 0))} · {esc(self._msg('audit_reused'))}: {esc(result.get('reused', 0))} · {esc(self._msg('audit_old'))}: {esc(result.get('old', 0))} · {esc(self._msg('audit_score'))}: {esc(result.get('score', 100))}</p>
<h2>{esc(self._msg('report_issues'))}</h2>
<table><tr><th>{esc(self._msg('field_service'))}</th><th>{esc(self._msg('field_login'))}</th><th>{esc(self._msg('report_problem'))}</th></tr>{''.join(rows) or '<tr><td colspan="3">' + esc(self._msg('audit_good')) + '</td></tr>'}</table>
<h2>{esc(self._msg('report_reminders'))}</h2>
<table><tr><th>{esc(self._msg('field_service'))}</th><th>{esc(self._msg('field_login'))}</th><th>{esc(self._msg('report_days'))}</th></tr>{rem_rows or '<tr><td colspan="3">—</td></tr>'}</table>
</body></html>"""

    def choose_report_path(self):
        if self._window is None:
            return None
        try:
            default = "MultiPass-audit-" + time.strftime("%Y-%m-%d") + ".html"
            result = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename=default, file_types=(self._msg("files_html"), self._msg("files_all")))
        except Exception:
            return None
        return _file_path(result)

    def export_audit_report(self, path):
        if not path:
            return {"error": self._msg("status_report_failed")}
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self._report_html())
        except OSError as exc:
            return {"error": str(exc)}
        return {"ok": True, "path": path, "status": self._msg("status_report_saved")}

    def _emergency_kit_html(self):
        stamp = time.strftime("%d.%m.%Y %H:%M")
        esc = lambda s: str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        backups = vault_core.list_backups()
        backup_lines = "".join("<li>%s</li>" % esc(b.get("name")) for b in backups[:10]) or "<li>—</li>"
        return f"""<!DOCTYPE html>
<html lang="{esc(self.lang)}"><head><meta charset="utf-8"><title>MultiPass — Emergency Kit</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:32px;color:#111;line-height:1.5}}
h1{{font-size:22px}} h2{{font-size:16px;margin-top:22px}} code{{background:#f2f2f2;padding:1px 4px}}
.box{{border:1px solid #999;padding:12px;border-radius:6px;margin-top:10px}}
@media print{{body{{margin:12mm}}}}</style></head><body>
<h1>MultiPass — {esc(self._msg('kit_title'))}</h1>
<p class="muted">{esc(self._msg('kit_generated'))}: {esc(stamp)} · {esc(brand.APP_TITLE)} {esc(getattr(brand, 'APP_VERSION', '1.2.2'))}</p>
<h2>{esc(self._msg('kit_where'))}</h2>
<ul><li>{esc(self._msg('kit_vault'))}: <code>{esc(VAULT_FILE)}</code></li>
<li>{esc(self._msg('kit_backup'))}: <code>{esc(BACKUP_FILE)}</code></li>
<li>{esc(self._msg('kit_backups'))}: <code>{esc(BACKUPS)}</code></li></ul>
<h2>{esc(self._msg('kit_backup_list'))}</h2><ul>{backup_lines}</ul>
<h2>{esc(self._msg('kit_warning'))}</h2>
<p>{esc(self._msg('kit_warning_text'))}</p>
<div class="box">{esc(self._msg('kit_master_line'))}: ________________________________</div>
<h2>{esc(self._msg('kit_restore'))}</h2>
<ol><li>{esc(self._msg('kit_restore_1'))}</li><li>{esc(self._msg('kit_restore_2'))}</li><li>{esc(self._msg('kit_restore_3'))}</li><li>{esc(self._msg('kit_restore_4'))}</li></ol>
</body></html>"""

    def choose_kit_path(self):
        if self._window is None:
            return None
        try:
            result = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename="MultiPass-Emergency-Kit.html", file_types=(self._msg("files_html"), self._msg("files_all")))
        except Exception:
            return None
        return _file_path(result)

    def export_emergency_kit(self, path):
        if not path:
            return {"error": self._msg("status_kit_failed")}
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self._emergency_kit_html())
        except OSError as exc:
            return {"error": str(exc)}
        return {"ok": True, "path": path, "status": self._msg("status_kit_saved")}

    def backups_list(self):
        return {"backups": vault_core.list_backups()}

    def restore_backup(self, name):
        if not self.master_password:
            return {"error": self._msg("status_auto_locked")}
        if not self._reauth_ok():
            return {"error": self._reauth_error()}
        data = vault_core.restore_backup(name, self.master_password)
        if data is None:
            return {"error": self._msg("status_backup_failed")}
        self.entries = data["entries"]
        self.trash = data["trash"]
        self._apply_meta(data.get("meta") or {})
        self._reload_hotkeys()
        journal_tool.add(self.master_password, "backup_restore", str(name))
        self.reauth_until = 0.0
        return {"ok": True, "entries": self.entries, "trash": self.trash_list(),
                "user_name": self.user_name, "settings": self._behavior(), "status": self._msg("status_backup_restored")}

    def choose_sync_folder(self):
        if self._window is None:
            return None
        try:
            result = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        except Exception:
            return None
        return _file_path(result)

    def _do_sync(self):
        if not self.master_password:
            return {"error": self._msg("sync_login_required")}
        if self.sync_mode == "off":
            return {"error": self._msg("sync_disabled")}
        return sync_tool.sync_vault(self.sync_mode, self.sync_path, self.sync_user, self.sync_password, self.master_password, tr=lambda k, **kw: self._msg(k, **kw))

    def sync_now(self):
        res = self._do_sync()
        if res.get("ok") and res.get("entries") is not None:
            self.entries = res["entries"]
            try:
                data = load_all(self.master_password)
                if data:
                    self.trash = data["trash"]
                    self._apply_meta(data.get("meta") or {})
                    self._reload_hotkeys()
                    res["user_name"] = self.user_name
                    res["settings"] = self._behavior()
            except Exception:
                pass
        return res

    def _tray_menu_items(self):
        if not self.master_password:
            return []
        items = []
        for e in self.entries:
            if e.get("type") == "note" or not e.get("password"):
                continue
            if not (e.get("favorite") or e.get("pinned")):
                continue
            label = "🔑 " + (e.get("service") or "").strip()
            if e.get("login"):
                label += " — " + e.get("login")
            items.append((label, lambda entry=e: self._tray_copy_password(entry)))
            if len(items) >= 10:
                break
        return items

    def _tray_copy_password(self, entry):
        pwd = entry.get("password") or ""
        if not pwd:
            return
        seconds = int(self.clipboard_seconds or 0)
        if clipboard_tool.available():
            clipboard_tool.copy_with_autoclear(pwd, seconds)

    def _tray_search(self):
        self._show_window()
        self._eval_js("window.__externalAction && window.__externalAction('search')")

    def _lock_from_session(self):
        self.lock()
        self._eval_js("window.__externalAction && window.__externalAction('lock')")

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
                if not autotype_target_allowed():
                    return {"error": self._msg("err_autotype_window")}
                type_sequence(login or "", password or "", code)
            finally:
                time.sleep(0.15)
                self._show_window()
            return {"ok": True, "status": self._msg("status_autotype_done")}
        return {"error": self._msg("err_autotype_windows_only")}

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
        if self._session_stop is not None:
            self._session_stop.set()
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
            security_extra.disable_crash_dumps()
            security_extra.protect_window(brand.APP_TITLE)
            self.desktop = DesktopIntegration({
                "show": self._tray_show,
                "hide": self._tray_hide,
                "toggle": self._tray_toggle,
                "lock": self._tray_lock,
                "autotype": self._tray_autotype,
                "search": self._tray_search,
                "panic": self.panic,
                "exit": self.exit_app,
                "menu_items": self._tray_menu_items,
                "lang": lambda: self.lang,
                "hotkeys_enabled": lambda: self.hotkeys_enabled,
                "hotkeys": lambda: dict(self.hotkeys),
            })
            self.desktop.start()
            self._session_stop = threading.Event()
            threading.Thread(target=run_session_lock_monitor, args=(self._lock_from_session, self._session_stop), daemon=True).start()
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
