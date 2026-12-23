import os
import sys
import tkinter as tk
from tkinter import BooleanVar, StringVar, filedialog, messagebox

import customtkinter as ctk
from zxcvbn import zxcvbn

import theme
import vault_core
from brand import APP_TITLE
from i18n import DEFAULT_LANG, LANGS, Translator
from paths import BASE, ICON_PATH
from passwords import generate_password, strength_key, strength_level
from profile import load_user_name, save_user_name
from settings import load_settings, save_settings
from ui_auth import AuthMixin
from ui_base import BaseMixin
from ui_dialogs import DialogsMixin
from ui_main import MainMixin
from vault_core import NAME_FILE, SERVICES, export_entries, import_entries, load_entries, load_legacy, save_entries

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

WINDOW_WIDTH, WINDOW_HEIGHT = 1220, 800


class MultiPassApp(AuthMixin, MainMixin, DialogsMixin, BaseMixin, ctk.CTk):
    def __init__(self):
        settings = load_settings()
        self.lang = settings["lang"]
        self.theme = settings["theme"]
        self.new_year = bool(settings.get("new_year", False))
        self.tr = Translator(self.lang)
        self.p = theme.palette(self.theme)
        super().__init__(fg_color=self.p["BG"])
        self.overrideredirect(True)
        self._apply_icon()
        self._load_icons()
        self.title(APP_TITLE)
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(1060, 720)
        self._center_window(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.user_name = load_user_name()
        self.master_password = None
        self.entries = []
        self.editing_index = None
        self.is_new = False
        self.visible_indices = []
        self.row_widgets = []
        self.empty_label = None
        self._fade_job = None
        self._strength_jobs = []
        self._strength_filled = 0
        self._resize_job = None
        self._region_job = None
        self._bg_label = None
        self._bg_image = None
        self._bg_w, self._bg_h = WINDOW_WIDTH, WINDOW_HEIGHT
        self._bg_cache = {}
        self._last_configured_size = None
        self._maximized = False
        self._saved_geometry = None
        self._resizing = False
        self._resize_edge = None
        self._resize_start = None
        self._drag_offset = None
        self._cursor_shape = "arrow"
        self._popup = None
        self._ny_job = None
        self._ny_canvas = None
        self._ny_bulbs = []
        self._window_bar = None
        self._min_btn = None
        self._max_btn = None
        self._close_btn = None
        self.screen = None
        self.auth_mode = "login"
        self.service_var = StringVar()
        self.login_var = StringVar()
        self.password_var = StringVar()
        self.show_var = BooleanVar(value=False)
        self.length_var = StringVar(value="16")
        self.search_var = StringVar()
        self.encrypted = vault_core.vault_exists()
        self.legacy_master, self.legacy_entries = (None, []) if self.encrypted else load_legacy()
        self._bind_window_events()
        self._show_start_screen()
        self.after(40, self._finalize_chrome)

    def _finalize_chrome(self):
        self._apply_window_style()
        self._update_titlebar()
        self._apply_round_region()

    def _rebuild_ui(self):
        self.p = theme.palette(self.theme)
        self.configure(fg_color=self.p["BG"])
        if self.screen == "main":
            self._render_main(preserve=True)
        elif self.screen == "name":
            self.show_name_screen(keep=True)
        else:
            self.show_auth_screen(self.auth_mode, keep=True)


def main():
    app = MultiPassApp()
    app.mainloop()


if __name__ == "__main__":
    main()
