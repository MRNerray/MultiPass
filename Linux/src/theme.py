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

ROSE = {
    "BG": "#FBF1F4",
    "SURFACE": "#FFFFFF",
    "SURFACE_HI": "#F7E3EB",
    "INPUT": "#FDF7F9",
    "BORDER": "#EAD0DB",
    "BORDER_HI": "#D8B0C3",
    "TEXT": "#2A1620",
    "MUTED": "#806473",
    "ACCENT": "#D6336C",
    "ACCENT_HOVER": "#B82558",
    "ACCENT_LIGHT": "#B82558",
    "ACCENT_SOFT": "#FBE0EA",
    "ACCENT_SOFT_HOVER": "#F6D0DF",
    "ACCENT_EDGE": "#E3AEC2",
    "ON_ACCENT": "#FFFFFF",
    "CYAN": "#0E7490",
    "SUCCESS": "#15803D",
    "ERROR": "#DC2626",
    "WARN": "#B45309",
    "DANGER_BG": "#FDE7E9",
    "DANGER_HOVER": "#FBD3D8",
    "DANGER_BORDER": "#EFA3AD",
    "TRACK": "#E8CFDA",
}

LAVENDER = {
    "BG": "#F5F1FB",
    "SURFACE": "#FFFFFF",
    "SURFACE_HI": "#EAE0F7",
    "INPUT": "#FAF7FD",
    "BORDER": "#D9C9EE",
    "BORDER_HI": "#C2A9E2",
    "TEXT": "#211633",
    "MUTED": "#72638B",
    "ACCENT": "#7C4DDB",
    "ACCENT_HOVER": "#6637C4",
    "ACCENT_LIGHT": "#6637C4",
    "ACCENT_SOFT": "#EEE4FB",
    "ACCENT_SOFT_HOVER": "#E2D4F7",
    "ACCENT_EDGE": "#C9B2E8",
    "ON_ACCENT": "#FFFFFF",
    "CYAN": "#0E7490",
    "SUCCESS": "#15803D",
    "ERROR": "#DC2626",
    "WARN": "#B45309",
    "DANGER_BG": "#FDE7E9",
    "DANGER_HOVER": "#FBD3D8",
    "DANGER_BORDER": "#EFA3AD",
    "TRACK": "#DCCDEB",
}

MINT = {
    "BG": "#EEF8F4",
    "SURFACE": "#FFFFFF",
    "SURFACE_HI": "#DDF1E9",
    "INPUT": "#F5FBF8",
    "BORDER": "#C8E2D7",
    "BORDER_HI": "#A7D0BF",
    "TEXT": "#12261F",
    "MUTED": "#5C7A6E",
    "ACCENT": "#0F8A66",
    "ACCENT_HOVER": "#0B6E51",
    "ACCENT_LIGHT": "#0B6E51",
    "ACCENT_SOFT": "#D9F2E8",
    "ACCENT_SOFT_HOVER": "#C7E9DC",
    "ACCENT_EDGE": "#9FD3BF",
    "ON_ACCENT": "#FFFFFF",
    "CYAN": "#0E7490",
    "SUCCESS": "#15803D",
    "ERROR": "#DC2626",
    "WARN": "#B45309",
    "DANGER_BG": "#FDE7E9",
    "DANGER_HOVER": "#FBD3D8",
    "DANGER_BORDER": "#EFA3AD",
    "TRACK": "#CBE4DA",
}

ARCTIC = {
    "BG": "#EEF6FB",
    "SURFACE": "#FFFFFF",
    "SURFACE_HI": "#DDEBF4",
    "INPUT": "#F5FAFD",
    "BORDER": "#C9DDE9",
    "BORDER_HI": "#A9C8DA",
    "TEXT": "#13242F",
    "MUTED": "#5F7787",
    "ACCENT": "#1565C0",
    "ACCENT_HOVER": "#0D4F9E",
    "ACCENT_LIGHT": "#0D4F9E",
    "ACCENT_SOFT": "#DBEAF8",
    "ACCENT_SOFT_HOVER": "#C8DDF3",
    "ACCENT_EDGE": "#A4C6DF",
    "ON_ACCENT": "#FFFFFF",
    "CYAN": "#087F8C",
    "SUCCESS": "#15803D",
    "ERROR": "#DC2626",
    "WARN": "#B45309",
    "DANGER_BG": "#FDE7E9",
    "DANGER_HOVER": "#FBD3D8",
    "DANGER_BORDER": "#EFA3AD",
    "TRACK": "#C9DDE9",
}

