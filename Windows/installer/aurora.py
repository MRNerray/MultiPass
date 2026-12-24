import ctypes
import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageChops, ImageDraw, ImageFilter

DARK = {
    "BG": "#0B0B10", "SURFACE": "#13131B", "SURFACE_HI": "#1C1C28", "BORDER": "#2A2A3C", "BORDER_HI": "#3D3D58",
    "TEXT": "#F5F5FA", "MUTED": "#8E8EA6", "ACCENT": "#A78BFA", "ACCENT_HOVER": "#9174F0", "ACCENT_LIGHT": "#C4B5FD",
    "ACCENT_SOFT": "#241D35", "ACCENT_EDGE": "#4A3D72", "ON_ACCENT": "#0B0B10", "CYAN": "#7DD3FC", "SUCCESS": "#86EFAC",
    "ERROR": "#FCA5A5", "WARN": "#FCD34D", "DANGER": "#3A1C24", "DANGER_HOVER": "#4C232E", "DANGER_BORDER": "#6B3040",
    "TRACK": "#222234",
}
MIDNIGHT = {
    "BG": "#070B14", "SURFACE": "#0F1726", "SURFACE_HI": "#172338", "BORDER": "#1F314D", "BORDER_HI": "#2C4468",
    "TEXT": "#F2F6FF", "MUTED": "#8A9BB8", "ACCENT": "#38BDF8", "ACCENT_HOVER": "#0EA5E9", "ACCENT_LIGHT": "#7DD3FC",
    "ACCENT_SOFT": "#12283C", "ACCENT_SOFT_HOVER": "#1A3550", "ACCENT_EDGE": "#2B5678", "ON_ACCENT": "#05121E",
    "CYAN": "#A5F3FC", "SUCCESS": "#86EFAC", "ERROR": "#FCA5A5", "WARN": "#FCD34D", "DANGER": "#3A1C22",
    "DANGER_HOVER": "#4C242A", "DANGER_BORDER": "#6B3040", "TRACK": "#1B2B42",
}
FOREST = {
    "BG": "#08100C", "SURFACE": "#0F1A14", "SURFACE_HI": "#16261E", "BORDER": "#22382C", "BORDER_HI": "#314E3E",
    "TEXT": "#F0FBF4", "MUTED": "#8FAE9B", "ACCENT": "#34D399", "ACCENT_HOVER": "#10B981", "ACCENT_LIGHT": "#6EE7B7",
    "ACCENT_SOFT": "#10291F", "ACCENT_SOFT_HOVER": "#173728", "ACCENT_EDGE": "#2B5E48", "ON_ACCENT": "#04140C",
    "CYAN": "#67E8F9", "SUCCESS": "#A7F3D0", "ERROR": "#FCA5A5", "WARN": "#FDE68A", "DANGER": "#3A1C1E",
    "DANGER_HOVER": "#4C2428", "DANGER_BORDER": "#6B3040", "TRACK": "#1B3025",
}
SUNSET = {
    "BG": "#120B0B", "SURFACE": "#1C1212", "SURFACE_HI": "#281A19", "BORDER": "#3A2725", "BORDER_HI": "#543935",
    "TEXT": "#FFF5F1", "MUTED": "#B79C94", "ACCENT": "#FB923C", "ACCENT_HOVER": "#F97316", "ACCENT_LIGHT": "#FDBA74",
    "ACCENT_SOFT": "#33190E", "ACCENT_SOFT_HOVER": "#442212", "ACCENT_EDGE": "#6E3A22", "ON_ACCENT": "#1A0D05",
    "CYAN": "#FDE68A", "SUCCESS": "#86EFAC", "ERROR": "#FCA5A5", "WARN": "#FCD34D", "DANGER": "#3E1A1A",
    "DANGER_HOVER": "#502323", "DANGER_BORDER": "#73343A", "TRACK": "#33201E",
}
LIGHT = {
    "BG": "#F4F2FB", "SURFACE": "#FFFFFF", "SURFACE_HI": "#ECE8F7", "BORDER": "#DDD6EE", "BORDER_HI": "#C4B9E0",
    "TEXT": "#1C1830", "MUTED": "#6E6686", "ACCENT": "#6D4FD6", "ACCENT_HOVER": "#5B3FC2", "ACCENT_LIGHT": "#5A3DC0",
    "ACCENT_SOFT": "#EEE7FF", "ACCENT_SOFT_HOVER": "#E1D7FF", "ACCENT_EDGE": "#C9BCEF", "ON_ACCENT": "#FFFFFF",
    "CYAN": "#0E8FC7", "SUCCESS": "#15803D", "ERROR": "#DC2626", "WARN": "#B45309", "DANGER": "#FDE7E9",
    "DANGER_HOVER": "#FBD3D8", "DANGER_BORDER": "#EFA3AD", "TRACK": "#DDD6EE",
}
SAND = {
    "BG": "#F7F3EC", "SURFACE": "#FFFFFF", "SURFACE_HI": "#EFE7DA", "BORDER": "#E0D6C4", "BORDER_HI": "#CBBDA4",
    "TEXT": "#241E16", "MUTED": "#7A6E5E", "ACCENT": "#B45309", "ACCENT_HOVER": "#92400E", "ACCENT_LIGHT": "#92400E",
    "ACCENT_SOFT": "#F4E6D2", "ACCENT_SOFT_HOVER": "#EBD8BE", "ACCENT_EDGE": "#D6BC96", "ON_ACCENT": "#FFFFFF",
    "CYAN": "#0E7490", "SUCCESS": "#15803D", "ERROR": "#B91C1C", "WARN": "#A16207", "DANGER": "#FBE4E2",
    "DANGER_HOVER": "#F6D0CD", "DANGER_BORDER": "#E2A39C", "TRACK": "#E5DBC8",
}
OCEAN = {
    "BG": "#EEF4F8", "SURFACE": "#FFFFFF", "SURFACE_HI": "#E0ECF3", "BORDER": "#CFE0EA", "BORDER_HI": "#B3CCDC",
    "TEXT": "#14242E", "MUTED": "#61788A", "ACCENT": "#0284C7", "ACCENT_HOVER": "#0369A1", "ACCENT_LIGHT": "#0369A1",
    "ACCENT_SOFT": "#DCEEF9", "ACCENT_SOFT_HOVER": "#CBE4F5", "ACCENT_EDGE": "#A9CFE6", "ON_ACCENT": "#FFFFFF",
    "CYAN": "#0E7490", "SUCCESS": "#15803D", "ERROR": "#DC2626", "WARN": "#B45309", "DANGER": "#FDE7E9",
    "DANGER_HOVER": "#FBD3D8", "DANGER_BORDER": "#EFA3AD", "TRACK": "#D3E3EE",
}

