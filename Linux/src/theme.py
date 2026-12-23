import os
import sys

import customtkinter as ctk
from PIL import Image, ImageChops, ImageDraw, ImageFilter

DARK = {
    "BG": "#0D0B18",
    "SURFACE": "#151326",
    "SURFACE_HI": "#1F1B36",
    "INPUT": "#1B1830",
    "BORDER": "#3A335C",
    "BORDER_HI": "#5E50A0",
    "TEXT": "#F7F5FF",
    "MUTED": "#A7A0C4",
    "ACCENT": "#B49CFF",
    "ACCENT_HOVER": "#9B7CF8",
    "ACCENT_LIGHT": "#D7CBFF",
    "ACCENT_SOFT": "#2A2248",
    "ACCENT_SOFT_HOVER": "#372D5E",
    "ACCENT_EDGE": "#6554A8",
    "ON_ACCENT": "#100C1E",
    "CYAN": "#8BE9FD",
    "SUCCESS": "#8EF0B0",
    "ERROR": "#FF9B9B",
    "WARN": "#FFE08A",
    "DANGER_BG": "#321A24",
    "DANGER_HOVER": "#42212E",
    "DANGER_BORDER": "#7A3A52",
    "TRACK": "#2A2447",
}

MIDNIGHT = {
    "BG": "#070B14",
    "SURFACE": "#0F1726",
    "SURFACE_HI": "#172338",
    "INPUT": "#111B2E",
    "BORDER": "#1F314D",
    "BORDER_HI": "#2C4468",
    "TEXT": "#F2F6FF",
    "MUTED": "#8A9BB8",
    "ACCENT": "#38BDF8",
    "ACCENT_HOVER": "#0EA5E9",
    "ACCENT_LIGHT": "#7DD3FC",
    "ACCENT_SOFT": "#12283C",
    "ACCENT_SOFT_HOVER": "#1A3550",
    "ACCENT_EDGE": "#2B5678",
    "ON_ACCENT": "#05121E",
    "CYAN": "#A5F3FC",
    "SUCCESS": "#86EFAC",
    "ERROR": "#FCA5A5",
    "WARN": "#FCD34D",
    "DANGER_BG": "#2A1618",
    "DANGER_HOVER": "#3A1F22",
    "DANGER_BORDER": "#6B3040",
    "TRACK": "#1B2B42",
}

FOREST = {
    "BG": "#08100C",
    "SURFACE": "#0F1A14",
    "SURFACE_HI": "#16261E",
    "INPUT": "#121F18",
    "BORDER": "#22382C",
    "BORDER_HI": "#314E3E",
    "TEXT": "#F0FBF4",
    "MUTED": "#8FAE9B",
    "ACCENT": "#34D399",
    "ACCENT_HOVER": "#10B981",
    "ACCENT_LIGHT": "#6EE7B7",
    "ACCENT_SOFT": "#10291F",
    "ACCENT_SOFT_HOVER": "#173728",
    "ACCENT_EDGE": "#2B5E48",
    "ON_ACCENT": "#04140C",
    "CYAN": "#67E8F9",
    "SUCCESS": "#A7F3D0",
    "ERROR": "#FCA5A5",
    "WARN": "#FDE68A",
    "DANGER_BG": "#2A1717",
    "DANGER_HOVER": "#3A1F1F",
    "DANGER_BORDER": "#6B3040",
    "TRACK": "#1B3025",
}

SUNSET = {
    "BG": "#120B0B",
    "SURFACE": "#1C1212",
    "SURFACE_HI": "#281A19",
    "INPUT": "#211615",
    "BORDER": "#3A2725",
    "BORDER_HI": "#543935",
    "TEXT": "#FFF5F1",
    "MUTED": "#B79C94",
    "ACCENT": "#FB923C",
    "ACCENT_HOVER": "#F97316",
    "ACCENT_LIGHT": "#FDBA74",
    "ACCENT_SOFT": "#33190E",
    "ACCENT_SOFT_HOVER": "#442212",
    "ACCENT_EDGE": "#6E3A22",
    "ON_ACCENT": "#1A0D05",
    "CYAN": "#FDE68A",
    "SUCCESS": "#86EFAC",
    "ERROR": "#FCA5A5",
    "WARN": "#FCD34D",
    "DANGER_BG": "#2E1414",
    "DANGER_HOVER": "#3F1C1C",
    "DANGER_BORDER": "#73343A",
    "TRACK": "#33201E",
}

