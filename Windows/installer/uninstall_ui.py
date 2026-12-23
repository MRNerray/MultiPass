import os
import queue
import sys
import threading

import customtkinter as ctk

import aurora
import install_ops
from aurora import GradientProgress, font
from i18n import DEFAULT_LANG, LANGS, Translator

STEPS_KEYS = ["u_step_delete", "u_step_done"]
WIDTH, HEIGHT = 780, 540
SIDEBAR = 236


def icon_file():
    candidates = []
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        candidates.append(os.path.join(exe_dir, "icon.ico"))
        candidates.append(os.path.join(getattr(sys, "_MEIPASS", exe_dir), "icon.ico"))
    candidates += [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "icon.ico"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return ""


class UninstallApp(ctk.CTk):
    def __init__(self, target=None, lang=None, theme=None):
        install_dir = target or install_ops.read_registry_location() or (
            os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else install_ops.default_install_dir()
        )
        self.install_dir = install_dir
        info = install_ops.read_install_info(install_dir)
        self.lang = lang if lang in LANGS else (info.get("lang") if info.get("lang") in LANGS else DEFAULT_LANG)
        self.theme = theme if theme in aurora.THEME_ORDER else (info.get("theme") if info.get("theme") in aurora.THEME_ORDER else "dark")
        self.tr = Translator(self.lang)
        self.p = aurora.palette(self.theme)
        super().__init__(fg_color=self.p["BG"])
        self.title(self.tr("win_uninstall"))
        self.resizable(False, False)
        self.remove_data = ctk.BooleanVar(value=False)
        self._queue = None
        self._log = []
        self._last_msg = ""
        self._target_progress = 0.0
        self._shown_progress = 0.0
        self._working = False
        self._finish_pending = False
        self._error = None
        self._cleanup_ready = False
        self._cleanup_done = False
        self._remove_data = False
        self.step = 0
        self.lang_box = None
        self.theme_box = None

        self._bg_label = ctk.CTkLabel(self, image=aurora.make_background(WIDTH, HEIGHT, self.theme), text="")
        self._bg_label.place(x=0, y=0)
        icon = icon_file()
        if icon:
            try:
                self.iconbitmap(icon)
            except Exception:
                pass
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._rebuild()
        aurora.center_window(self, WIDTH, HEIGHT)
        self.after(60, lambda: aurora.enable_dark_titlebar(self, dark=aurora.base_mode(self.theme) == "dark"))
        self._fade_in()

    def _fade_in(self):
        try:
            self.attributes("-alpha", 0.0)
        except Exception:
            return

        def step(value=0.0):
            value = min(1.0, value + 0.08)
            try:
                self.attributes("-alpha", value)
            except Exception:
                return
            if value < 1.0:
                self.after(16, step, value)

        self.after(30, step)

    def _rebuild(self):
        p = self.p
        for widget in list(self.winfo_children()):
            if widget is self._bg_label:
                continue
            widget.destroy()
        self._bg_label.configure(image=aurora.make_background(WIDTH, HEIGHT, self.theme))
        self.configure(fg_color=p["BG"])
        self.title(self.tr("win_uninstall"))
        self._build_sidebar()
        self._main = ctk.CTkFrame(self, width=WIDTH - SIDEBAR, height=HEIGHT, fg_color="transparent")
        self._main.place(x=SIDEBAR, y=0)
        self._main.pack_propagate(False)
        self._build_topbar()
        self._render_step(self.step)

    def _build_sidebar(self):
        p = self.p
        side = ctk.CTkFrame(self, width=SIDEBAR, height=HEIGHT, fg_color="transparent")
        side.place(x=0, y=0)
        side.pack_propagate(False)
        aurora.make_pill(side, "CRITICA", p).place(x=28, y=38)
        ctk.CTkLabel(side, text="MultiPass", font=font(28, "bold"), text_color=p["TEXT"]).place(x=26, y=84)
        ctk.CTkLabel(side, text=self.tr("side_subtitle"), font=font(13), text_color=p["MUTED"], justify="left", wraplength=184).place(x=28, y=130)
        self._steps_host = ctk.CTkFrame(side, fg_color="transparent")
        self._steps_host.place(x=28, y=216)
        ctk.CTkLabel(side, text="MultiPass 1.1.2", font=font(11, mono=True), text_color=p["MUTED"]).place(x=28, y=480)
        ctk.CTkLabel(side, text="© Critica", font=font(11, mono=True), text_color=p["MUTED"]).place(x=28, y=504)

    def _build_topbar(self):
        p = self.p
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.place(relx=1.0, x=-30, y=22, anchor="ne")
        self.theme_box = aurora.Dropdown(
            bar, values=[aurora.theme_name(t) for t in aurora.THEME_ORDER], value=aurora.theme_name(self.theme),
            command=self._on_theme, width=120, height=32, p=p,
        )
        self.theme_box.pack(side="right")
        self.lang_box = aurora.Dropdown(
            bar, values=list(LANGS.values()), value=LANGS[self.lang], command=self._on_lang,
            width=158, height=32, p=p, placeholder=self.tr("search_label"),
        )
        self.lang_box.pack(side="right", padx=(0, 8))

    def _set_controls_enabled(self, enabled):
        if self.lang_box is not None and self.lang_box.winfo_exists():
            self.lang_box.set_enabled(enabled)
        if self.theme_box is not None and self.theme_box.winfo_exists():
            self.theme_box.set_enabled(enabled)

    def _on_lang(self, value):
        if self.step == 1:
            return
        for code, name in LANGS.items():
            if name == value:
                if code != self.lang:
                    self.lang = code
                    self.tr = Translator(code)
                    self._rebuild()
                return

    def _on_theme(self, value):
        if self.step == 1:
            return
        theme_id = next((key for key, name in aurora.THEME_NAMES.items() if name == value), None)
        if theme_id is None or theme_id == self.theme:
            return
        self.theme = theme_id
        self.p = aurora.palette(self.theme)
        self._rebuild()
        self.after(60, lambda: aurora.enable_dark_titlebar(self, dark=aurora.base_mode(self.theme) == "dark"))

    def _render_step(self, step):
        self.step = step
        p = self.p
        for widget in self._steps_host.winfo_children():
            widget.destroy()
        steps = [self.tr(key) for key in STEPS_KEYS]
        aurora.build_steps(self._steps_host, steps, step, p).pack(anchor="w")
        for widget in self._main.winfo_children():
            widget.destroy()
        self._set_controls_enabled(step != 1)
        {0: self._build_confirm, 1: self._build_progress, 2: self._build_done}[step]()

    def _set_step(self, step):
        self._render_step(step)

    def _content(self, pad_top=64):
        frame = ctk.CTkFrame(self._main, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=(30, 36), pady=(pad_top, 30))
        return frame

    def _build_confirm(self):
        p = self.p
        tr = self.tr
        box = self._content(64)
        ctk.CTkLabel(box, text=tr("u_confirm_title"), font=font(26, "bold"), text_color=p["TEXT"], anchor="w").pack(fill="x")
        ctk.CTkLabel(
            box, text=tr("u_confirm_sub"), font=font(13), text_color=p["MUTED"], anchor="w", justify="left", wraplength=450,
        ).pack(fill="x", pady=(8, 18))
        info = ctk.CTkFrame(box, fg_color=p["SURFACE"], corner_radius=14, border_width=1, border_color=p["BORDER"])
        info.pack(fill="x")
        inner = ctk.CTkFrame(info, fg_color="transparent")
        inner.pack(fill="x", padx=18, pady=14)
        ctk.CTkLabel(inner, text=tr("u_folder"), font=font(11), text_color=p["MUTED"], anchor="w").pack(fill="x")
        ctk.CTkLabel(inner, text=self.install_dir, font=font(12, mono=True), text_color=p["ACCENT_LIGHT"], anchor="w", justify="left", wraplength=420).pack(fill="x", pady=(4, 10))
        if os.path.isdir(self.install_dir):
            size_mb = install_ops.installed_size(self.install_dir) / (1024 * 1024)
            tail = tr("u_size", mb=f"{size_mb:.1f}")
            if os.path.isdir(os.path.join(self.install_dir, "data")):
                tail += " · " + tr("u_has_data")
        else:
            tail = tr("u_not_found")
        ctk.CTkLabel(inner, text=tail, font=font(12), text_color=p["MUTED"], anchor="w", justify="left", wraplength=420).pack(fill="x")
        ctk.CTkCheckBox(
            box, text=tr("u_remove_data"), variable=self.remove_data,
            font=font(13), text_color=p["TEXT"], fg_color=p["ACCENT"], hover_color=p["ACCENT_HOVER"],
            border_color=p["BORDER_HI"], checkmark_color=p["ON_ACCENT"], checkbox_width=20, checkbox_height=20, corner_radius=6,
        ).pack(anchor="w", pady=(20, 6))
        ctk.CTkLabel(
            box, text=tr("u_warn"), font=font(11), text_color=p["WARN"], anchor="w", justify="left", wraplength=450,
        ).pack(fill="x")
        footer = ctk.CTkFrame(box, fg_color="transparent")
        footer.pack(side="bottom", fill="x")
        ctk.CTkButton(
            footer, text=tr("u_cancel"), width=130, height=44, corner_radius=12, fg_color="transparent", hover_color=p["SURFACE_HI"],
            border_width=1, border_color=p["BORDER_HI"], text_color=p["TEXT"], font=font(13), command=self._close,
        ).pack(side="left")
        ctk.CTkButton(
            footer, text=tr("u_delete"), width=160, height=44, corner_radius=12, fg_color=p["DANGER"], hover_color=p["DANGER_HOVER"],
            border_width=1, border_color=p["DANGER_BORDER"], text_color=p["ERROR"], font=font(14, "bold"), command=self._start,
        ).pack(side="right")

    def _start(self):
        self._remove_data = bool(self.remove_data.get())
        self._cleanup_ready = False
        self._cleanup_done = False
        self._log = []
        self._last_msg = ""
        self._target_progress = 0.0
        self._shown_progress = 0.0
        self._working = True
        self._finish_pending = False
        self._error = None
        self._queue = queue.Queue()
        messages = {key: self.tr(key) for key in ("u_op_shortcuts", "u_op_registry", "u_op_remove", "u_op_remove_folder", "u_op_done")}
        self._set_step(1)
        threading.Thread(target=self._worker, args=(messages,), daemon=True).start()
        self.after(50, self._poll_queue)
        self.after(30, self._animate_progress)

    def _worker(self, messages):
        try:
            install_ops.uninstall(
                self.install_dir, self._remove_data,
                progress=lambda p, m: self._queue.put(("progress", p, m)), messages=messages,
            )
            self._queue.put(("done", None, None))
        except Exception as exc:
            self._queue.put(("error", None, str(exc)))

    def _build_progress(self):
        p = self.p
        tr = self.tr
        box = self._content(64)
        ctk.CTkLabel(box, text=tr("u_prog_title"), font=font(26, "bold"), text_color=p["TEXT"], anchor="w").pack(fill="x")
        self.status_lbl = ctk.CTkLabel(box, text=tr("u_preparing"), font=font(13), text_color=p["MUTED"], anchor="w")
        self.status_lbl.pack(fill="x", pady=(8, 24))
        self.progress = GradientProgress(box, width=456, height=14, p=p)
        self.progress.pack(anchor="w")
        percent_row = ctk.CTkFrame(box, fg_color="transparent")
        percent_row.pack(fill="x", pady=(10, 20))
        self.percent_lbl = ctk.CTkLabel(percent_row, text="0%", font=font(24, "bold", mono=True), text_color=p["ACCENT_LIGHT"])
        self.percent_lbl.pack(side="left")
        log_card = ctk.CTkFrame(box, fg_color=p["SURFACE"], corner_radius=14, border_width=1, border_color=p["BORDER"])
        log_card.pack(fill="x")
        self.log_lbl = ctk.CTkLabel(log_card, text="", font=font(11, mono=True), text_color=p["MUTED"], anchor="w", justify="left", wraplength=420)
        self.log_lbl.pack(fill="x", padx=18, pady=14)
        self.err_lbl = ctk.CTkLabel(box, text="", font=font(12), text_color=p["ERROR"], anchor="w", justify="left", wraplength=440)
        self.err_lbl.pack(fill="x", pady=(14, 0))

    def _poll_queue(self):
        while True:
            try:
                kind, value, message = self._queue.get_nowait()
            except queue.Empty:
                break
            if kind == "progress":
                self._target_progress = value
                if message and message != self._last_msg:
                    self._last_msg = message
                    self._log.append(message)
                    self._log = self._log[-4:]
                    if hasattr(self, "log_lbl") and self.log_lbl.winfo_exists():
                        self.log_lbl.configure(text="\n".join("▸ " + line for line in self._log))
                if hasattr(self, "status_lbl") and self.status_lbl.winfo_exists():
                    self.status_lbl.configure(text=message)
            elif kind == "done":
                self._working = False
                self._target_progress = 1.0
                self._finish_pending = True
            elif kind == "error":
                self._working = False
                self._error = message
        if self._working:
            self.after(60, self._poll_queue)

    def _animate_progress(self):
        if not hasattr(self, "progress") or not self.progress.winfo_exists():
            return
        diff = self._target_progress - self._shown_progress
        self._shown_progress = min(1.0, self._shown_progress + max(diff * 0.2, 0.004)) if diff > 0 else self._target_progress
        self.progress.set(self._shown_progress)
        if hasattr(self, "percent_lbl") and self.percent_lbl.winfo_exists():
            self.percent_lbl.configure(text=f"{int(round(self._shown_progress * 100))}%")
        if self._error is not None:
            if hasattr(self, "err_lbl") and self.err_lbl.winfo_exists():
                self.err_lbl.configure(text=self.tr("u_err", err=self._error))
            return
        if self._finish_pending and self._shown_progress >= 0.995:
            self._finish_pending = False
            self._cleanup_ready = True
            self.after(260, lambda: self._set_step(2))
            return
        self.after(30, self._animate_progress)

    def _build_done(self):
        p = self.p
        tr = self.tr
        box = self._content(64)
        canvas = ctk.CTkCanvas(box, width=76, height=76, bg=p["BG"], highlightthickness=0, bd=0)
        canvas.pack(anchor="w")
        canvas.create_oval(4, 4, 72, 72, fill=p["ACCENT_SOFT"], outline=p["DANGER_BORDER"], width=2)
        canvas.create_line(22, 39, 33, 50, 55, 27, fill=p["ACCENT_LIGHT"], width=5, capstyle="round", joinstyle="round")
        ctk.CTkLabel(box, text=tr("u_done_title"), font=font(25, "bold"), text_color=p["TEXT"], anchor="w").pack(fill="x", pady=(16, 8))
        message = tr("u_done_all") if self._remove_data else tr("u_done_kept")
        ctk.CTkLabel(box, text=message, font=font(13), text_color=p["MUTED"], anchor="w", justify="left", wraplength=450).pack(fill="x")
        if not self._remove_data:
            ctk.CTkLabel(box, text=self.install_dir, font=font(12, mono=True), text_color=p["ACCENT_LIGHT"], anchor="w", justify="left", wraplength=450).pack(fill="x", pady=(6, 0))
        footer = ctk.CTkFrame(box, fg_color="transparent")
        footer.pack(side="bottom", fill="x")
        ctk.CTkButton(
            footer, text=tr("u_close"), width=170, height=44, corner_radius=12,
            fg_color=p["ACCENT"], hover_color=p["ACCENT_HOVER"], text_color=p["ON_ACCENT"], font=font(14, "bold"), command=self._close,
        ).pack(side="right")

    def _close(self):
        if self._cleanup_ready and not self._cleanup_done:
            self._cleanup_done = True
            try:
                install_ops.schedule_self_cleanup(self.install_dir, self._remove_data, keep_data=not self._remove_data)
            except Exception:
                pass
        self.destroy()


def parse_target(argv):
    if "--target" in argv:
        index = argv.index("--target")
        if index + 1 < len(argv):
            return argv[index + 1]
    return None


def main():
    argv = sys.argv
    target = parse_target(argv)
    if "--silent" in argv:
        install_dir = target or install_ops.read_registry_location() or (
            os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else install_ops.default_install_dir()
        )
        remove_data = "--remove-data" in argv
        try:
            install_ops.uninstall(install_dir, remove_data)
            install_ops.schedule_self_cleanup(install_dir, remove_data, keep_data=not remove_data)
            return 0
        except Exception:
            return 1
    app = UninstallApp(target)
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
