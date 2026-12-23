import os
import queue
import shutil
import subprocess
import sys
import threading
from tkinter import filedialog

import customtkinter as ctk

import aurora
import install_ops
from aurora import GradientProgress, font
from i18n import DEFAULT_LANG, LANGS, Translator

STEPS_KEYS = ["step_welcome", "step_options", "step_progress", "step_done"]
WIDTH, HEIGHT = 880, 600
SIDEBAR = 252


def icon_file():
    candidates = [
        os.path.join(install_ops.payload_dir(), "icon.ico"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "icon.ico"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return ""


class SetupApp(ctk.CTk):
    def __init__(self, target_dir=None, lang=DEFAULT_LANG, theme="dark"):
        self.lang = lang if lang in LANGS else DEFAULT_LANG
        self.theme = theme if theme in aurora.THEME_ORDER else "dark"
        self.tr = Translator(self.lang)
        self.p = aurora.palette(self.theme)
        super().__init__(fg_color=self.p["BG"])
        self.title(self.tr("win_setup"))
        self.resizable(False, False)
        self._fade_job = None
        self._queue = None
        self._log = []
        self._last_msg = ""
        self._target_progress = 0.0
        self._shown_progress = 0.0
        self._installing = False
        self._finish_pending = False
        self._error = None
        self.step = 0
        self.target = target_dir or install_ops.default_install_dir()
        self.path_var = ctk.StringVar(value=self.target)
        self.opt_desktop = ctk.BooleanVar(value=True)
        self.opt_startmenu = ctk.BooleanVar(value=True)
        self.opt_launch = ctk.BooleanVar(value=True)
        self.form_error = None
        self.lang_box = None
        self.theme_box = None

        self._bg_label = ctk.CTkLabel(self, image=aurora.make_background(WIDTH, HEIGHT, self.theme), text="")
        self._bg_label.place(x=0, y=0)
        self._icon_path = icon_file()
        self._icon_img = aurora.load_icon_image(self._icon_path, 64) if self._icon_path else None
        if self._icon_path:
            try:
                self.iconbitmap(self._icon_path)
            except Exception:
                pass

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
                self._fade_job = self.after(16, step, value)

        self._fade_job = self.after(30, step)

    def _rebuild(self):
        p = self.p
        for widget in list(self.winfo_children()):
            if widget is self._bg_label:
                continue
            widget.destroy()
        self._bg_label.configure(image=aurora.make_background(WIDTH, HEIGHT, self.theme))
        self.configure(fg_color=p["BG"])
        self.title(self.tr("win_setup"))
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
        aurora.make_pill(side, "CRITICA", p).place(x=30, y=38)
        ctk.CTkLabel(side, text="MultiPass", font=font(30, "bold"), text_color=p["TEXT"]).place(x=28, y=84)
        ctk.CTkLabel(side, text=self.tr("side_subtitle"), font=font(13), text_color=p["MUTED"], justify="left", wraplength=196).place(x=30, y=132)
        self._steps_host = ctk.CTkFrame(side, fg_color="transparent")
        self._steps_host.place(x=30, y=224)
        ctk.CTkLabel(side, text="MultiPass 1.1.2", font=font(11, mono=True), text_color=p["MUTED"]).place(x=30, y=520)
        ctk.CTkLabel(side, text="© Critica", font=font(11, mono=True), text_color=p["MUTED"]).place(x=30, y=544)

    def _build_topbar(self):
        p = self.p
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.place(relx=1.0, x=-34, y=22, anchor="ne")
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
        if self.step == 2:
            return
        for code, name in LANGS.items():
            if name == value:
                if code != self.lang:
                    self.lang = code
                    self.tr = Translator(code)
                    self._rebuild()
                return

    def _on_theme(self, value):
        if self.step == 2:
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
        self._set_controls_enabled(step != 2)
        {
            0: self._build_welcome,
            1: self._build_options,
            2: self._build_progress,
            3: self._build_done,
        }[step]()

    def _set_step(self, step):
        self._render_step(step)

    def _content(self, pad_top=64):
        frame = ctk.CTkFrame(self._main, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=(34, 40), pady=(pad_top, 32))
        return frame

    def _build_welcome(self):
        p = self.p
        tr = self.tr
        box = self._content(64)
        hero = ctk.CTkFrame(box, fg_color="transparent")
        hero.pack(fill="x")
        if self._icon_img is not None:
            ctk.CTkLabel(hero, image=self._icon_img, text="").pack(side="left", padx=(0, 16))
        hero_texts = ctk.CTkFrame(hero, fg_color="transparent")
        hero_texts.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(hero_texts, text="MultiPass by Critica", font=font(27, "bold"), text_color=p["TEXT"], anchor="w").pack(fill="x")
        ctk.CTkLabel(
            hero_texts, text=tr("welcome_sub"), font=font(13), text_color=p["MUTED"], justify="left", anchor="w", wraplength=420,
        ).pack(fill="x", pady=(6, 0))
        features = [
            (tr("feat1_title"), tr("feat1_desc"), p["ACCENT"]),
            (tr("feat2_title"), tr("feat2_desc"), p["CYAN"]),
            (tr("feat3_title"), tr("feat3_desc"), p["ACCENT_LIGHT"]),
        ]
        for index, (title, description, color) in enumerate(features):
            card = ctk.CTkFrame(box, fg_color=p["SURFACE"], corner_radius=14, border_width=1, border_color=p["BORDER"])
            card.pack(fill="x", pady=(18 if index == 0 else 6, 0))
            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(fill="x", padx=16, pady=12)
            bar = ctk.CTkFrame(inner, width=4, height=36, corner_radius=2, fg_color=color)
            bar.pack(side="left", padx=(0, 14))
            bar.pack_propagate(False)
            texts = ctk.CTkFrame(inner, fg_color="transparent")
            texts.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(texts, text=title, font=font(14, "bold"), text_color=p["TEXT"], anchor="w").pack(fill="x")
            ctk.CTkLabel(texts, text=description, font=font(12), text_color=p["MUTED"], anchor="w", justify="left", wraplength=470).pack(fill="x", pady=(2, 0))
        footer = ctk.CTkFrame(box, fg_color="transparent")
        footer.pack(side="bottom", fill="x")
        ctk.CTkLabel(footer, text=tr("welcome_version"), font=font(11, mono=True), text_color=p["MUTED"]).pack(side="left", pady=(0, 8))
        ctk.CTkButton(
            footer, text=tr("btn_next"), width=170, height=44, corner_radius=12,
            fg_color=p["ACCENT"], hover_color=p["ACCENT_HOVER"], text_color=p["ON_ACCENT"], font=font(14, "bold"),
            command=lambda: self._set_step(1),
        ).pack(side="right")

    def _target_path(self):
        return self.path_var.get().strip().strip('"')

    def _update_space(self):
        path = self._target_path()
        probe = path
        while probe and not os.path.isdir(probe):
            parent = os.path.dirname(probe)
            if parent == probe:
                break
            probe = parent
        try:
            free, _, _ = shutil.disk_usage(probe or os.environ.get("SystemDrive", "C:") + "\\")
            text = self.tr("opts_free", gb=f"{free / (1024 ** 3):.1f}")
        except OSError:
            text = ""
        if hasattr(self, "space_label") and self.space_label.winfo_exists():
            self.space_label.configure(text=text)

    def _browse(self):
        initial = self._target_path() if os.path.isdir(self._target_path()) else os.path.dirname(self._target_path()) or os.path.expanduser("~")
        folder = filedialog.askdirectory(parent=self, title=self.tr("opts_folder"), initialdir=initial)
        if folder:
            self.path_var.set(os.path.join(folder, "MultiPass") if os.path.basename(folder).lower() != "multipass" else folder)
            self._update_space()

    def _build_options(self):
        p = self.p
        tr = self.tr
        box = self._content(64)
        ctk.CTkLabel(box, text=tr("opts_title"), font=font(27, "bold"), text_color=p["TEXT"], anchor="w").pack(fill="x")
        ctk.CTkLabel(box, text=tr("opts_sub"), font=font(13), text_color=p["MUTED"], anchor="w", justify="left", wraplength=500).pack(fill="x", pady=(8, 18))
        ctk.CTkLabel(box, text=tr("opts_folder"), font=font(12), text_color=p["MUTED"], anchor="w").pack(fill="x", pady=(0, 5))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x")
        entry = ctk.CTkEntry(
            row, textvariable=self.path_var, height=42, corner_radius=10, fg_color=p["SURFACE_HI"],
            border_color=p["BORDER"], border_width=1, text_color=p["TEXT"], font=font(13),
        )
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<FocusIn>", lambda _e: entry.configure(border_color=p["ACCENT"]))
        entry.bind("<FocusOut>", lambda _e: entry.configure(border_color=p["BORDER"]))
        entry.bind("<KeyRelease>", lambda _e: self._update_space())
        ctk.CTkButton(
            row, text=tr("opts_browse"), width=100, height=42, corner_radius=10, fg_color="transparent", hover_color=p["SURFACE_HI"],
            border_width=1, border_color=p["BORDER_HI"], text_color=p["TEXT"], font=font(13), command=self._browse,
        ).pack(side="left", padx=(10, 0))
        self.space_label = ctk.CTkLabel(box, text="", font=font(11, mono=True), text_color=p["MUTED"], anchor="w")
        self.space_label.pack(fill="x", pady=(7, 16))
        self._update_space()
        ctk.CTkLabel(box, text=tr("opts_extra"), font=font(12), text_color=p["MUTED"], anchor="w").pack(fill="x", pady=(0, 6))
        options = [
            (tr("opt_desktop"), self.opt_desktop),
            (tr("opt_startmenu"), self.opt_startmenu),
            (tr("opt_launch"), self.opt_launch),
        ]
        for text, variable in options:
            ctk.CTkCheckBox(
                box, text=text, variable=variable, font=font(13), text_color=p["TEXT"], fg_color=p["ACCENT"],
                hover_color=p["ACCENT_HOVER"], border_color=p["BORDER_HI"], checkmark_color=p["ON_ACCENT"],
                checkbox_width=20, checkbox_height=20, corner_radius=6,
            ).pack(anchor="w", pady=6)
        self.form_error = ctk.CTkLabel(box, text="", font=font(12), text_color=p["ERROR"], anchor="w", justify="left", wraplength=500)
        self.form_error.pack(fill="x", pady=(8, 0))
        footer = ctk.CTkFrame(box, fg_color="transparent")
        footer.pack(side="bottom", fill="x")
        ctk.CTkButton(
            footer, text=tr("btn_back"), width=130, height=44, corner_radius=12, fg_color="transparent", hover_color=p["SURFACE_HI"],
            border_width=1, border_color=p["BORDER_HI"], text_color=p["TEXT"], font=font(13), command=lambda: self._set_step(0),
        ).pack(side="left")
        ctk.CTkButton(
            footer, text=tr("btn_install"), width=176, height=44, corner_radius=12,
            fg_color=p["ACCENT"], hover_color=p["ACCENT_HOVER"], text_color=p["ON_ACCENT"], font=font(14, "bold"),
            command=self._start_install,
        ).pack(side="right")

    def _start_install(self):
        target = self._target_path()
        if not target:
            self.form_error.configure(text=self.tr("err_no_folder"))
            return
        try:
            os.makedirs(target, exist_ok=True)
            probe = os.path.join(target, ".write-test")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
        except OSError as exc:
            self.form_error.configure(text=self.tr("err_access", err=exc))
            return
        self._log = []
        self._last_msg = ""
        self._target_progress = 0.0
        self._shown_progress = 0.0
        self._installing = True
        self._finish_pending = False
        self._error = None
        self._queue = queue.Queue()
        desktop = bool(self.opt_desktop.get())
        startmenu = bool(self.opt_startmenu.get())
        messages = {key: self.tr(key) for key in (
            "op_create_folder", "op_copy_main", "op_copy_cli", "op_copy_icon", "op_prepare_uninstaller",
            "op_shortcuts", "op_register", "op_done")}
        self._set_step(2)
        threading.Thread(target=self._worker, args=(target, desktop, startmenu, messages), daemon=True).start()
        self.after(50, self._poll_queue)
        self.after(30, self._animate_progress)

    def _worker(self, target, desktop, startmenu, messages):
        try:
            payload = install_ops.payload_dir()
            install_ops.install(
                payload, target, desktop, startmenu,
                progress=lambda p, m: self._queue.put(("progress", p, m)),
                messages=messages, lang=self.lang, theme=self.theme,
            )
            self._queue.put(("done", None, None))
        except Exception as exc:
            self._queue.put(("error", None, str(exc)))

    def _build_progress(self):
        p = self.p
        tr = self.tr
        box = self._content(64)
        ctk.CTkLabel(box, text=tr("prog_title"), font=font(27, "bold"), text_color=p["TEXT"], anchor="w").pack(fill="x")
        self.status_lbl = ctk.CTkLabel(box, text=tr("prog_preparing"), font=font(13), text_color=p["MUTED"], anchor="w")
        self.status_lbl.pack(fill="x", pady=(8, 26))
        self.progress = GradientProgress(box, width=496, height=14, p=p)
        self.progress.pack(anchor="w")
        percent_row = ctk.CTkFrame(box, fg_color="transparent")
        percent_row.pack(fill="x", pady=(10, 22))
        self.percent_lbl = ctk.CTkLabel(percent_row, text="0%", font=font(26, "bold", mono=True), text_color=p["ACCENT_LIGHT"])
        self.percent_lbl.pack(side="left")
        ctk.CTkLabel(percent_row, text=tr("prog_note"), font=font(12), text_color=p["MUTED"]).pack(side="left", padx=(12, 0), pady=(10, 0))
        log_card = ctk.CTkFrame(box, fg_color=p["SURFACE"], corner_radius=14, border_width=1, border_color=p["BORDER"])
        log_card.pack(fill="x")
        self.log_lbl = ctk.CTkLabel(
            log_card, text="", font=font(11, mono=True), text_color=p["MUTED"], anchor="w", justify="left", wraplength=480,
        )
        self.log_lbl.pack(fill="x", padx=18, pady=14)
        self.err_lbl = ctk.CTkLabel(box, text="", font=font(12), text_color=p["ERROR"], anchor="w", justify="left", wraplength=500)
        self.err_lbl.pack(fill="x", pady=(16, 0))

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
                self._installing = False
                self._target_progress = 1.0
                self._finish_pending = True
            elif kind == "error":
                self._installing = False
                self._error = message
        if self._installing:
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
                self.err_lbl.configure(text=self.tr("err_install", err=self._error))
            return
        if self._finish_pending and self._shown_progress >= 0.995:
            self._finish_pending = False
            self.after(280, lambda: self._set_step(3))
            return
        self.after(30, self._animate_progress)

    def _build_done(self):
        p = self.p
        tr = self.tr
        box = self._content(64)
        canvas = ctk.CTkCanvas(box, width=76, height=76, bg=p["BG"], highlightthickness=0, bd=0)
        canvas.pack(anchor="w")
        canvas.create_oval(4, 4, 72, 72, fill=p["ACCENT_SOFT"], outline=p["ACCENT_EDGE"], width=2)
        canvas.create_line(22, 39, 33, 50, 55, 27, fill=p["ACCENT_LIGHT"], width=5, capstyle="round", joinstyle="round")
        ctk.CTkLabel(box, text=tr("done_title"), font=font(26, "bold"), text_color=p["TEXT"], anchor="w").pack(fill="x", pady=(16, 8))
        ctk.CTkLabel(box, text=tr("done_installed"), font=font(13), text_color=p["MUTED"], anchor="w").pack(fill="x")
        ctk.CTkLabel(box, text=self._target_path(), font=font(12, mono=True), text_color=p["ACCENT_LIGHT"], anchor="w", justify="left", wraplength=500).pack(fill="x", pady=(4, 18))
        card = ctk.CTkFrame(box, fg_color=p["SURFACE"], corner_radius=14, border_width=1, border_color=p["BORDER"])
        card.pack(fill="x")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=18, pady=13)
        ctk.CTkLabel(inner, text=tr("done_next_title"), font=font(13, "bold"), text_color=p["TEXT"], anchor="w").pack(fill="x")
        for key in ("done_hint1", "done_hint2", "done_hint3"):
            ctk.CTkLabel(inner, text="•  " + tr(key), font=font(12), text_color=p["MUTED"], anchor="w", justify="left", wraplength=480).pack(fill="x", pady=(5, 0))
        footer = ctk.CTkFrame(box, fg_color="transparent")
        footer.pack(side="bottom", fill="x")
        ctk.CTkButton(
            footer, text=tr("btn_open_folder"), width=156, height=44, corner_radius=12, fg_color="transparent", hover_color=p["SURFACE_HI"],
            border_width=1, border_color=p["BORDER_HI"], text_color=p["TEXT"], font=font(13), command=self._open_folder,
        ).pack(side="left")
        primary = tr("btn_launch") if self.opt_launch.get() else tr("btn_finish")
        ctk.CTkButton(
            footer, text=primary, width=200, height=44, corner_radius=12,
            fg_color=p["ACCENT"], hover_color=p["ACCENT_HOVER"], text_color=p["ON_ACCENT"], font=font(14, "bold"), command=self._finish,
        ).pack(side="right")

    def _open_folder(self):
        try:
            os.startfile(self._target_path())
        except OSError:
            pass

    def _finish(self):
        target = self._target_path()
        if self.opt_launch.get():
            launcher = os.path.join(target, "multipass.exe")
            if os.path.isfile(launcher):
                try:
                    subprocess.Popen([launcher], cwd=target)
                except OSError:
                    pass
        self.destroy()


def parse_flags(argv):
    options = {"dir": None, "silent": False, "desktop": True, "startmenu": True, "lang": DEFAULT_LANG, "theme": "dark"}
    for flag, key in (("--dir", "dir"), ("--lang", "lang"), ("--theme", "theme")):
        if flag in argv:
            index = argv.index(flag)
            if index + 1 < len(argv):
                options[key] = argv[index + 1]
    if options["lang"] not in LANGS:
        options["lang"] = DEFAULT_LANG
    if options["theme"] not in aurora.THEME_ORDER:
        options["theme"] = "dark"
    options["silent"] = "--silent" in argv
    options["desktop"] = "--no-desktop" not in argv
    options["startmenu"] = "--no-startmenu" not in argv
    return options


def main():
    options = parse_flags(sys.argv)
    if options["silent"]:
        target = options["dir"] or install_ops.default_install_dir()
        try:
            install_ops.install(
                install_ops.payload_dir(), target, options["desktop"], options["startmenu"],
                lang=options["lang"], theme=options["theme"],
            )
            return 0
        except Exception:
            return 1
    app = SetupApp(target_dir=options["dir"], lang=options["lang"], theme=options["theme"])
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