LIGHT = {
    "BG": "#F4F2FB",
    "SURFACE": "#FFFFFF",
    "SURFACE_HI": "#ECE8F7",
    "INPUT": "#F7F5FD",
    "BORDER": "#DDD6EE",
    "BORDER_HI": "#C4B9E0",
    "TEXT": "#1C1830",
    "MUTED": "#6E6686",
    "ACCENT": "#6D4FD6",
    "ACCENT_HOVER": "#5B3FC2",
    "ACCENT_LIGHT": "#5A3DC0",
    "ACCENT_SOFT": "#EEE7FF",
    "ACCENT_SOFT_HOVER": "#E1D7FF",
    "ACCENT_EDGE": "#C9BCEF",
    "ON_ACCENT": "#FFFFFF",
    "CYAN": "#0E8FC7",
    "SUCCESS": "#15803D",
    "ERROR": "#DC2626",
    "WARN": "#B45309",
    "DANGER_BG": "#FDE7E9",
    "DANGER_HOVER": "#FBD3D8",
    "DANGER_BORDER": "#EFA3AD",
    "TRACK": "#DDD6EE",
}

SAND = {
    "BG": "#F7F3EC",
    "SURFACE": "#FFFFFF",
    "SURFACE_HI": "#EFE7DA",
    "INPUT": "#FBF8F2",
    "BORDER": "#E0D6C4",
    "BORDER_HI": "#CBBDA4",
    "TEXT": "#241E16",
    "MUTED": "#7A6E5E",
    "ACCENT": "#B45309",
    "ACCENT_HOVER": "#92400E",
    "ACCENT_LIGHT": "#92400E",
    "ACCENT_SOFT": "#F4E6D2",
    "ACCENT_SOFT_HOVER": "#EBD8BE",
    "ACCENT_EDGE": "#D6BC96",
    "ON_ACCENT": "#FFFFFF",
    "CYAN": "#0E7490",
    "SUCCESS": "#15803D",
    "ERROR": "#B91C1C",
    "WARN": "#A16207",
    "DANGER_BG": "#FBE4E2",
    "DANGER_HOVER": "#F6D0CD",
    "DANGER_BORDER": "#E2A39C",
    "TRACK": "#E5DBC8",
}

OCEAN = {
    "BG": "#EEF4F8",
    "SURFACE": "#FFFFFF",
    "SURFACE_HI": "#E0ECF3",
    "INPUT": "#F4F9FC",
    "BORDER": "#CFE0EA",
    "BORDER_HI": "#B3CCDC",
    "TEXT": "#14242E",
    "MUTED": "#61788A",
    "ACCENT": "#0284C7",
    "ACCENT_HOVER": "#0369A1",
    "ACCENT_LIGHT": "#0369A1",
    "ACCENT_SOFT": "#DCEEF9",
    "ACCENT_SOFT_HOVER": "#CBE4F5",
    "ACCENT_EDGE": "#A9CFE6",
    "ON_ACCENT": "#FFFFFF",
    "CYAN": "#0E7490",
    "SUCCESS": "#15803D",
    "ERROR": "#DC2626",
    "WARN": "#B45309",
    "DANGER_BG": "#FDE7E9",
    "DANGER_HOVER": "#FBD3D8",
    "DANGER_BORDER": "#EFA3AD",
    "TRACK": "#D3E3EE",
}

