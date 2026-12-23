import tkinter as tk
from tkinter import BooleanVar, StringVar, messagebox

import customtkinter as ctk

from brand import APP_TITLE
from passwords import generate_password, strength_bars, strength_key
from theme import AVATAR_COLORS
from ui_base import AuroraCombo
from vault_core import SERVICES, save_entries


class MainMixin:
    def _enter_main(self, status=None):
        self.editing_index = None
        self.is_new = False
        self._render_main(status=status, preserve=False)

    def _render_main(self, status=None, preserve=False):
        p = self.p
        self.screen = "main"
        self._cancel_strength_jobs()
        self._clear()
        self._add_background()
        self._build_window_bar()
        self.title(APP_TITLE)
        self.row_widgets = []
        self.empty_label = None
        self._build_header()
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=26, pady=(0, 22))
        body.grid_columnconfigure(0, weight=0, minsize=392)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self._build_sidebar(body)
        self._build_editor(body)
        if preserve:
            self.refresh_list(animate=False)
            self.update_strength(animate=False)
        else:
            if self.entries:
                self.select_entry(0)
            else:
                self.new_entry()
            self.refresh_list(animate=True)
        if status:
            self.set_status(status, True)
        if not preserve:
            self._fade_in()

    def _build_header(self):
        p = self.p
        tr = self.tr
        top = ctk.CTkFrame(self, fg_color=p["SURFACE"], corner_radius=18, border_width=1, border_color=p["BORDER_HI"])
        top.pack(fill="x", padx=28, pady=(8, 12))
        inner = ctk.CTkFrame(top, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=8)
        ctk.CTkLabel(inner, text=tr("greeting", name=self.user_name), font=self.font(14), text_color=p["MUTED"]).pack(side="left")
        right = ctk.CTkFrame(inner, fg_color="transparent")
        right.pack(side="right")
        self._ghost_button(right, tr("btn_lock"), self.lock, width=128, height=36).pack(side="right")
        self.settings_btn = self._ghost_button(right, "⚙  " + tr("btn_settings"), self.open_settings, width=164, height=36)
        self.settings_btn.pack(side="right", padx=(0, 8))

    def _build_sidebar(self, body):
        p = self.p
        tr = self.tr
        side = ctk.CTkFrame(body, fg_color=p["SURFACE"], corner_radius=20, border_width=1, border_color=p["BORDER_HI"])
        side.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        self._glass_shine(side, height=3).pack(fill="x", padx=16, pady=(12, 0))
        inner = ctk.CTkFrame(side, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=18, pady=(10, 18))
        head = ctk.CTkFrame(inner, fg_color="transparent")
        head.pack(fill="x")
        ctk.CTkLabel(head, text=tr("entries_title"), font=self.font(17, "bold"), text_color=p["TEXT"]).pack(side="left")
        self.count_label = ctk.CTkLabel(
            head, text="", font=self.font(11, mono=True), text_color=p["ACCENT_LIGHT"],
            fg_color=p["ACCENT_SOFT"], corner_radius=9, width=112, height=26,
        )
        self.count_label.pack(side="right")
        ctk.CTkLabel(inner, text=tr("search_label"), font=self.font(12), text_color=p["MUTED"], anchor="w").pack(fill="x", pady=(14, 5))
        self.search_entry = self._make_entry(inner, self.search_var, width=300, height=42)
        self.search_entry.configure(font=self.font(13))
        self.search_entry.pack(fill="x", pady=(0, 12))
        self.search_entry.bind("<KeyRelease>", lambda _e: self.refresh_list())
        self.list_frame = ctk.CTkScrollableFrame(
            inner, fg_color=p["SURFACE"], corner_radius=0,
            scrollbar_fg_color=p["SURFACE"], scrollbar_button_color=p["BORDER"], scrollbar_button_hover_color=p["BORDER_HI"],
        )
        self.list_frame.pack(fill="both", expand=True)
        self._soft_button(inner, tr("btn_new"), self.new_entry, width=300, height=44).pack(fill="x", pady=(12, 0))

    def _build_editor(self, body):
        p = self.p
        tr = self.tr
        editor = ctk.CTkFrame(body, fg_color=p["SURFACE"], corner_radius=20, border_width=1, border_color=p["BORDER_HI"])
        editor.grid(row=0, column=1, sticky="nsew")
        self._glass_shine(editor, height=3).pack(fill="x", padx=24, pady=(14, 0))
        inner = ctk.CTkFrame(editor, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=30, pady=(12, 24))
        head = ctk.CTkFrame(inner, fg_color="transparent")
        head.pack(fill="x")
        self.editor_title = ctk.CTkLabel(head, text=tr("editor_title"), font=self.font(24, "bold"), text_color=p["TEXT"])
        self.editor_title.pack(side="left")
        pill = ctk.CTkFrame(head, fg_color=p["SURFACE_HI"], border_width=1, border_color=p["BORDER"], corner_radius=18)
        pill.pack(side="right")
        pill_inner = ctk.CTkFrame(pill, fg_color="transparent")
        pill_inner.pack(padx=14, pady=7)
        self.strength_label = ctk.CTkLabel(pill_inner, text=tr("strength_none"), font=self.font(12), text_color=p["MUTED"])
        self.strength_label.pack(side="left", padx=(0, 10))
        bars = ctk.CTkFrame(pill_inner, fg_color="transparent")
        bars.pack(side="left")
        self.strength_bars = []
        for _ in range(4):
            bar = ctk.CTkFrame(bars, width=24, height=6, corner_radius=3, fg_color=p["BORDER"])
            bar.pack(side="left", padx=2)
            self.strength_bars.append(bar)
        ctk.CTkLabel(inner, text=tr("field_service"), font=self.font(12), text_color=p["MUTED"], anchor="w").pack(fill="x", pady=(20, 6))
        self.service_box = AuroraCombo(self, inner, self.service_var, SERVICES, width=420, height=44, radius=12)
        self.service_box.pack(fill="x")
        self.service_entry = self.service_box
        ctk.CTkLabel(inner, text=tr("field_login"), font=self.font(12), text_color=p["MUTED"], anchor="w").pack(fill="x", pady=(14, 6))
        self.login_entry = self._make_entry(inner, self.login_var, width=420)
        self.login_entry.pack(fill="x")
        pwd_head = ctk.CTkFrame(inner, fg_color="transparent")
        pwd_head.pack(fill="x", pady=(14, 6))
        ctk.CTkLabel(pwd_head, text=tr("field_password"), font=self.font(12), text_color=p["MUTED"], anchor="w").pack(side="left")
        ctk.CTkCheckBox(
            pwd_head, text=tr("show_password"), variable=self.show_var, command=self.toggle_show,
            font=self.font(12), text_color=p["MUTED"], fg_color=p["ACCENT"], hover_color=p["ACCENT_HOVER"],
            border_color=p["BORDER_HI"], checkmark_color=p["ON_ACCENT"], checkbox_width=18, checkbox_height=18, corner_radius=5,
        ).pack(side="right")
        self.pwd_entry = self._make_entry(inner, self.password_var, width=420, show="•")
        self.pwd_entry.pack(fill="x")
        self.pwd_entry.bind("<KeyRelease>", lambda _e: self.update_strength())
        gen_row = ctk.CTkFrame(inner, fg_color="transparent")
        gen_row.pack(fill="x", pady=(12, 0))
        ctk.CTkLabel(gen_row, text=tr("field_length"), font=self.font(12), text_color=p["MUTED"]).pack(side="left")
        self.length_entry = ctk.CTkEntry(
            gen_row, textvariable=self.length_var, width=62, height=40, corner_radius=10,
            fg_color=p["INPUT"], border_color=p["BORDER"], border_width=1, text_color=p["TEXT"],
            justify="center", font=self.font(13),
        )
        self.length_entry.pack(side="left", padx=(8, 10))
        self._soft_button(gen_row, tr("btn_generate"), self.generate_password, width=152, height=40).pack(side="left")
        self._ghost_button(gen_row, tr("btn_copy"), self.copy_password, width=116, height=40).pack(side="right")
        ctk.CTkLabel(inner, text=tr("password_note"), font=self.font(12), text_color=p["MUTED"], anchor="w").pack(fill="x", pady=(14, 0))
        self.form_msg = ctk.CTkLabel(inner, text="", font=self.font(12), text_color=p["MUTED"], anchor="w", justify="left", wraplength=560)
        self.form_msg.pack(fill="x", pady=(10, 0))
        buttons = ctk.CTkFrame(inner, fg_color="transparent")
        buttons.pack(fill="x", pady=(14, 0))
        self.save_btn = self._primary_button(buttons, tr("btn_save"), self.save_current, width=168, height=44)
        self.save_btn.pack(side="left")
        self.delete_btn = ctk.CTkButton(
            buttons, text=tr("btn_delete"), width=124, height=44, corner_radius=12, fg_color=p["DANGER_BG"],
            hover_color=p["DANGER_HOVER"], border_width=1, border_color=p["DANGER_BORDER"],
            text_color=p["ERROR"], text_color_disabled=p["MUTED"], font=self.font(13), command=self.delete_current,
        )
        self.delete_btn.pack(side="right")

    def refresh_list(self, animate=False):
        p = self.p
        tr = self.tr
        if not hasattr(self, "list_frame") or not self.list_frame.winfo_exists():
            return
        for widget in self.row_widgets:
            try:
                widget.destroy()
            except Exception:
                pass
        self.row_widgets = []
        if self.empty_label is not None and self.empty_label.winfo_exists():
            self.empty_label.destroy()
        self.empty_label = None
        query = self.search_var.get().strip().lower()
        self.visible_indices = [
            i for i, entry in enumerate(self.entries)
            if not query or query in entry[0].lower() or query in entry[1].lower()
        ]
        self.count_label.configure(text=tr("entries_count", n=len(self.entries)))
        if not self.visible_indices:
            text = tr("empty_search") if query else tr("empty_none")
            self.empty_label = ctk.CTkLabel(
                self.list_frame, text="○\n" + text, font=self.font(13), text_color=p["MUTED"], justify="center",
            )
            self.empty_label.pack(pady=40)
            return
        for order, index in enumerate(self.visible_indices):
            service, login, password = self.entries[index]
            selected = (not self.is_new and self.editing_index == index)
            row = ctk.CTkFrame(
                self.list_frame, fg_color=p["SURFACE_HI"] if selected else p["SURFACE"],
                border_width=1, border_color=p["ACCENT"] if selected else p["BORDER"],
                corner_radius=14, cursor="hand2",
            )
            if animate:
                row.pack(fill="x", pady=4, padx=(16, 4))
                self.after(40 + order * 30, lambda r=row: self._slide_row(r))
            else:
                row.pack(fill="x", pady=4, padx=(0, 4))
            if selected:
                bar = ctk.CTkFrame(row, width=4, height=34, corner_radius=2, fg_color=p["ACCENT"])
                bar.pack(side="left", padx=(8, 0), pady=12)
                bar.pack_propagate(False)
            color = AVATAR_COLORS[sum(ord(ch) for ch in service) % len(AVATAR_COLORS)]
            avatar = ctk.CTkFrame(row, width=38, height=38, corner_radius=19, fg_color=color)
            avatar.pack(side="left", padx=(12 if not selected else 8, 10), pady=10)
            avatar.pack_propagate(False)
            initial = service.strip()[:1].upper() if service.strip() else "?"
            initial_label = ctk.CTkLabel(avatar, text=initial, font=self.font(15, "bold"), text_color="#FFFFFF")
            initial_label.place(relx=0.5, rely=0.5, anchor="center")
            text_box = ctk.CTkFrame(row, fg_color="transparent")
            text_box.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=8)
            service_label = ctk.CTkLabel(text_box, text=service, font=self.font(14, "bold"), text_color=p["TEXT"], anchor="w")
            service_label.pack(fill="x")
            login_label = ctk.CTkLabel(text_box, text=login or tr("no_login"), font=self.font(12), text_color=p["MUTED"], anchor="w")
            login_label.pack(fill="x")
            for widget in (row, avatar, initial_label, text_box, service_label, login_label):
                widget.bind("<Button-1>", lambda _e, i=index: self.select_entry(i))
                if not selected:
                    widget.bind("<Enter>", lambda _e, r=row: self._hover_row(r, True))
                    widget.bind("<Leave>", lambda _e, r=row: self._hover_row(r, False))
            self.row_widgets.append(row)

    def _slide_row(self, row, step=0):
        try:
            if not row.winfo_exists():
                return
            offsets = (12, 8, 4, 1, 0)
            row.pack_configure(padx=(offsets[min(step, len(offsets) - 1)], 4))
            if step + 1 < len(offsets):
                self.after(18, lambda: self._slide_row(row, step + 1))
        except tk.TclError:
            pass

    def _hover_row(self, row, active):
        try:
            if row.winfo_exists():
                row.configure(border_color=self.p["ACCENT_EDGE"] if active else self.p["BORDER"])
        except tk.TclError:
            pass

    def select_entry(self, index):
        if not (0 <= index < len(self.entries)):
            return
        self.editing_index = index
        self.is_new = False
        service, login, password = self.entries[index]
        self.service_var.set(service)
        self.login_var.set(login)
        self.password_var.set(password)
        self.show_var.set(False)
        self.pwd_entry.configure(show="•")
        self.editor_title.configure(text=self.tr("editor_title"))
        self.delete_btn.configure(state="normal")
        self.update_strength()
        self.set_status("", True)
        self.refresh_list()

    def new_entry(self):
        self.editing_index = None
        self.is_new = True
        self.service_var.set("")
        self.login_var.set("")
        self.password_var.set("")
        self.show_var.set(False)
        self.pwd_entry.configure(show="•")
        self.length_var.set("16")
        self.editor_title.configure(text=self.tr("editor_new"))
        self.delete_btn.configure(state="disabled")
        self.update_strength()
        self.set_status("", True)
        self.refresh_list()
        self._focus_later(self.service_entry.entry)

    def toggle_show(self):
        self.pwd_entry.configure(show="" if self.show_var.get() else "•")

    def _cancel_strength_jobs(self):
        for job in self._strength_jobs:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._strength_jobs = []

    def _animate_strength(self, filled, animate=True):
        self._cancel_strength_jobs()
        p = self.p
        for bar in self.strength_bars:
            bar.configure(fg_color=p["BORDER"])
        if animate:
            for pos in range(filled):
                self._strength_jobs.append(self.after(60 + pos * 55, lambda i=pos: self._light_bar(i, filled)))
        else:
            for pos in range(filled):
                self._light_bar(pos, filled)

    def _light_bar(self, index, filled):
        try:
            p = self.p
            if index < len(self.strength_bars) and self.strength_bars[index].winfo_exists():
                color = p["ACCENT_LIGHT"] if (filled == 4 and index == filled - 1) else p["ACCENT"]
                self.strength_bars[index].configure(fg_color=color)
        except tk.TclError:
            pass

    def _level_name(self, password):
        return self.tr(f"lvl_{strength_key(password)}")

    def update_strength(self, animate=True):
        password = self.password_var.get()
        if not password:
            self._cancel_strength_jobs()
            self._strength_filled = 0
            self.strength_label.configure(text=self.tr("strength_none"), text_color=self.p["MUTED"])
            for bar in self.strength_bars:
                bar.configure(fg_color=self.p["BORDER"])
            return
        key = strength_key(password)
        filled = strength_bars(key)
        self.strength_label.configure(text=self.tr("strength", level=self._level_name(password)), text_color=self.p["ACCENT_LIGHT"])
        if filled != self._strength_filled or not animate:
            self._strength_filled = filled
            self._animate_strength(filled, animate=animate)

    def set_status(self, text, ok=True):
        if hasattr(self, "form_msg") and self.form_msg.winfo_exists():
            self.form_msg.configure(text=text, text_color=self.p["ACCENT_LIGHT"] if ok else self.p["ERROR"])

    def generate_password(self):
        raw = self.length_var.get().strip()
        if not (raw.isdigit() and 8 <= int(raw) <= 64):
            self.set_status(self.tr("status_len"), False)
            return
        length = int(raw)
        password = generate_password(length, self.master_password)
        self.password_var.set(password)
        self.show_var.set(True)
        self.pwd_entry.configure(show="")
        self.update_strength()
        self.set_status(self.tr("status_generated", n=length), True)

    def copy_password(self):
        password = self.password_var.get()
        if not password:
            self.set_status(self.tr("status_need_pwd"), False)
            return
        self.clipboard_clear()
        self.clipboard_append(password)
        self.update_idletasks()
        self.set_status(self.tr("status_copied"), True)

    def save_current(self):
        tr = self.tr
        service = self.service_var.get().strip()
        login = self.login_var.get().strip()
        password = self.password_var.get()
        if not service:
            self.set_status(tr("status_need_service"), False)
            return
        if not password:
            self.set_status(tr("status_need_password"), False)
            return
        if password == self.master_password:
            self.set_status(tr("status_same_master"), False)
            return
        record = [service, login, password]
        if self.is_new:
            self.entries.append(record)
            index = len(self.entries) - 1
            try:
                save_entries(self.master_password, self.entries)
            except OSError as exc:
                self.entries.pop()
                self.set_status(tr("status_save_failed", err=exc), False)
                return
            self.is_new = False
            self.editing_index = index
            action = tr("status_added")
        else:
            index = self.editing_index
            old = self.entries[index]
            self.entries[index] = record
            try:
                save_entries(self.master_password, self.entries)
            except OSError as exc:
                self.entries[index] = old
                self.set_status(tr("status_save_failed", err=exc), False)
                return
            action = tr("status_updated")
        self.search_var.set("")
        self.select_entry(index)
        self.set_status(tr("status_saved_strength", action=action, level=self._level_name(password)), True)

    def delete_current(self):
        if self.is_new or self.editing_index is None:
            return
        tr = self.tr
        index = self.editing_index
        service = self.entries[index][0]
        if not messagebox.askyesno(tr("confirm_title"), tr("confirm_text", service=service), parent=self):
            return
        removed = self.entries.pop(index)
        try:
            save_entries(self.master_password, self.entries)
        except OSError as exc:
            self.entries.insert(index, removed)
            self.set_status(tr("status_delete_failed", err=exc), False)
            return
        if self.entries:
            self.select_entry(min(index, len(self.entries) - 1))
        else:
            self.new_entry()
        self.set_status(tr("status_deleted", service=service), True)
