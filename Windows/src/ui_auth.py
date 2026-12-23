from tkinter import StringVar

import customtkinter as ctk

import vault_core
from profile import save_user_name
from vault_core import load_entries, load_legacy, save_entries


class AuthMixin:
    def _show_start_screen(self):
        self.encrypted = vault_core.vault_exists()
        self.legacy_master, self.legacy_entries = (None, []) if self.encrypted else load_legacy()
        has_vault = self.encrypted or bool(self.legacy_master)
        self.master_password = None
        self.entries = []
        if not self.user_name:
            self.show_name_screen()
        elif not has_vault:
            self.show_auth_screen("create")
        else:
            self.show_auth_screen("login")

    def _auth_base(self):
        p = self.p
        self._clear()
        self._add_background()
        self._build_window_bar()
        card = ctk.CTkFrame(self, fg_color=p["SURFACE"], corner_radius=24, border_width=1, border_color=p["BORDER_HI"])
        card.place(relx=0.5, rely=0.54, anchor="center")
        self._glass_shine(card, height=3).pack(fill="x", padx=22, pady=(14, 0))
        form = ctk.CTkFrame(card, fg_color="transparent")
        form.pack(padx=46, pady=(18, 32))
        return form

    def _auth_header(self, form, title, subtitle):
        p = self.p
        if self._icon_big is not None:
            ctk.CTkLabel(form, image=self._icon_big, text="").pack(pady=(0, 8))
        ctk.CTkLabel(form, text=self.tr("pill"), font=self.font(11, mono=True), text_color=p["ACCENT"]).pack()
        ctk.CTkLabel(
            form, text=title, font=self.font(27, "bold"), text_color=p["TEXT"], justify="center", wraplength=420,
        ).pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(
            form, text=subtitle, font=self.font(13), text_color=p["MUTED"], justify="center", wraplength=400,
        ).pack(fill="x", pady=(8, 20))

    def _auth_footer(self, form):
        p = self.p
        ctk.CTkLabel(form, text=self.tr("auth_footer"), font=self.font(11, mono=True), text_color=p["MUTED"]).pack(pady=(16, 0))

    def show_name_screen(self, keep=False):
        p = self.p
        tr = self.tr
        self.screen = "name"
        self.title(tr("win_name"))
        if not hasattr(self, "name_var"):
            self.name_var = StringVar()
        if not keep:
            self.name_var.set("")
        form = self._auth_base()
        self._auth_header(form, tr("name_title"), tr("name_sub"))
        ctk.CTkLabel(form, text=tr("name_label"), font=self.font(12), text_color=p["MUTED"], anchor="w").pack(fill="x", pady=(0, 5))
        self.name_entry = self._make_entry(form, self.name_var, width=420)
        self.name_entry.pack(fill="x")
        self.name_entry.bind("<Return>", lambda _e: self.submit_name())
        self.auth_error = ctk.CTkLabel(form, text="", font=self.font(12), text_color=p["ERROR"], anchor="w", wraplength=420, justify="left")
        self.auth_error.pack(fill="x", pady=(10, 8))
        self._primary_button(form, tr("btn_continue"), self.submit_name, width=420, height=48).pack(fill="x")
        self._auth_footer(form)
        self._focus_later(self.name_entry)
        if not keep:
            self._fade_in()

    def submit_name(self):
        name = self.name_var.get().strip()
        if not name:
            self.auth_error.configure(text=self.tr("err_name_empty"))
            return
        save_user_name(name)
        self.user_name = name
        if vault_core.vault_exists() or self.legacy_master:
            self.show_auth_screen("login")
        else:
            self.show_auth_screen("create")

    def show_auth_screen(self, mode, keep=False):
        p = self.p
        tr = self.tr
        self.screen = "auth"
        self.auth_mode = mode
        if not hasattr(self, "auth_var1"):
            self.auth_var1 = StringVar()
            self.auth_var2 = StringVar()
        if not keep:
            self.auth_var1.set("")
            self.auth_var2.set("")
        if mode == "login":
            self.title(tr("win_login"))
            title = tr("login_title", name=self.user_name)
            subtitle = tr("login_sub")
            button_text = tr("btn_login")
        elif mode == "create":
            self.title(tr("win_create"))
            title = tr("create_title", name=self.user_name)
            subtitle = tr("create_sub")
            button_text = tr("btn_create")
        else:
            self.title(tr("win_reset"))
            title = tr("reset_title")
            subtitle = tr("reset_sub")
            button_text = tr("btn_reset")
        form = self._auth_base()
        self._auth_header(form, title, subtitle)

        hint = ctk.CTkFrame(form, fg_color=p["ACCENT_SOFT"], corner_radius=12)
        hint.pack(fill="x", pady=(0, 18))
        ctk.CTkLabel(hint, text=tr("hint_hidden"), font=self.font(12), text_color=p["ACCENT_LIGHT"]).pack(anchor="w", padx=14, pady=10)

        ctk.CTkLabel(form, text=tr("label_master"), font=self.font(12), text_color=p["MUTED"], anchor="w").pack(fill="x", pady=(0, 5))
        self.auth_field1 = self._make_entry(form, self.auth_var1, width=420, show="•")
        self.auth_field1.pack(fill="x")
        self.auth_field2 = None
        if mode in ("create", "reset"):
            ctk.CTkLabel(form, text=tr("label_repeat"), font=self.font(12), text_color=p["MUTED"], anchor="w").pack(fill="x", pady=(12, 5))
            self.auth_field2 = self._make_entry(form, self.auth_var2, width=420, show="•")
            self.auth_field2.pack(fill="x")
        for field in (self.auth_field1, self.auth_field2):
            if field is not None:
                field.bind("<Return>", lambda _e: self.submit_auth())
        self.auth_error = ctk.CTkLabel(form, text="", font=self.font(12), text_color=p["ERROR"], anchor="w", wraplength=420, justify="left")
        self.auth_error.pack(fill="x", pady=(10, 8))
        self._primary_button(form, button_text, self.submit_auth, width=420, height=48).pack(fill="x")
        self._auth_footer(form)
        self._focus_later(self.auth_field1)
        if not keep:
            self._fade_in()

    def submit_auth(self):
        tr = self.tr
        password = self.auth_var1.get()
        if self.auth_mode == "login":
            if not password:
                self.auth_error.configure(text=tr("err_master_empty"))
                return
            if self.encrypted:
                entries = load_entries(password)
                if entries is None:
                    self.auth_error.configure(text=tr("err_master_wrong"))
                    self.auth_var1.set("")
                    self.auth_field1.focus_set()
                    return
                self.master_password = password
                self.entries = entries
                self._enter_main()
                return
            if password != (self.legacy_master or ""):
                self.auth_error.configure(text=tr("err_master_wrong"))
                self.auth_var1.set("")
                self.auth_field1.focus_set()
                return
            self.master_password = password
            self.entries = [list(e) for e in self.legacy_entries]
            if len(password) < 6:
                self.show_auth_screen("reset")
                return
            try:
                save_entries(password, self.entries, cleanup_legacy=True)
            except OSError as exc:
                self.auth_error.configure(text=tr("err_encrypt_failed", err=exc))
                return
            self.encrypted = True
            self.legacy_master, self.legacy_entries = None, []
            self._enter_main(status=tr("status_encrypted_welcome"))
            return
        if len(password) < 6:
            self.auth_error.configure(text=tr("err_master_short"))
            if self.auth_mode == "create":
                self.auth_var2.set("")
            return
        if password != self.auth_var2.get():
            self.auth_error.configure(text=tr("err_repeat_mismatch"))
            self.auth_var2.set("")
            if self.auth_field2 is not None:
                self.auth_field2.focus_set()
            return
        if self.auth_mode == "create":
            entries = []
            status = tr("status_master_saved")
        else:
            entries = self.entries
            status = tr("status_master_changed")
        try:
            save_entries(password, entries, cleanup_legacy=True)
        except OSError as exc:
            self.auth_error.configure(text=tr("err_save_failed", err=exc))
            return
        self.master_password = password
        self.entries = entries
        self.encrypted = True
        self.legacy_master, self.legacy_entries = None, []
        self._enter_main(status=status)