_EXTRA_THEMES = {
    "rose": {
        "BG": "#FBF1F4", "SURFACE": "#FFFFFF", "SURFACE_HI": "#F7E3EB", "INPUT": "#FDF7F9", "BORDER": "#EAD0DB", "BORDER_HI": "#D8B0C3",
        "TEXT": "#2A1620", "MUTED": "#806473", "ACCENT": "#D6336C", "ACCENT_HOVER": "#B82558", "ACCENT_LIGHT": "#B82558",
        "ACCENT_SOFT": "#FBE0EA", "ACCENT_SOFT_HOVER": "#F6D0DF", "ACCENT_EDGE": "#E3AEC2", "ON_ACCENT": "#FFFFFF",
        "CYAN": "#0E7490", "SUCCESS": "#15803D", "ERROR": "#DC2626", "WARN": "#B45309",
        "DANGER": "#FDE7E9", "DANGER_HOVER": "#FBD3D8", "DANGER_BORDER": "#EFA3AD", "TRACK": "#E8CFDA",
    },
    "lavender": {
        "BG": "#F5F1FB", "SURFACE": "#FFFFFF", "SURFACE_HI": "#EAE0F7", "INPUT": "#FAF7FD", "BORDER": "#D9C9EE", "BORDER_HI": "#C2A9E2",
        "TEXT": "#211633", "MUTED": "#72638B", "ACCENT": "#7C4DDB", "ACCENT_HOVER": "#6637C4", "ACCENT_LIGHT": "#6637C4",
        "ACCENT_SOFT": "#EEE4FB", "ACCENT_SOFT_HOVER": "#E2D4F7", "ACCENT_EDGE": "#C9B2E8", "ON_ACCENT": "#FFFFFF",
        "CYAN": "#0E7490", "SUCCESS": "#15803D", "ERROR": "#DC2626", "WARN": "#B45309",
        "DANGER": "#FDE7E9", "DANGER_HOVER": "#FBD3D8", "DANGER_BORDER": "#EFA3AD", "TRACK": "#DCCDEB",
    },
    "mint": {
        "BG": "#EEF8F4", "SURFACE": "#FFFFFF", "SURFACE_HI": "#DDF1E9", "INPUT": "#F5FBF8", "BORDER": "#C8E2D7", "BORDER_HI": "#A7D0BF",
        "TEXT": "#12261F", "MUTED": "#5C7A6E", "ACCENT": "#0F8A66", "ACCENT_HOVER": "#0B6E51", "ACCENT_LIGHT": "#0B6E51",
        "ACCENT_SOFT": "#D9F2E8", "ACCENT_SOFT_HOVER": "#C7E9DC", "ACCENT_EDGE": "#9FD3BF", "ON_ACCENT": "#FFFFFF",
        "CYAN": "#0E7490", "SUCCESS": "#15803D", "ERROR": "#DC2626", "WARN": "#B45309",
        "DANGER": "#FDE7E9", "DANGER_HOVER": "#FBD3D8", "DANGER_BORDER": "#EFA3AD", "TRACK": "#CBE4DA",
    },
    "arctic": {
        "BG": "#EEF6FB", "SURFACE": "#FFFFFF", "SURFACE_HI": "#DDEBF4", "INPUT": "#F5FAFD", "BORDER": "#C9DDE9", "BORDER_HI": "#A9C8DA",
        "TEXT": "#13242F", "MUTED": "#5F7787", "ACCENT": "#1565C0", "ACCENT_HOVER": "#0D4F9E", "ACCENT_LIGHT": "#0D4F9E",
        "ACCENT_SOFT": "#DBEAF8", "ACCENT_SOFT_HOVER": "#C8DDF3", "ACCENT_EDGE": "#A4C6DF", "ON_ACCENT": "#FFFFFF",
        "CYAN": "#087F8C", "SUCCESS": "#15803D", "ERROR": "#DC2626", "WARN": "#B45309",
        "DANGER": "#FDE7E9", "DANGER_HOVER": "#FBD3D8", "DANGER_BORDER": "#EFA3AD", "TRACK": "#C9DDE9",
    },
    "graphite": {
        "BG": "#101114", "SURFACE": "#191B20", "SURFACE_HI": "#23262D", "INPUT": "#1D2026", "BORDER": "#333842", "BORDER_HI": "#4A515E",
        "TEXT": "#F3F5F8", "MUTED": "#9BA3AF", "ACCENT": "#9AA7BD", "ACCENT_HOVER": "#7F8DA5", "ACCENT_LIGHT": "#C4CEDD",
        "ACCENT_SOFT": "#252A33", "ACCENT_SOFT_HOVER": "#303746", "ACCENT_EDGE": "#505A6B", "ON_ACCENT": "#101217",
        "CYAN": "#7DD3FC", "SUCCESS": "#86EFAC", "ERROR": "#FCA5A5", "WARN": "#FCD34D",
        "DANGER": "#2A1618", "DANGER_HOVER": "#3A1F22", "DANGER_BORDER": "#6B3040", "TRACK": "#262B34",
    },
    "amber": {
        "BG": "#141008", "SURFACE": "#1E1810", "SURFACE_HI": "#2A2216", "INPUT": "#231C12", "BORDER": "#40331F", "BORDER_HI": "#5C482B",
        "TEXT": "#FFF7E8", "MUTED": "#B9A585", "ACCENT": "#F59E0B", "ACCENT_HOVER": "#D97706", "ACCENT_LIGHT": "#FCD34D",
        "ACCENT_SOFT": "#352710", "ACCENT_SOFT_HOVER": "#463416", "ACCENT_EDGE": "#6E5426", "ON_ACCENT": "#1A1204",
        "CYAN": "#FDBA74", "SUCCESS": "#86EFAC", "ERROR": "#FCA5A5", "WARN": "#FDE68A",
        "DANGER": "#2E1712", "DANGER_HOVER": "#3F1F18", "DANGER_BORDER": "#733A30", "TRACK": "#2C2418",
    },
    "crimson": {
        "BG": "#140A0C", "SURFACE": "#1F1014", "SURFACE_HI": "#2C171D", "INPUT": "#251318", "BORDER": "#43222B", "BORDER_HI": "#5E303C",
        "TEXT": "#FFF1F3", "MUTED": "#B8949D", "ACCENT": "#EF4444", "ACCENT_HOVER": "#DC2626", "ACCENT_LIGHT": "#FCA5A5",
        "ACCENT_SOFT": "#381419", "ACCENT_SOFT_HOVER": "#4A1B22", "ACCENT_EDGE": "#74303B", "ON_ACCENT": "#1B0709",
        "CYAN": "#FDBA74", "SUCCESS": "#86EFAC", "ERROR": "#FCA5A5", "WARN": "#FCD34D",
        "DANGER": "#30141A", "DANGER_HOVER": "#411C24", "DANGER_BORDER": "#783440", "TRACK": "#2D181E",
    },
    "nord": {
        "BG": "#0F141C", "SURFACE": "#161E2A", "SURFACE_HI": "#1F2A3A", "INPUT": "#1A2432", "BORDER": "#2E3E52", "BORDER_HI": "#435A73",
        "TEXT": "#ECF3FA", "MUTED": "#90A4BA", "ACCENT": "#88C0D0", "ACCENT_HOVER": "#6AA9BC", "ACCENT_LIGHT": "#BFE3EC",
        "ACCENT_SOFT": "#1B2C36", "ACCENT_SOFT_HOVER": "#243B48", "ACCENT_EDGE": "#416676", "ON_ACCENT": "#081217",
        "CYAN": "#8FBCBB", "SUCCESS": "#A3BE8C", "ERROR": "#E06C75", "WARN": "#EBCB8B",
        "DANGER": "#2B171C", "DANGER_HOVER": "#3B2027", "DANGER_BORDER": "#6B3440", "TRACK": "#223041",
    },
    "coffee": {
        "BG": "#120E0B", "SURFACE": "#1C1611", "SURFACE_HI": "#281F18", "INPUT": "#221A14", "BORDER": "#3E3025", "BORDER_HI": "#594535",
        "TEXT": "#FAF2E9", "MUTED": "#B7A18D", "ACCENT": "#C08457", "ACCENT_HOVER": "#A66A3F", "ACCENT_LIGHT": "#E3B38A",
        "ACCENT_SOFT": "#31231A", "ACCENT_SOFT_HOVER": "#423020", "ACCENT_EDGE": "#6A4E38", "ON_ACCENT": "#160E08",
        "CYAN": "#E0B07A", "SUCCESS": "#A7D7A0", "ERROR": "#F2A6A0", "WARN": "#EAC57A",
        "DANGER": "#2C1814", "DANGER_HOVER": "#3D201B", "DANGER_BORDER": "#703B31", "TRACK": "#2B2119",
    },
    "neon": {
        "BG": "#090812", "SURFACE": "#121026", "SURFACE_HI": "#1B1738", "INPUT": "#16132D", "BORDER": "#2D2658", "BORDER_HI": "#453A7A",
        "TEXT": "#F8F4FF", "MUTED": "#A39BC9", "ACCENT": "#FF4FD8", "ACCENT_HOVER": "#E536BE", "ACCENT_LIGHT": "#FF9AE9",
        "ACCENT_SOFT": "#2B1340", "ACCENT_SOFT_HOVER": "#3B1A57", "ACCENT_EDGE": "#6E3A8A", "ON_ACCENT": "#12061A",
        "CYAN": "#4FF0FF", "SUCCESS": "#86EFAC", "ERROR": "#FF8FA3", "WARN": "#FFE066",
        "DANGER": "#321026", "DANGER_HOVER": "#441634", "DANGER_BORDER": "#7A2A5E", "TRACK": "#201A3F",
    },
}