GRAPHITE = {
    "BG": "#101114",
    "SURFACE": "#191B20",
    "SURFACE_HI": "#23262D",
    "INPUT": "#1D2026",
    "BORDER": "#333842",
    "BORDER_HI": "#4A515E",
    "TEXT": "#F3F5F8",
    "MUTED": "#9BA3AF",
    "ACCENT": "#9AA7BD",
    "ACCENT_HOVER": "#7F8DA5",
    "ACCENT_LIGHT": "#C4CEDD",
    "ACCENT_SOFT": "#252A33",
    "ACCENT_SOFT_HOVER": "#303746",
    "ACCENT_EDGE": "#505A6B",
    "ON_ACCENT": "#101217",
    "CYAN": "#7DD3FC",
    "SUCCESS": "#86EFAC",
    "ERROR": "#FCA5A5",
    "WARN": "#FCD34D",
    "DANGER_BG": "#2A1618",
    "DANGER_HOVER": "#3A1F22",
    "DANGER_BORDER": "#6B3040",
    "TRACK": "#262B34",
}

AMBER = {
    "BG": "#141008",
    "SURFACE": "#1E1810",
    "SURFACE_HI": "#2A2216",
    "INPUT": "#231C12",
    "BORDER": "#40331F",
    "BORDER_HI": "#5C482B",
    "TEXT": "#FFF7E8",
    "MUTED": "#B9A585",
    "ACCENT": "#F59E0B",
    "ACCENT_HOVER": "#D97706",
    "ACCENT_LIGHT": "#FCD34D",
    "ACCENT_SOFT": "#352710",
    "ACCENT_SOFT_HOVER": "#463416",
    "ACCENT_EDGE": "#6E5426",
    "ON_ACCENT": "#1A1204",
    "CYAN": "#FDBA74",
    "SUCCESS": "#86EFAC",
    "ERROR": "#FCA5A5",
    "WARN": "#FDE68A",
    "DANGER_BG": "#2E1712",
    "DANGER_HOVER": "#3F1F18",
    "DANGER_BORDER": "#733A30",
    "TRACK": "#2C2418",
}

CRIMSON = {
    "BG": "#140A0C",
    "SURFACE": "#1F1014",
    "SURFACE_HI": "#2C171D",
    "INPUT": "#251318",
    "BORDER": "#43222B",
    "BORDER_HI": "#5E303C",
    "TEXT": "#FFF1F3",
    "MUTED": "#B8949D",
    "ACCENT": "#EF4444",
    "ACCENT_HOVER": "#DC2626",
    "ACCENT_LIGHT": "#FCA5A5",
    "ACCENT_SOFT": "#381419",
    "ACCENT_SOFT_HOVER": "#4A1B22",
    "ACCENT_EDGE": "#74303B",
    "ON_ACCENT": "#1B0709",
    "CYAN": "#FDBA74",
    "SUCCESS": "#86EFAC",
    "ERROR": "#FCA5A5",
    "WARN": "#FCD34D",
    "DANGER_BG": "#30141A",
    "DANGER_HOVER": "#411C24",
    "DANGER_BORDER": "#783440",
    "TRACK": "#2D181E",
}

