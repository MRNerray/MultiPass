import math
import os
import sys
import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter, ImageTk

from i18n import LANGS, Translator
from paths import ICON_PATH, ICON_PNG_PATH
from settings import save_settings
from theme import base_mode, lerp_color, load_icon_image, make_font

IS_WINDOWS = os.name == "nt"
if IS_WINDOWS:
    import ctypes
    import ctypes.wintypes as wt
else:
    ctypes = None
    wt = None

MIN_WIDTH, MIN_HEIGHT = 1060, 720
CORNER_RADIUS = 16

GWL_EXSTYLE = -20
WS_EX_APPWINDOW = 0x00040000
WS_EX_TOOLWINDOW = 0x00000080
SW_MINIMIZE = 6
SW_RESTORE = 9
SPI_GETWORKAREA = 0x0030

RESIZE_CURSORS = {
    "n": "size_ns", "s": "size_ns", "e": "size_we", "w": "size_we",
    "ne": "size_ne_sw", "sw": "size_ne_sw", "nw": "size_nw_se", "se": "size_nw_se",
}


class BaseMixin:
    def _set_iconphoto(self, window):
        if os.path.exists(ICON_PNG_PATH):
            try:
                if getattr(self, "_tk_icon", None) is None:
                    self._tk_icon = tk.PhotoImage(file=ICON_PNG_PATH)
                window.iconphoto(True, self._tk_icon)
            except Exception:
                pass

    def _apply_icon(self):
        if IS_WINDOWS:
            if os.path.exists(ICON_PATH):
                try:
                    self.iconbitmap(ICON_PATH)
                except Exception:
                    pass
        else:
            self._set_iconphoto(self)

    def _apply_toplevel_icon(self, window):
        if IS_WINDOWS:
            if os.path.exists(ICON_PATH):
                try:
                    window.iconbitmap(ICON_PATH)
                except Exception:
                    pass
        else:
            self._set_iconphoto(window)

    def _load_icons(self):
        icon_file = ICON_PATH if IS_WINDOWS else (ICON_PNG_PATH if os.path.exists(ICON_PNG_PATH) else ICON_PATH)
        if os.path.exists(icon_file):
            self._icon_big = load_icon_image(icon_file, 76)
            self._icon_mid = load_icon_image(icon_file, 38)
            self._icon_small = load_icon_image(icon_file, 20)
        else:
            self._icon_big = None
            self._icon_mid = None
            self._icon_small = None

    def _hwnd(self):
        hwnd = self.winfo_id()
        parent = ctypes.windll.user32.GetParent(hwnd)
        return parent or hwnd

    def _style_toplevel(self, window):
        if not IS_WINDOWS:
            return
        try:
            window.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
            value = ctypes.c_int(1 if base_mode(self.theme) == "dark" else 0)
            for attribute in (20, 19):
                if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value)) == 0:
                    break
            corner = ctypes.c_int(2)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))
        except Exception:
            pass

    def _update_titlebar(self):
        if not IS_WINDOWS:
            return
        try:
            hwnd = self._hwnd()
            corner = ctypes.c_int(2)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))
        except Exception:
            pass

    def _apply_window_style(self):
        if not IS_WINDOWS:
            return
        try:
            hwnd = self._hwnd()
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            style = (style | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        except Exception:
            pass

    def _apply_round_region(self):
        self._region_job = None
        if not IS_WINDOWS:
            return
        try:
            hwnd = self._hwnd()
            if self._maximized:
                ctypes.windll.user32.SetWindowRgn(hwnd, None, True)
                return
            width, height = self.winfo_width(), self.winfo_height()
            if width < 50 or height < 50:
                return
            region = ctypes.windll.gdi32.CreateRoundRectRgn(0, 0, width + 1, height + 1, CORNER_RADIUS * 2, CORNER_RADIUS * 2)
            ctypes.windll.user32.SetWindowRgn(hwnd, region, True)
        except Exception:
            pass

    def _schedule_region(self):
        if not IS_WINDOWS:
            return
        if getattr(self, "_region_job", None):
            try:
                self.after_cancel(self._region_job)
            except Exception:
                pass
        self._region_job = self.after(30, self._apply_round_region)

    def _center_window(self, width, height):
        x = max((self.winfo_screenwidth() - width) // 2, 0)
        y = max((self.winfo_screenheight() - height) // 3, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _fade_in(self):
        if self._fade_job:
            try:
                self.after_cancel(self._fade_job)
            except Exception:
                pass
            self._fade_job = None
        try:
            self.attributes("-alpha", 0.0)
        except Exception:
            return

        def step(value=0.0):
            value = min(1.0, value + 0.09)
            try:
                self.attributes("-alpha", value)
            except Exception:
                return
            if value < 1.0:
                self._fade_job = self.after(16, step, value)
            else:
                self._fade_job = None

        self._fade_job = self.after(20, step)

    def _pulse_dot(self, dot, phase=0):
        try:
            if not dot.winfo_exists():
                return
            dot.configure(fg_color=self.p["ACCENT"] if phase % 2 == 0 else self.p["ACCENT_LIGHT"])
            self.after(1100, lambda: self._pulse_dot(dot, phase + 1))
        except tk.TclError:
            pass

    def font(self, size, weight="normal", mono=False):
        return make_font(size, weight, mono)

    def _focus_later(self, widget):
        self.after(80, lambda: widget.focus_set() if widget.winfo_exists() else None)

    def _clear(self):
        self._close_popup()
        self._stop_new_year()
        self._stop_glass_bg()
        for widget in self.winfo_children():
            widget.destroy()
        self._bg_label = None

    # --- custom dropdown popup ---------------------------------------------------

    def _close_popup(self):
        popup = getattr(self, "_popup", None)
        self._popup = None
        if popup:
            try:
                popup["window"].destroy()
            except Exception:
                pass

    def _pick_popup(self, value):
        popup = getattr(self, "_popup", None)
        self._popup = None
        callback = popup["on_pick"] if popup else None
        if popup:
            try:
                popup["window"].destroy()
            except Exception:
                pass
        if callback is not None:
            callback(value)

    def _close_popup_if_outside(self, event):
        popup = getattr(self, "_popup", None)
        if not popup:
            return
        window = popup["window"]
        anchor = popup["anchor"]
        try:
            px, py = window.winfo_rootx(), window.winfo_rooty()
            pw, ph = window.winfo_width(), window.winfo_height()
            if px <= event.x_root <= px + pw and py <= event.y_root <= py + ph:
                return
            ax, ay = anchor.winfo_rootx(), anchor.winfo_rooty()
            aw, ah = anchor.winfo_width(), anchor.winfo_height()
            if ax <= event.x_root <= ax + aw and ay <= event.y_root <= ay + ah:
                return
        except Exception:
            pass
        self._close_popup()

    def _open_select_popup(self, anchor, values, current, on_pick, width=None, min_width=170):
        self._close_popup()
        p = self.p
        popup = tk.Toplevel(self)
        popup.overrideredirect(True)
        popup.configure(bg=p["BORDER"])
        try:
            popup.attributes("-topmost", True)
            popup.wm_attributes("-alpha", 0.98)
        except Exception:
            pass
        w = max(int(width or anchor.winfo_width()), min_width)
        row_h = 36
        visible = min(max(len(values), 1), 8)
        searchable = len(values) > 12
        h = visible * row_h + 12 + (44 if searchable else 0)
        x = anchor.winfo_rootx()
        y = anchor.winfo_rooty() + anchor.winfo_height() + 4
        if y + h > self.winfo_screenheight() - 40:
            y = anchor.winfo_rooty() - h - 4
        popup.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")
        inner = ctk.CTkFrame(popup, fg_color=p["SURFACE_HI"], corner_radius=0, border_width=0)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        search_var = None
        entry = None
        if searchable:
            search_var = tk.StringVar(master=popup)
            entry = ctk.CTkEntry(
                inner, textvariable=search_var, placeholder_text=self.tr("search_label"), height=30,
                corner_radius=8, fg_color=p["INPUT"], border_width=1, border_color=p["BORDER"],
                text_color=p["TEXT"], placeholder_text_color=p["MUTED"], font=self.font(12),
            )
            entry.pack(fill="x", padx=6, pady=(6, 2))
            entry.bind("<Escape>", lambda _e: self._close_popup())
        sf = ctk.CTkScrollableFrame(
            inner, fg_color=p["SURFACE_HI"], corner_radius=0,
            scrollbar_fg_color=p["SURFACE_HI"], scrollbar_button_color=p["BORDER"],
            scrollbar_button_hover_color=p["BORDER_HI"],
        )
        sf.pack(fill="both", expand=True, padx=2, pady=2)
        rows = []
        for item in values:
            selected = item == current
            button = ctk.CTkButton(
                sf, text=item, anchor="w", height=32, corner_radius=8,
                fg_color=p["ACCENT_SOFT"] if selected else "transparent",
                hover_color=p["ACCENT_SOFT_HOVER"] if selected else p["ACCENT_SOFT"],
                text_color=p["ACCENT_LIGHT"] if selected else p["TEXT"],
                font=self.font(12), command=lambda v=item: self._pick_popup(v),
            )
            button.pack(fill="x", pady=2, padx=2)
            rows.append((item, button))
        if searchable:
            def _filter(*_args):
                needle = search_var.get().strip().lower()
                for item, button in rows:
                    if needle and needle not in item.lower():
                        button.pack_forget()
                    else:
                        button.pack(fill="x", pady=2, padx=2)
                try:
                    sf._parent_canvas.yview_moveto(0)
                except Exception:
                    pass
            search_var.trace_add("write", _filter)
        popup.bind("<Escape>", lambda _e: self._close_popup())
        self._popup = {"window": popup, "anchor": anchor, "on_pick": on_pick}
        popup.update_idletasks()
        try:
            popup.focus_force()
            if entry is not None:
                entry.focus_set()
        except Exception:
            pass

    def _add_background(self):
        self.configure(fg_color=self.p["BG"])
        self._bg_label = None
        self._bg_image = None
        self._bg_w = self.winfo_width()
        self._bg_h = self.winfo_height()
        self._start_glass_bg()

    def _glass_shine(self, parent, height=3, bg=None):
        p = self.p
        base = bg or p.get("SURFACE", p["BG"])
        canvas = tk.Canvas(parent, height=height, highlightthickness=0, bd=0, bg=base)
        stops = [(0.0, p["ACCENT"]), (0.45, p["ACCENT_LIGHT"]), (0.75, p["CYAN"]), (1.0, p["ACCENT"])]

        def redraw(_event=None):
            try:
                width = max(canvas.winfo_width(), 2)
                canvas.delete("all")
                steps = 80
                for i in range(steps):
                    x0 = int(width * i / steps)
                    x1 = int(width * (i + 1) / steps) + 1
                    pos = (i + 0.5) / steps
                    color = stops[-1][1]
                    for k in range(len(stops) - 1):
                        if stops[k][0] <= pos <= stops[k + 1][0]:
                            u = (pos - stops[k][0]) / (stops[k + 1][0] - stops[k][0])
                            color = lerp_color(stops[k][1], stops[k + 1][1], u)
                            break
                    canvas.create_rectangle(x0, 0, x1, height, outline="", fill=color)
            except tk.TclError:
                pass

        canvas.bind("<Configure>", redraw)
        self.after(30, redraw)
        return canvas

    def _stop_glass_bg(self):
        job = getattr(self, "_bg_job", None)
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._bg_job = None
        self._bg_canvas = None
        self._bg_tk = None
        self._bg_size = None

    def _start_glass_bg(self):
        self._stop_glass_bg()
        if getattr(self, "screen", None) not in ("auth", "name"):
            return
        if base_mode(getattr(self, "theme", "dark")) != "dark":
            return
        try:
            canvas = tk.Canvas(self, bg=self.p["BG"], highlightthickness=0, bd=0)
            canvas.place(x=0, y=0, relwidth=1, relheight=1)
            canvas.lower()
            canvas.bind("<Configure>", self._on_glass_bg_configure)
            self._bg_canvas = canvas
            self.after(40, self._render_glass_bg)
        except Exception:
            self._bg_canvas = None

    def _on_glass_bg_configure(self, event):
        if event.width < 120 or event.height < 120:
            return
        if getattr(self, "_bg_job", None) is not None:
            try:
                self.after_cancel(self._bg_job)
            except Exception:
                pass
        self._bg_job = self.after(120, self._render_glass_bg)

    @staticmethod
    def _hex_rgb(color):
        color = color.lstrip("#")
        if len(color) == 3:
            color = "".join(ch * 2 for ch in color)
        return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))

    def _render_glass_bg(self):
        self._bg_job = None
        canvas = getattr(self, "_bg_canvas", None)
        if canvas is None:
            return
        try:
            if not canvas.winfo_exists():
                return
            width, height = canvas.winfo_width(), canvas.winfo_height()
        except tk.TclError:
            return
        if width < 120 or height < 120:
            self._bg_job = self.after(80, self._render_glass_bg)
            return
        if getattr(self, "_bg_size", None) == (width, height):
            return
        self._bg_size = (width, height)
        p = self.p
        base = Image.new("RGB", (width, height), self._hex_rgb(p["BG"]))
        layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        radius = int(max(width, height) * 0.34)
        accent = self._hex_rgb(p["ACCENT"])
        hover = self._hex_rgb(p["ACCENT_HOVER"])
        cyan = self._hex_rgb(p["CYAN"])
        for cx, cy, r, color in (
            (int(width * 0.84), int(height * 0.12), radius, (*accent, 150)),
            (int(width * 0.10), int(height * 0.86), int(radius * 0.95), (*hover, 130)),
            (int(width * 0.55), int(height * 0.62), int(radius * 0.70), (*hover, 45)),
            (int(width * 0.98), int(height * 0.85), int(radius * 0.70), (*cyan, 60)),
        ):
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)
        layer = layer.filter(ImageFilter.GaussianBlur(radius=max(48, max(width, height) // 12)))
        scene = Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")
        try:
            self._bg_tk = ImageTk.PhotoImage(scene)
            canvas.delete("all")
            canvas.create_image(0, 0, anchor="nw", image=self._bg_tk)
        except Exception:
            pass

    # --- new year mode ---------------------------------------------------------

    def _stop_new_year(self):
        job = getattr(self, "_ny_job", None)
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._ny_job = None
        self._ny_canvas = None
        self._ny_bulbs = []

    def _build_new_year_strip(self):
        self._stop_new_year()
        if not getattr(self, "new_year", False):
            return None
        p = self.p
        canvas = tk.Canvas(self, height=56, bg=p["BG"], highlightthickness=0, bd=0)
        canvas.pack(fill="x", padx=0, pady=0)
        self._ny_canvas = canvas
        canvas.bind("<Configure>", lambda e: self._draw_new_year(e.width, e.height))
        self._ny_job = self.after(520, self._ny_twinkle)
        return canvas

    def _draw_new_year(self, width, height):
        canvas = getattr(self, "_ny_canvas", None)
        if canvas is None:
            return
        try:
            if not canvas.winfo_exists():
                return
        except tk.TclError:
            return
        w = max(int(width or canvas.winfo_width()), 40)
        h = max(int(height or 56), 40)
        p = self.p
        bg = p["BG"]
        canvas.configure(bg=bg)
        canvas.delete("all")
        wire = "#3F6B52"
        wire_hi = "#6E9A76"
        swags = max(3, w // 380)
        seg = w / swags
        self._ny_bulbs = []
        bulb_colors = ["#FFD166", "#FF6B6B", "#4ADE80", "#7DD3FC", "#F0ABFC", "#FB923C"]

        def wire_points(x0, x1):
            pts = []
            for k in range(25):
                t = k / 24
                x = x0 + (x1 - x0) * t
                y = 8 + 20 * math.sin(math.pi * t)
                pts.extend((x, y))
            return pts

        for s_index in range(swags):
            x0 = s_index * seg
            x1 = (s_index + 1) * seg
            pts = wire_points(x0, x1)
            canvas.create_line(*pts, fill="#172B3C", width=5, smooth=True, capstyle="round")
            canvas.create_line(*pts, fill=wire, width=2, smooth=True, capstyle="round")
            canvas.create_line(*pts, fill=wire_hi, width=1, smooth=True, capstyle="round")
            count = 7 if seg >= 260 else 6
            for i in range(count):
                t = (i + 0.5) / count
                x = x0 + seg * t
                wy = 8 + 20 * math.sin(math.pi * t)
                cap_y = wy + 2
                color = bulb_colors[(s_index * 3 + i) % len(bulb_colors)]
                cy = cap_y + 8
                canvas.create_line(x, wy, x, cap_y + 1, fill=wire_hi, width=1)
                h1 = canvas.create_oval(x - 9, cy - 9, x + 9, cy + 9, fill=lerp_color(bg, color, 0.10), outline="")
                h2 = canvas.create_oval(x - 5.5, cy - 5.5, x + 5.5, cy + 5.5, fill=lerp_color(bg, color, 0.30), outline="")
                canvas.create_rectangle(x - 2.5, cap_y, x + 2.5, cap_y + 3, fill="#9A8350", outline="")
                bulb = canvas.create_oval(
                    x - 3.2, cy - 3.2, x + 3.2, cy + 3.2, fill=color,
                    outline=lerp_color(color, "#FFFFFF", 0.4), width=1,
                )
                self._ny_bulbs.append({
                    "h1": h1, "h2": h2, "bulb": bulb, "color": color,
                    "phase": (s_index * 2 + i) % 6,
                })

        def swag_y(x):
            s_index = min(max(int(x // seg), 0), swags - 1)
            t = (x - s_index * seg) / seg
            return 8 + 20 * math.sin(math.pi * max(0.0, min(1.0, t)))

        ball_colors = ["#E63946", "#F4C542", "#2EC4B6", "#7C5CE0", "#F97316", "#38BDF8"]
        for index, frac in enumerate((0.07, 0.23, 0.41, 0.61, 0.78, 0.93)):
            x = w * frac
            wy = swag_y(x)
            drop = 8 + (index % 3) * 3
            r = 7.5 + (index % 2)
            cy = min(wy + drop + r, h - r - 2)
            color = ball_colors[index % len(ball_colors)]
            canvas.create_line(x, wy, x, cy - r - 5, fill="#D8C690", width=1)
            canvas.create_rectangle(x - 3, cy - r - 5, x + 3, cy - r - 1, fill="#D4AF37", outline="#8A6D1F")
            canvas.create_oval(x - 1.5, cy - r - 8, x + 1.5, cy - r - 4, outline="#D4AF37", width=1)
            canvas.create_oval(x - r, cy - r, x + r, cy + r, fill=lerp_color(color, "#000000", 0.28), outline="")
            canvas.create_oval(x - r + 1, cy - r + 0.5, x + r - 1, cy + r - 1, fill=color, outline="")
            canvas.create_oval(
                x - r * 0.58, cy - r * 0.66, x - r * 0.05, cy - r * 0.14,
                fill=lerp_color(color, "#FFFFFF", 0.58), outline="",
            )
            canvas.create_text(
                x + r * 0.25, cy + r * 0.25, text="✦",
                fill=lerp_color(color, "#FFFFFF", 0.75), font=("Segoe UI", 6),
            )

        sparkle = [("❄", 0.02, 0.26), ("✦", 0.14, 0.72), ("❄", 0.31, 0.22), ("✦", 0.49, 0.80),
                   ("❄", 0.67, 0.24), ("✦", 0.83, 0.74), ("❄", 0.97, 0.28)]
        for symbol, fx, fy in sparkle:
            canvas.create_text(
                w * fx, h * fy, text=symbol, fill="#BFE9FF" if symbol == "❄" else "#FFE08A",
                font=("Segoe UI", 9 if symbol == "❄" else 7),
            )

    def _ny_twinkle(self, step=0):
        self._ny_job = None
        canvas = getattr(self, "_ny_canvas", None)
        if not getattr(self, "new_year", False) or canvas is None:
            return
        try:
            if not canvas.winfo_exists():
                return
            bg = self.p["BG"]
            for index, info in enumerate(self._ny_bulbs):
                color = info["color"]
                lit = ((step + info["phase"]) % 5) not in (1, 2)
                if lit:
                    bulb_color = color
                    h1_color = lerp_color(bg, color, 0.18)
                    h2_color = lerp_color(bg, color, 0.45)
                else:
                    bulb_color = lerp_color(bg, color, 0.5)
                    h1_color = lerp_color(bg, color, 0.04)
                    h2_color = lerp_color(bg, color, 0.12)
                canvas.itemconfigure(info["bulb"], fill=bulb_color)
                canvas.itemconfigure(info["h1"], fill=h1_color)
                canvas.itemconfigure(info["h2"], fill=h2_color)
            self._ny_job = self.after(520, lambda: self._ny_twinkle(step + 1))
        except tk.TclError:
            self._ny_job = None

    def _on_configure(self, event):
        if event.widget is not self:
            return
        width, height = event.width, event.height
        if width <= 200 or height <= 200:
            return
        size = (width, height)
        if getattr(self, "_last_configured_size", None) == size:
            return
        self._last_configured_size = size
        self._close_popup()
        self._schedule_region()

    # --- frameless window chrome -------------------------------------------------

    def _bind_window_events(self):
        self.bind("<Configure>", self._on_configure)
        if not IS_WINDOWS:
            return
        self.bind_all("<Motion>", self._pointer_motion, add="+")
        self.bind_all("<ButtonPress-1>", self._pointer_press, add="+")
        self.bind_all("<B1-Motion>", self._pointer_drag, add="+")
        self.bind_all("<ButtonRelease-1>", self._pointer_release, add="+")

    def _minimize(self):
        if IS_WINDOWS:
            try:
                ctypes.windll.user32.ShowWindow(self._hwnd(), SW_MINIMIZE)
            except Exception:
                pass
        else:
            try:
                self.iconify()
            except Exception:
                pass

    def _close_window(self):
        self.destroy()

    def _toggle_maximize(self):
        if not IS_WINDOWS:
            if self._maximized:
                self._maximized = False
                try:
                    self.state("normal")
                except Exception:
                    pass
                if self._saved_geometry:
                    self.geometry(self._saved_geometry)
            else:
                self._saved_geometry = self.geometry()
                self._maximized = True
                try:
                    self.state("zoomed")
                except Exception:
                    try:
                        self.attributes("-zoomed", True)
                    except Exception:
                        self.geometry(f"{self.winfo_screenwidth()}x{self.winfo_screenheight()}+0+0")
            self._update_max_button()
            return
        if self._maximized:
            self._maximized = False
            if self._saved_geometry:
                self.geometry(self._saved_geometry)
            self._update_max_button()
            self._schedule_region()
        else:
            self._saved_geometry = self.geometry()
            rect = wt.RECT()
            ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0)
            width = max(rect.right - rect.left, MIN_WIDTH)
            height = max(rect.bottom - rect.top, MIN_HEIGHT)
            self._maximized = True
            try:
                ctypes.windll.user32.SetWindowRgn(self._hwnd(), None, True)
            except Exception:
                pass
            self.geometry(f"{width}x{height}+{rect.left}+{rect.top}")
            self._update_max_button()

    def _update_max_button(self):
        button = getattr(self, "_max_btn", None)
        if button is not None:
            try:
                if button.winfo_exists():
                    button.configure(text="❐" if self._maximized else "□")
            except Exception:
                pass

    def _on_bar_press(self, event):
        if self._maximized:
            self._drag_offset = None
            return
        self._drag_offset = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _on_bar_drag(self, event):
        if self._maximized or not self._drag_offset:
            return
        x = event.x_root - self._drag_offset[0]
        y = event.y_root - self._drag_offset[1]
        self.geometry(f"+{x}+{y}")

    def _on_bar_release(self, _event):
        self._drag_offset = None

    def _edge_at(self, event):
        if self._maximized or self._resizing:
            return None
        x = event.x_root - self.winfo_x()
        y = event.y_root - self.winfo_y()
        width, height = self.winfo_width(), self.winfo_height()
        if not (0 <= x <= width and 0 <= y <= height):
            return None
        edge = ""
        if x <= 6:
            edge += "w"
        elif x >= width - 6:
            edge += "e"
        if y <= 6:
            edge += "n"
        elif y >= height - 6:
            edge += "s"
        return edge or None

    def _pointer_motion(self, event):
        if self._resizing:
            return
        edge = self._edge_at(event)
        shape = RESIZE_CURSORS.get(edge, "arrow") if edge else "arrow"
        if shape != getattr(self, "_cursor_shape", None):
            self._cursor_shape = shape
            try:
                self.configure(cursor=shape)
            except Exception:
                pass

    def _pointer_press(self, event):
        self._close_popup_if_outside(event)
        edge = self._edge_at(event)
        if not edge:
            return
        self._resizing = True
        self._resize_edge = edge
        self._resize_start = (event.x_root, event.y_root, self.winfo_x(), self.winfo_y(), self.winfo_width(), self.winfo_height())
        try:
            ctypes.windll.user32.SetWindowRgn(self._hwnd(), None, True)
        except Exception:
            pass

    def _pointer_drag(self, event):
        if not self._resizing or not self._resize_start:
            return
        start_x, start_y, win_x, win_y, win_w, win_h = self._resize_start
        dx, dy = event.x_root - start_x, event.y_root - start_y
        edge = self._resize_edge
        x, y, width, height = win_x, win_y, win_w, win_h
        if "e" in edge:
            width = max(MIN_WIDTH, win_w + dx)
        if "s" in edge:
            height = max(MIN_HEIGHT, win_h + dy)
        if "w" in edge:
            new_width = max(MIN_WIDTH, win_w - dx)
            x = win_x + (win_w - new_width)
            width = new_width
        if "n" in edge:
            new_height = max(MIN_HEIGHT, win_h - dy)
            y = win_y + (win_h - new_height)
            height = new_height
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _pointer_release(self, _event):
        if self._resizing:
            self._resizing = False
            self._resize_edge = None
            self._resize_start = None
            self._schedule_region()
            self._update_max_button()

    def _window_button(self, parent, text, command, close=False):
        p = self.p
        if close:
            return ctk.CTkButton(
                parent, text=text, command=command, width=38, height=30, corner_radius=8,
                fg_color="transparent", hover_color=p["DANGER_HOVER"], text_color=p["ERROR"],
                font=self.font(12, "bold"), border_width=0,
            )
        return ctk.CTkButton(
            parent, text=text, command=command, width=38, height=30, corner_radius=8,
            fg_color="transparent", hover_color=p["SURFACE_HI"], text_color=p["MUTED"],
            font=self.font(14), border_width=0,
        )

    def _build_window_bar(self):
        p = self.p
        bar = ctk.CTkFrame(self, height=46, fg_color="transparent", corner_radius=0)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        self._window_bar = bar
        left = ctk.CTkFrame(bar, fg_color="transparent")
        left.pack(side="left", padx=(16, 0), pady=8)
        draggable = [bar, left]
        if self._icon_small is not None:
            icon_label = ctk.CTkLabel(left, image=self._icon_small, text="")
            icon_label.pack(side="left", padx=(0, 8))
            draggable.append(icon_label)
        brand_text = "MultiPass ❄" if getattr(self, "new_year", False) else "MultiPass"
        brand = ctk.CTkLabel(left, text=brand_text, font=self.font(14, "bold"), text_color=p["TEXT"])
        brand.pack(side="left")
        tag = ctk.CTkLabel(left, text="by Critica", font=self.font(11, mono=True), text_color=p["MUTED"])
        tag.pack(side="left", padx=(6, 0))
        draggable += [brand, tag]
        if IS_WINDOWS:
            for widget in draggable:
                widget.bind("<ButtonPress-1>", self._on_bar_press)
                widget.bind("<B1-Motion>", self._on_bar_drag)
                widget.bind("<ButtonRelease-1>", self._on_bar_release)
                widget.bind("<Double-Button-1>", lambda _e: self._toggle_maximize())
        right = ctk.CTkFrame(bar, fg_color="transparent")
        right.pack(side="right", padx=(0, 10), pady=8)
        self._make_lang_theme_controls(right, compact=True).pack(side="left", padx=(0, 10))
        if IS_WINDOWS:
            self._min_btn = self._window_button(right, "—", self._minimize)
            self._min_btn.pack(side="left", padx=(0, 2))
            self._max_btn = self._window_button(right, "❐" if self._maximized else "□", self._toggle_maximize)
            self._max_btn.pack(side="left", padx=(0, 2))
            self._close_btn = self._window_button(right, "✕", self._close_window, close=True)
            self._close_btn.pack(side="left")
        shine = self._glass_shine(bar, height=2, bg=p["BG"])
        shine.place(relx=0, rely=1.0, relwidth=1, anchor="sw")
        self._build_new_year_strip()
        return bar

    def _make_entry(self, parent, variable, width=420, placeholder=None, show=None, height=44):
        p = self.p
        options = dict(
            textvariable=variable, width=width, height=height, corner_radius=12,
            fg_color=p["INPUT"], border_color=p["BORDER"], border_width=1,
            text_color=p["TEXT"], placeholder_text_color=p["MUTED"], font=self.font(14),
        )
        if placeholder:
            options["placeholder_text"] = placeholder
        if show:
            options["show"] = show
        entry = ctk.CTkEntry(parent, **options)
        entry.bind("<FocusIn>", lambda _e: entry.configure(border_color=p["ACCENT"]))
        entry.bind("<FocusOut>", lambda _e: entry.configure(border_color=p["BORDER"]))
        return entry

    def _primary_button(self, parent, text, command, width=170, height=46, **kwargs):
        p = self.p
        return ctk.CTkButton(
            parent, text=text, command=command, width=width, height=height, corner_radius=12,
            fg_color=p["ACCENT"], hover_color=p["ACCENT_HOVER"], text_color=p["ON_ACCENT"],
            border_width=1, border_color=p["ACCENT_LIGHT"], font=self.font(14, "bold"), **kwargs,
        )

    def _ghost_button(self, parent, text, command, width=130, height=38, **kwargs):
        p = self.p
        return ctk.CTkButton(
            parent, text=text, command=command, width=170 if width is None else width, height=height, corner_radius=10,
            fg_color="transparent", hover_color=p["SURFACE_HI"], border_width=1, border_color=p["BORDER_HI"],
            text_color=p["TEXT"], font=self.font(13), **kwargs,
        )

    def _soft_button(self, parent, text, command, width=150, height=40, **kwargs):
        p = self.p
        return ctk.CTkButton(
            parent, text=text, command=command, width=width, height=height, corner_radius=10,
            fg_color=p["ACCENT_SOFT"], hover_color=p["ACCENT_SOFT_HOVER"], text_color=p["ACCENT_LIGHT"],
            border_width=1, border_color=p["ACCENT_EDGE"], font=self.font(13, "bold"), **kwargs,
        )

    def _make_lang_theme_controls(self, parent, compact=False):
        p = self.p
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        height = 30 if compact else 38
        combo = AuroraSelect(
            self, wrap, values=list(LANGS.values()), value=LANGS.get(self.lang, ""),
            command=self._on_language_pick, width=142 if compact else 200, height=height,
            radius=9 if compact else 10, fill=p["SURFACE_HI"], compact=compact,
        )
        combo.pack(side="left")
        self.lang_select = combo
        theme_btn = ctk.CTkButton(
            wrap, text="☀" if base_mode(self.theme) == "dark" else "☾", width=34 if compact else 38, height=height,
            corner_radius=9 if compact else 10, fg_color="transparent", hover_color=p["SURFACE_HI"],
            border_width=1, border_color=p["BORDER"], text_color=p["TEXT"], font=self.font(14 if compact else 15),
            command=self._toggle_theme,
        )
        theme_btn.pack(side="left", padx=(6 if compact else 8, 0))
        return wrap

    def _on_language_pick(self, value):
        for code, name in LANGS.items():
            if name == value:
                if code != self.lang:
                    self.lang = code
                    self.tr = Translator(code)
                    save_settings({"lang": self.lang, "theme": self.theme, "new_year": getattr(self, "new_year", False)})
                    self._rebuild_ui()
                return

    def _set_theme(self, theme_id):
        if getattr(self, "new_year", False) and theme_id != "midnight":
            self.new_year = False
        self.theme = theme_id
        save_settings({"lang": self.lang, "theme": self.theme, "new_year": getattr(self, "new_year", False)})
        self._rebuild_ui()

    def _set_new_year(self, enabled):
        self.new_year = bool(enabled)
        if self.new_year:
            self.theme = "midnight"
        save_settings({"lang": self.lang, "theme": self.theme, "new_year": self.new_year})
        self._rebuild_ui()

    def _toggle_theme(self):
        self._set_theme("light" if base_mode(self.theme) == "dark" else "dark")


class AuroraSelect(ctk.CTkFrame):
    """Небольшой выпадающий список в стиле приложения (не системный Combobox)."""

    def __init__(self, app, parent, values, value="", command=None, width=180, height=38,
                 radius=10, fill=None, compact=False):
        p = app.p
        super().__init__(
            parent, fg_color=fill or p["INPUT"], border_width=1, border_color=p["BORDER"],
            corner_radius=radius, width=width, height=height, cursor="hand2",
        )
        self._app = app
        self._values = list(values)
        self._value = value
        self._command = command
        self.pack_propagate(False)
        self.label = ctk.CTkLabel(
            self, text=value, anchor="w", text_color=p["TEXT"], font=app.font(11 if compact else 13),
        )
        self.label.pack(side="left", fill="x", expand=True, padx=(11 if compact else 14, 2))
        self.arrow = ctk.CTkLabel(self, text="▾", text_color=p["MUTED"], font=app.font(11 if compact else 12))
        self.arrow.pack(side="right", padx=(0, 9))
        for widget in (self, self.label, self.arrow):
            widget.bind("<Button-1>", self._toggle)
            widget.bind("<Enter>", self._hover)
            widget.bind("<Leave>", self._unhover)

    def _hover(self, _event=None):
        self.configure(border_color=self._app.p["BORDER_HI"])

    def _unhover(self, _event=None):
        self.configure(border_color=self._app.p["BORDER"])

    def _toggle(self, _event=None):
        popup = getattr(self._app, "_popup", None)
        if popup and popup.get("anchor") is self:
            self._app._close_popup()
            return
        self._app._open_select_popup(self, self._values, self._value, self._pick, width=self.winfo_width())

    def _pick(self, value):
        self._value = value
        try:
            self.label.configure(text=value)
        except Exception:
            pass
        if self._command is not None:
            self._command(value)

    def set(self, value):
        self._value = value
        self.label.configure(text=value)


class AuroraCombo(ctk.CTkFrame):
    """Поле ввода с кнопкой выбора из списка — для сервиса."""

    def __init__(self, app, parent, variable, values, width=420, height=44, radius=12, compact=False):
        p = app.p
        super().__init__(
            parent, fg_color=p["INPUT"], border_width=1, border_color=p["BORDER"],
            corner_radius=radius, width=width, height=height,
        )
        self._app = app
        self._values = list(values)
        self._variable = variable
        self.pack_propagate(False)
        self.entry = ctk.CTkEntry(
            self, textvariable=variable, fg_color="transparent", border_width=0, corner_radius=0,
            text_color=p["TEXT"], font=app.font(14), placeholder_text_color=p["MUTED"],
        )
        self.entry.pack(side="left", fill="both", expand=True, padx=(14, 2), pady=1)
        self.entry.bind("<FocusIn>", lambda _e: self.configure(border_color=p["ACCENT"]))
        self.entry.bind("<FocusOut>", lambda _e: self.configure(border_color=p["BORDER"]))
        self.arrow = ctk.CTkButton(
            self, text="▾", width=36, height=height - 12, corner_radius=9, fg_color="transparent",
            hover_color=p["ACCENT_SOFT"], text_color=p["MUTED"], font=app.font(13), border_width=0,
            command=self._toggle,
        )
        self.arrow.pack(side="right", padx=(0, 5), pady=4)

    def _toggle(self):
        popup = getattr(self._app, "_popup", None)
        if popup and popup.get("anchor") is self:
            self._app._close_popup()
            return
        self._app._open_select_popup(
            self, self._values, self._variable.get(), self._pick, width=min(self.winfo_width(), 420), min_width=240,
        )

    def _pick(self, value):
        self._variable.set(value)
        try:
            self.entry.focus_set()
        except Exception:
            pass