PALETTES = {
    "dark": DARK,
    "midnight": MIDNIGHT,
    "forest": FOREST,
    "sunset": SUNSET,
    "light": LIGHT,
    "sand": SAND,
    "ocean": OCEAN,
}
PALETTES.update(_EXTRA_THEMES)
_SOFT_HOVER = {
    "dark": "#2E2545", "midnight": "#1A3550", "forest": "#173728", "sunset": "#442212",
    "light": "#E1D7FF", "sand": "#EBD8BE", "ocean": "#CBE4F5",
}
for _key, _val in _SOFT_HOVER.items():
    PALETTES[_key]["ACCENT_SOFT_HOVER"] = _val

THEME_ORDER = ["dark", "midnight", "forest", "sunset", "light", "sand", "ocean", "rose", "lavender", "mint", "arctic", "graphite", "amber", "crimson", "nord", "coffee", "neon"]
THEME_NAMES = {
    "dark": "Aurora", "midnight": "Midnight", "forest": "Forest", "sunset": "Sunset",
    "light": "Day", "sand": "Sand", "ocean": "Ocean",
    "rose": "Rose Quartz", "lavender": "Lavender", "mint": "Mint", "arctic": "Arctic",
    "graphite": "Graphite", "amber": "Amber", "crimson": "Crimson", "nord": "Nord",
    "coffee": "Coffee", "neon": "Neon",
}
THEME_BASE = {
    "dark": "dark", "midnight": "dark", "forest": "dark", "sunset": "dark",
    "light": "light", "sand": "light", "ocean": "light",
    "rose": "light", "lavender": "light", "mint": "light", "arctic": "light",
    "graphite": "dark", "amber": "dark", "crimson": "dark", "nord": "dark",
    "coffee": "dark", "neon": "dark",
}
SANS = "Segoe UI"
MONO = "Consolas"


