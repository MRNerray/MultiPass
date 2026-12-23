from tkinter import StringVar, filedialog

import customtkinter as ctk

import theme
from i18n import LANGS, Translator
from settings import save_settings
from ui_base import AuroraSelect
from vault_core import export_entries, import_entries, save_entries


class DialogsMixin:
    # --- settings window ---------------------------------------------------------

    def open_settings(self):
        p = self.p
        tr = self.tr
        win = ctk.CTkToplevel(self)
        win.title(tr("settings_title"))
        self._apply_toplevel_icon(win)
        win.configure(fg_color=p["BG"])
        win.resizable(False, False)
        win.transient(self)
        box = ctk.CTkFrame(win, fg_color=p["SURFACE"], border_width=1, border_color=p["BORDER"], corner_radius=20)
        box.pack(padx=14, pady=14)
        body = ctk.CTkFrame(box, fg_color="transparent")
        body.pack(padx=26, pady=22)
        ctk.CTkLabel(body, text=tr("settings_title"), font=self.font(22, "bold"), text_color=p["TEXT"], anchor="w").pack(fill="x")
        ctk.CTkLabel(
            body, text=tr("settings_sub"), font=self.font(12), text_color=p["MUTED"], anchor="w", justify="left", wraplength=560,
        ).pack(fill="x", pady=(4, 16))

        app_head = ctk.CTkFrame(body, fg_color="transparent")
        app_head.pack(fill="x")
        ctk.CTkLabel(
            app_head, text=tr("sec_appearance"), font=self.font(11, "bold", mono=True), text_color=p["ACCENT_LIGHT"], anchor="w",
        ).pack(side="left")
        ny_active = bool(getattr(self, "new_year", False))
        ny_text = "🎄 " + tr("ny_exit" if ny_active else "ny_enter")
        ny_btn = ctk.CTkButton(
            app_head, text=ny_text, command=lambda: self._settings_new_year(win),
            height=26, corner_radius=9, width=250,
            fg_color=p["ACCENT_SOFT"], hover_color=p["ACCENT_SOFT_HOVER"],
            text_color=p["ACCENT_LIGHT"], font=self.font(11, "bold"), border_width=0,
        )
        ny_btn.pack(side="right")
        grid = ctk.CTkFrame(body, fg_color="transparent")
        grid.pack(fill="x", pady=(8, 16))
        for index, theme_id in enumerate(theme.THEME_ORDER):
            card = self._theme_card(grid, theme_id, win)
            card.grid(row=index // 4, column=index % 4, padx=(0 if index % 4 == 0 else 8, 0), pady=(0, 8))

        lang_row = ctk.CTkFrame(body, fg_color="transparent")
        lang_row.pack(fill="x", pady=(0, 16))
        ctk.CTkLabel(lang_row, text=tr("sec_language"), font=self.font(13, "bold"), text_color=p["TEXT"]).pack(side="left")
        AuroraSelect(
            self, lang_row, values=list(LANGS.values()), value=LANGS.get(self.lang, ""),
            command=lambda value: self._settings_pick_language(value, win), width=230, height=38, fill=p["INPUT"],
        ).pack(side="right")

        ctk.CTkLabel(
            body, text=tr("sec_security"), font=self.font(11, "bold", mono=True), text_color=p["ACCENT_LIGHT"], anchor="w",
        ).pack(fill="x")
        sec_row = ctk.CTkFrame(body, fg_color="transparent")
        sec_row.pack(fill="x", pady=(8, 16))
        self._ghost_button(sec_row, tr("menu_change").rstrip("…"), lambda: self._settings_run(self.change_master_dialog, win), width=250, height=38).pack(side="left")
        self._ghost_button(sec_row, tr("btn_lock"), lambda: self._settings_run(self.lock, win), width=140, height=38).pack(side="left", padx=(10, 0))

        ctk.CTkLabel(
            body, text=tr("sec_data"), font=self.font(11, "bold", mono=True), text_color=p["ACCENT_LIGHT"], anchor="w",
        ).pack(fill="x")
        data_row = ctk.CTkFrame(body, fg_color="transparent")
        data_row.pack(fill="x", pady=(8, 16))
        self._ghost_button(data_row, tr("menu_export").rstrip("…"), lambda: self._settings_run(self.export_dialog, win), width=170, height=38).pack(side="left")
        self._ghost_button(data_row, tr("menu_import").rstrip("…"), lambda: self._settings_run(self.import_dialog, win), width=170, height=38).pack(side="left", padx=(10, 0))

        about = ctk.CTkFrame(body, fg_color=p["SURFACE_HI"], corner_radius=12)
        about.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(
            about, text=tr("about_line"), font=self.font(12), text_color=p["MUTED"], anchor="w",
        ).pack(fill="x", padx=14, pady=10)

        ctk.CTkLabel(body, text=tr("settings_hint"), font=self.font(11), text_color=p["MUTED"], anchor="w").pack(fill="x")

        win.bind("<Escape>", lambda _e: win.destroy())
        win.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - win.winfo_reqwidth()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - win.winfo_reqheight()) // 2
        win.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        win.after(30, win.focus_force)
        self._settings_win = win
        return win

    def _theme_card(self, parent, theme_id, win):
        pal = theme.palette(theme_id)
        selected = self.theme == theme_id
        card = ctk.CTkFrame(
            parent, fg_color=pal["BG"], border_width=2 if selected else 1,
            border_color=pal["ACCENT"] if selected else pal["BORDER_HI"],
            corner_radius=12, width=128, height=82, cursor="hand2",
        )
        card.pack_propagate(False)
        name = ctk.CTkLabel(card, text=theme.theme_name(theme_id), font=self.font(11, "bold"), text_color=pal["TEXT"])
        name.pack(pady=(14, 6))
        swatches = ctk.CTkFrame(card, fg_color="transparent")
        swatches.pack()
        parts = [name, swatches]
        for color in (pal["SURFACE"], pal["SURFACE_HI"], pal["ACCENT"], pal["ACCENT_LIGHT"]):
            dot = ctk.CTkFrame(swatches, width=16, height=16, corner_radius=8, fg_color=color, border_width=1, border_color=pal["BORDER"])
            dot.pack(side="left", padx=2)
            parts.append(dot)
        if selected:
            mark = ctk.CTkLabel(card, text="✓", font=self.font(11, "bold"), text_color=pal["ACCENT"])
            mark.place(relx=1.0, rely=0.0, x=-8, y=6, anchor="ne")
        for widget in (card, *parts):
            widget.bind("<Button-1>", lambda _e, t=theme_id: self._settings_pick_theme(t, win))
        return card

    def _settings_pick_theme(self, theme_id, win):
        if theme_id == self.theme:
            return
        try:
            win.destroy()
        except Exception:
            pass
        self._set_theme(theme_id)
        self.after(30, self.open_settings)

    def _settings_pick_language(self, value, win):
        code = next((key for key, name in LANGS.items() if name == value), None)
        if code is None or code == self.lang:
            return
        try:
            win.destroy()
        except Exception:
            pass
        self.lang = code
        self.tr = Translator(code)
        save_settings({"lang": self.lang, "theme": self.theme, "new_year": getattr(self, "new_year", False)})
        self._rebuild_ui()
        self.after(30, self.open_settings)

    def _settings_new_year(self, win):
        try:
            win.destroy()
        except Exception:
            pass
        self._set_new_year(not getattr(self, "new_year", False))
        self.after(30, self.open_settings)

    def _settings_run(self, action, win):
        try:
            win.destroy()
        except Exception:
            pass
        action()

    def _dialog(self, title, subtitle, fields, action):
        p = self.p
        tr = self.tr
        win = ctk.CTkToplevel(self)
        win.title(title)
        self._apply_toplevel_icon(win)
        win.configure(fg_color=p["BG"])
        win.resizable(False, False)
        win.transient(self)
        box = ctk.CTkFrame(win, fg_color=p["SURFACE"], border_width=1, border_color=p["BORDER"], corner_radius=20)
        box.pack(padx=16, pady=16, fill="both", expand=True)
        form = ctk.CTkFrame(box, fg_color="transparent")
        form.pack(padx=28, pady=24)
        ctk.CTkLabel(form, text=title, font=self.font(20, "bold"), text_color=p["TEXT"], anchor="w").pack(fill="x")
        ctk.CTkLabel(
            form, text=subtitle, font=self.font(12), text_color=p["MUTED"], anchor="w", justify="left", wraplength=380,
        ).pack(fill="x", pady=(6, 14))
        variables, entries = [], []
        for index, (label, masked) in enumerate(fields):
            ctk.CTkLabel(form, text=label, font=self.font(12), text_color=p["MUTED"], anchor="w").pack(fill="x", pady=(10 if index else 0, 5))
            var = StringVar()
            variables.append(var)
            entry = self._make_entry(form, var, width=380, show="•" if masked else None)
            entry.pack(fill="x")
            entries.append(entry)
        err = ctk.CTkLabel(form, text="", font=self.font(12), text_color=p["ERROR"], anchor="w", wraplength=380, justify="left")
        err.pack(fill="x", pady=(10, 6))

        def submit(_event=None):
            message = action([var.get() for var in variables])
            if message:
                err.configure(text=message)
            else:
                win.destroy()

        row = ctk.CTkFrame(form, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        self._ghost_button(row, tr("btn_cancel"), win.destroy, width=126, height=42).pack(side="left")
        self._primary_button(row, tr("btn_proceed"), submit, width=174, height=42).pack(side="right")
        for entry in entries:
            entry.bind("<Return>", submit)
        win.bind("<Escape>", lambda _e: win.destroy())
        win.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - win.winfo_reqwidth()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - win.winfo_reqheight()) // 2
        win.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        win.grab_set()
        self._style_toplevel(win)
        entries[0].focus_set()
        return win

    def change_master_dialog(self):
        tr = self.tr

        def apply(values):
            current, new, repeat = values
            if current != self.master_password:
                return tr("err_change_cur")
            if len(new) < 6:
                return tr("err_change_short")
            if new != repeat:
                return tr("err_change_mismatch")
            if new == current:
                return tr("err_change_same")
            try:
                save_entries(new, self.entries)
            except OSError as exc:
                return tr("err_save_failed", err=exc)
            self.master_password = new
            self.set_status(tr("status_changed"), True)
            return None

        return self._dialog(
            tr("change_title"), tr("change_sub"),
            [(tr("change_cur"), True), (tr("change_new"), True), (tr("change_repeat"), True)], apply,
        )

    def export_dialog(self):
        tr = self.tr
        path = filedialog.asksaveasfilename(
            parent=self, title=tr("export_title"), defaultextension=".mpvault",
            initialfile="multipass-export.mpvault",
            filetypes=[(tr("filter_vault"), "*.mpvault"), (tr("filter_all"), "*.*")],
        )
        if not path:
            return

        def apply(values):
            password, repeat = values
            if len(password) < 6:
                return tr("err_export_short")
            if password != repeat:
                return tr("err_export_mismatch")
            try:
                export_entries(path, password, self.entries)
            except OSError as exc:
                return tr("err_export_failed", err=exc)
            self.set_status(tr("status_exported", n=len(self.entries)), True)
            return None

        self._dialog(
            tr("export_title"), tr("export_sub"),
            [(tr("export_pwd"), True), (tr("export_repeat"), True)], apply,
        )

    def import_dialog(self):
        tr = self.tr
        path = filedialog.askopenfilename(
            parent=self, title=tr("import_title"),
            filetypes=[(tr("filter_vault"), "*.mpvault"), (tr("filter_all"), "*.*")],
        )
        if not path:
            return

        def apply(values):
            entries = import_entries(path, values[0])
            if entries is None:
                return tr("err_import_bad")
            added = [e for e in entries if e not in self.entries]
            if not added:
                self.set_status(tr("status_import_none"), True)
                return None
            self.entries.extend(added)
            try:
                save_entries(self.master_password, self.entries)
            except OSError as exc:
                del self.entries[-len(added):]
                return tr("err_save_failed", err=exc)
            if self.is_new:
                self.select_entry(len(self.entries) - len(added))
            else:
                self.refresh_list()
            self.set_status(tr("status_imported", n=len(added)), True)
            return None

        self._dialog(tr("import_title"), tr("import_sub"), [(tr("import_label"), True)], apply)

    def lock(self):
        self.master_password = None
        self.entries = []
        self.editing_index = None
        self.is_new = False
        self.service_var.set("")
        self.login_var.set("")
        self.password_var.set("")
        self.show_auth_screen("login")