NORD = {
    "BG": "#0F141C",
    "SURFACE": "#161E2A",
    "SURFACE_HI": "#1F2A3A",
    "INPUT": "#1A2432",
    "BORDER": "#2E3E52",
    "BORDER_HI": "#435A73",
    "TEXT": "#ECF3FA",
    "MUTED": "#90A4BA",
    "ACCENT": "#88C0D0",
    "ACCENT_HOVER": "#6AA9BC",
    "ACCENT_LIGHT": "#BFE3EC",
    "ACCENT_SOFT": "#1B2C36",
    "ACCENT_SOFT_HOVER": "#243B48",
    "ACCENT_EDGE": "#416676",
    "ON_ACCENT": "#081217",
    "CYAN": "#8FBCBB",
    "SUCCESS": "#A3BE8C",
    "ERROR": "#E06C75",
    "WARN": "#EBCB8B",
    "DANGER_BG": "#2B171C",
    "DANGER_HOVER": "#3B2027",
    "DANGER_BORDER": "#6B3440",
    "TRACK": "#223041",
}

COFFEE = {
    "BG": "#120E0B",
    "SURFACE": "#1C1611",
    "SURFACE_HI": "#281F18",
    "INPUT": "#221A14",
    "BORDER": "#3E3025",
    "BORDER_HI": "#594535",
    "TEXT": "#FAF2E9",
    "MUTED": "#B7A18D",
    "ACCENT": "#C08457",
    "ACCENT_HOVER": "#A66A3F",
    "ACCENT_LIGHT": "#E3B38A",
    "ACCENT_SOFT": "#31231A",
    "ACCENT_SOFT_HOVER": "#423020",
    "ACCENT_EDGE": "#6A4E38",
    "ON_ACCENT": "#160E08",
    "CYAN": "#E0B07A",
    "SUCCESS": "#A7D7A0",
    "ERROR": "#F2A6A0",
    "WARN": "#EAC57A",
    "DANGER_BG": "#2C1814",
    "DANGER_HOVER": "#3D201B",
    "DANGER_BORDER": "#703B31",
    "TRACK": "#2B2119",
}

NEON = {
    "BG": "#090812",
    "SURFACE": "#121026",
    "SURFACE_HI": "#1B1738",
    "INPUT": "#16132D",
    "BORDER": "#2D2658",
    "BORDER_HI": "#453A7A",
    "TEXT": "#F8F4FF",
    "MUTED": "#A39BC9",
    "ACCENT": "#FF4FD8",
    "ACCENT_HOVER": "#E536BE",
    "ACCENT_LIGHT": "#FF9AE9",
    "ACCENT_SOFT": "#2B1340",
    "ACCENT_SOFT_HOVER": "#3B1A57",
    "ACCENT_EDGE": "#6E3A8A",
    "ON_ACCENT": "#12061A",
    "CYAN": "#4FF0FF",
    "SUCCESS": "#86EFAC",
    "ERROR": "#FF8FA3",
    "WARN": "#FFE066",
    "DANGER_BG": "#321026",
    "DANGER_HOVER": "#441634",
    "DANGER_BORDER": "#7A2A5E",
    "TRACK": "#201A3F",
}

PALETTES = {
    "dark": DARK,
    "midnight": MIDNIGHT,
    "forest": FOREST,
    "sunset": SUNSET,
    "light": LIGHT,
    "sand": SAND,
    "ocean": OCEAN,
    "rose": ROSE,
    "lavender": LAVENDER,
    "mint": MINT,
    "arctic": ARCTIC,
    "graphite": GRAPHITE,
    "amber": AMBER,
    "crimson": CRIMSON,
    "nord": NORD,
    "coffee": COFFEE,
    "neon": NEON,
}
THEME_ORDER = ["dark", "midnight", "forest", "sunset", "light", "sand", "ocean", "rose", "lavender", "mint", "arctic", "graphite", "amber", "crimson", "nord", "coffee", "neon"]
THEME_NAMES = {
    "dark": "Liquid Glass",
    "midnight": "Midnight",
    "forest": "Forest",
    "sunset": "Sunset",
    "light": "Day",
    "sand": "Sand",
    "ocean": "Ocean",
    "rose": "Rose Quartz",
    "lavender": "Lavender",
    "mint": "Mint",
    "arctic": "Arctic",
    "graphite": "Graphite",
    "amber": "Amber",
    "crimson": "Crimson",
    "nord": "Nord",
    "coffee": "Coffee",
    "neon": "Neon",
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