def palette(mode):
    return PALETTES.get(mode, DARK)


def base_mode(theme_id):
    return THEME_BASE.get(theme_id, "dark")


def theme_name(theme_id):
    return THEME_NAMES.get(theme_id, "Aurora")


def font(size, weight="normal", mono=False):
    return ctk.CTkFont(family=MONO if mono else SANS, size=size, weight=weight)


def _rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _mix(first, second, t):
    return tuple(int(first[i] + (second[i] - first[i]) * t) for i in range(3))


def _scale(color, factor):
    return tuple(max(0, min(255, int(c * factor))) for c in color)


def make_background(width, height, mode="dark"):
    p = palette(mode)
    bg = _rgb(p["BG"])
    accent = _rgb(p["ACCENT"])
    second = _rgb(p["CYAN"])
    surface = _rgb(p["SURFACE_HI"])
    base = Image.new("RGB", (width, height), bg)
    if base_mode(mode) == "light":
        glow = Image.new("RGB", (width, height), bg)
        draw = ImageDraw.Draw(glow)
        blobs = [
            (-70, -90, 380, _mix(bg, accent, 0.22)),
            (width * 0.88, height * 0.05, 300, _mix(bg, second, 0.18)),
            (width * 0.55, height * 1.08, 430, _mix(bg, _mix(accent, surface, 0.5), 0.30)),
            (width * 0.08, height * 0.8, 240, _mix(bg, second, 0.12)),
        ]
        for cx, cy, radius, color in blobs:
            draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=color)
        glow = glow.filter(ImageFilter.GaussianBlur(120))
        image = Image.blend(base, glow, 0.85)
    else:
        glow = Image.new("RGB", (width, height), (0, 0, 0))
        draw = ImageDraw.Draw(glow)
        blobs = [
            (-70, -90, 380, _scale(accent, 0.50)),
            (width * 0.88, height * 0.05, 300, _scale(second, 0.40)),
            (width * 0.55, height * 1.08, 430, _scale(_mix(accent, surface, 0.35), 0.55)),
            (width * 0.08, height * 0.8, 240, _scale(second, 0.30)),
        ]
        for cx, cy, radius, color in blobs:
            draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=color)
        glow = glow.filter(ImageFilter.GaussianBlur(120))
        image = ImageChops.add(base, glow)
    return ctk.CTkImage(light_image=image, dark_image=image, size=(width, height))