LINUX = {
    "BG": "#181818",
    "SURFACE": "#242424",
    "SURFACE_HI": "#303030",
    "INPUT": "#2A2A2A",
    "BORDER": "#3D3D3D",
    "BORDER_HI": "#585858",
    "TEXT": "#FFFFFF",
    "MUTED": "#A8A8A8",
    "ACCENT": "#E95420",
    "ACCENT_HOVER": "#C3411A",
    "ACCENT_LIGHT": "#FF8A5C",
    "ACCENT_SOFT": "#3B2218",
    "ACCENT_SOFT_HOVER": "#4B2B1E",
    "ACCENT_EDGE": "#7A3B24",
    "ON_ACCENT": "#FFFFFF",
    "CYAN": "#33C3F0",
    "SUCCESS": "#8AE234",
    "ERROR": "#FF6B6B",
    "WARN": "#F9C440",
    "DANGER_BG": "#3A1F1F",
    "DANGER_HOVER": "#4D2727",
    "DANGER_BORDER": "#7A3535",
    "TRACK": "#333333",
}

PALETTES = {
    "linux": LINUX,
    "dark": DARK,
    "midnight": MIDNIGHT,
    "forest": FOREST,
    "sunset": SUNSET,
    "light": LIGHT,
    "sand": SAND,
    "ocean": OCEAN,
}
THEME_ORDER = ["linux", "dark", "midnight", "forest", "sunset", "light", "sand", "ocean"]
THEME_NAMES = {
    "linux": "Linux",
    "dark": "Liquid Glass",
    "midnight": "Midnight",
    "forest": "Forest",
    "sunset": "Sunset",
    "light": "Day",
    "sand": "Sand",
    "ocean": "Ocean",
}
THEME_BASE = {
    "linux": "dark",
    "dark": "dark", "midnight": "dark", "forest": "dark", "sunset": "dark",
    "light": "light", "sand": "light", "ocean": "light",
}
if sys.platform.startswith("linux"):
    SANS = "DejaVu Sans"
    MONO = "DejaVu Sans Mono"
else:
    SANS = "Segoe UI"
    MONO = "Consolas"
AVATAR_COLORS = ["#7C5CE0", "#0EA5E9", "#EC4899", "#F59E0B", "#10B981", "#6366F1", "#F43F5E", "#14B8A6"]


def palette(mode):
    return PALETTES.get(mode, DARK)


def base_mode(theme_id):
    return THEME_BASE.get(theme_id, "dark")


def theme_name(theme_id):
    return THEME_NAMES.get(theme_id, "Aurora")


def make_font(size, weight="normal", mono=False):
    return ctk.CTkFont(family=MONO if mono else SANS, size=size, weight=weight)


def lerp_color(first, second, t):
    a = [int(first[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(second[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def make_background(width, height, mode="dark"):
    width = max(int(width), 64)
    height = max(int(height), 64)
    if mode == "light":
        base_color = (244, 242, 251)
        base = Image.new("RGB", (width, height), base_color)
        glow = Image.new("RGB", (width, height), base_color)
        draw = ImageDraw.Draw(glow)
        blobs = [
            (-120, -140, 520, (206, 192, 255)),
            (width * 0.92, height * 0.02, 420, (188, 216, 255)),
            (width * 0.58, height * 1.08, 560, (250, 205, 238)),
            (width * 0.05, height * 0.78, 340, (208, 236, 252)),
        ]
        for cx, cy, radius, color in blobs:
            draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=color)
        glow = glow.filter(ImageFilter.GaussianBlur(150))
        image = Image.blend(base, glow, 0.85)
    else:
        base = Image.new("RGB", (width, height), (10, 10, 15))
        glow = Image.new("RGB", (width, height), (0, 0, 0))
        draw = ImageDraw.Draw(glow)
        blobs = [
            (-120, -140, 520, (84, 48, 168)),
            (width * 0.92, height * 0.02, 420, (38, 60, 138)),
            (width * 0.58, height * 1.08, 560, (78, 32, 116)),
            (width * 0.05, height * 0.78, 340, (28, 66, 118)),
        ]
        for cx, cy, radius, color in blobs:
            draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=color)
        glow = glow.filter(ImageFilter.GaussianBlur(150))
        image = ImageChops.add(base, glow)
    return ctk.CTkImage(light_image=image, dark_image=image, size=(width, height))


def load_icon_image(path, size):
    try:
        image = Image.open(path)
        return ctk.CTkImage(light_image=image, dark_image=image, size=(size, size))
    except Exception:
        return None