def enable_dark_titlebar(window, dark=True):
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        value = ctypes.c_int(1 if dark else 0)
        for attribute in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value)) == 0:
                break
        corner = ctypes.c_int(2)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))
    except Exception:
        pass


def lerp_color(first, second, t):
    a = [int(first[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(second[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def load_icon_image(path, size=64):
    try:
        image = Image.open(path)
        return ctk.CTkImage(light_image=image, dark_image=image, size=(size, size))
    except Exception:
        return None


def center_window(window, width, height):
    x = max((window.winfo_screenwidth() - width) // 2, 0)
    y = max((window.winfo_screenheight() - height) // 3, 0)
    window.geometry(f"{width}x{height}+{x}+{y}")


def make_pill(parent, text, p):
    pill = ctk.CTkFrame(parent, fg_color=p["SURFACE_HI"], border_width=1, border_color=p["BORDER"], corner_radius=999)
    dot = ctk.CTkFrame(pill, width=8, height=8, corner_radius=4, fg_color=p["ACCENT"])
    dot.pack(side="left", padx=(14, 8), pady=9)
    dot.pack_propagate(False)
    ctk.CTkLabel(pill, text=text, font=font(11, mono=True), text_color=p["MUTED"]).pack(side="left", padx=(0, 14))
    return pill


def build_steps(parent, steps, current, p):
    wrap = ctk.CTkFrame(parent, fg_color="transparent")
    for index, label in enumerate(steps):
        row = ctk.CTkFrame(wrap, fg_color="transparent")
        row.pack(fill="x", pady=5)
        if index < current:
            circle_fg, circle_border, mark, text_color, weight = p["ACCENT_SOFT"], p["ACCENT_EDGE"], "✓", p["ACCENT_LIGHT"], "normal"
        elif index == current:
            circle_fg, circle_border, mark, text_color, weight = p["ACCENT"], p["ACCENT"], str(index + 1), p["TEXT"], "bold"
        else:
            circle_fg, circle_border, mark, text_color, weight = p["SURFACE_HI"], p["BORDER"], str(index + 1), p["MUTED"], "normal"
        circle = ctk.CTkFrame(row, width=28, height=28, corner_radius=14, fg_color=circle_fg, border_width=1, border_color=circle_border)
        circle.pack(side="left")
        circle.pack_propagate(False)
        mark_color = p["ON_ACCENT"] if index == current else text_color
        ctk.CTkLabel(circle, text=mark, font=font(12, "bold"), text_color=mark_color).place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(row, text=label, font=font(13, weight), text_color=text_color, anchor="w").pack(side="left", padx=(12, 0))
    return wrap


class Dropdown(ctk.CTkFrame):
    """Компактный выпадающий список в стиле установщика (замена CTkComboBox)."""

    def __init__(self, parent, values, value="", command=None, width=150, height=32, p=None, radius=10, placeholder="Search"):
        p = p or DARK
        super().__init__(
            parent, fg_color=p["SURFACE_HI"], border_width=1, border_color=p["BORDER"],
            corner_radius=radius, width=width, height=height, cursor="hand2",
        )
        self._p = p
        self._values = list(values)
        self._value = value
        self._command = command
        self._enabled = True
        self._popup = None
        self._placeholder = placeholder
        self.pack_propagate(False)
        self._label = ctk.CTkLabel(self, text=value, anchor="w", text_color=p["TEXT"], font=font(12))
        self._label.pack(side="left", fill="x", expand=True, padx=(10, 2))
        self._arrow = ctk.CTkLabel(self, text="▾", text_color=p["MUTED"], font=font(11))
        self._arrow.pack(side="right", padx=(0, 8))
        for widget in (self, self._label, self._arrow):
            widget.bind("<Button-1>", self._toggle)
            widget.bind("<Enter>", lambda _e: self.configure(border_color=p["BORDER_HI"]) if self._enabled else None)
            widget.bind("<Leave>", lambda _e: self.configure(border_color=p["BORDER"]) if self._enabled else None)

    def set(self, value):
        self._value = value
        self._label.configure(text=value)

    def set_enabled(self, enabled):
        self._enabled = enabled
        color = self._p["TEXT"] if enabled else self._p["MUTED"]
        self._label.configure(text_color=color)
        self._arrow.configure(text_color=self._p["MUTED"] if enabled else self._p["BORDER"])
        if not enabled:
            self._close()

    def _close(self):
        popup = self._popup
        self._popup = None
        if popup is not None:
            try:
                popup.destroy()
            except Exception:
                pass

    def _toggle(self, _event=None):
        if not self._enabled:
            return
        if self._popup is not None:
            self._close()
            return
        p = self._p
        root = self.winfo_toplevel()
        popup = tk.Toplevel(root)
        popup.overrideredirect(True)
        popup.configure(bg=p["BORDER"])
        try:
            popup.attributes("-topmost", True)
        except Exception:
            pass
        w = max(self.winfo_width(), 170)
        row_h = 36
        visible = min(max(len(self._values), 1), 8)
        searchable = len(self._values) > 12
        h = visible * row_h + 12 + (44 if searchable else 0)
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height() + 4
        if y + h > self.winfo_screenheight() - 40:
            y = self.winfo_rooty() - h - 4
        popup.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")
        inner = ctk.CTkFrame(popup, fg_color=p["SURFACE_HI"], corner_radius=0)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        search_var = None
        entry = None
        if searchable:
            search_var = tk.StringVar(master=popup)
            entry = ctk.CTkEntry(
                inner, textvariable=search_var, placeholder_text=self._placeholder, height=30,
                corner_radius=8, fg_color=p["SURFACE"], border_width=1, border_color=p["BORDER"],
                text_color=p["TEXT"], placeholder_text_color=p["MUTED"], font=font(12),
            )
            entry.pack(fill="x", padx=6, pady=(6, 2))
            entry.bind("<Escape>", lambda _e: self._close())
        sf = ctk.CTkScrollableFrame(
            inner, fg_color=p["SURFACE_HI"], corner_radius=0,
            scrollbar_fg_color=p["SURFACE_HI"], scrollbar_button_color=p["BORDER"],
            scrollbar_button_hover_color=p["BORDER_HI"],
        )
        sf.pack(fill="both", expand=True, padx=2, pady=2)
        rows = []
        for item in self._values:
            selected = item == self._value
            button = ctk.CTkButton(
                sf, text=item, anchor="w", height=32, corner_radius=8,
                fg_color=p["ACCENT_SOFT"] if selected else "transparent",
                hover_color=p["ACCENT_SOFT_HOVER"] if selected else p["ACCENT_SOFT"],
                text_color=p["ACCENT_LIGHT"] if selected else p["TEXT"],
                font=font(12), command=lambda v=item: self._pick(v),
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
        popup.bind("<Escape>", lambda _e: self._close())
        popup.bind("<ButtonPress-1>", self._outside_click)
        self._popup = popup
        popup.update_idletasks()
        try:
            popup.focus_force()
            if entry is not None:
                entry.focus_set()
        except Exception:
            pass

    def _outside_click(self, event):
        popup = self._popup
        if popup is None:
            return
        try:
            px, py = popup.winfo_rootx(), popup.winfo_rooty()
            pw, ph = popup.winfo_width(), popup.winfo_height()
            if not (px <= event.x_root <= px + pw and py <= event.y_root <= py + ph):
                self._close()
        except Exception:
            pass

    def _pick(self, value):
        self._close()
        self._value = value
        self._label.configure(text=value)
        if self._command is not None:
            self._command(value)


class GradientProgress(tk.Canvas):
    def __init__(self, parent, width=480, height=14, p=None):
        self._p = p or DARK
        super().__init__(parent, width=width, height=height, bg=self._p["BG"], highlightthickness=0, bd=0)
        self._bw, self._bh = width, height
        self._value = 0.0
        self._draw()

    def set(self, value):
        value = max(0.0, min(1.0, value))
        if abs(value - self._value) > 0.0005:
            self._value = value
            self._draw()

    def _draw(self):
        self.delete("all")
        pad = self._bh / 2
        self.create_line(pad, self._bh / 2, self._bw - pad, self._bh / 2, width=self._bh, capstyle="round", fill=self._p["TRACK"])
        if self._value <= 0.002:
            return
        start = pad
        end = pad + (self._bw - 2 * pad) * self._value
        steps = max(2, int(end - start))
        for i in range(steps):
            t = i / max(steps - 1, 1)
            if t < 0.75:
                color = lerp_color(self._p["ACCENT"], self._p["CYAN"], t / 0.75)
            else:
                color = lerp_color(self._p["CYAN"], self._p["ACCENT_LIGHT"], (t - 0.75) / 0.25)
            x = start + (end - start) * t
            self.create_line(x, self._bh / 2, x + (end - start) / steps + 1, self._bh / 2, width=self._bh, fill=color)
        self.create_oval(start - pad, 0, start + pad, self._bh, outline="", fill=self._p["ACCENT"])
        self.create_oval(end - pad, 0, end + pad, self._bh, outline="", fill=self._p["ACCENT_LIGHT"])

