import os
import sys

IS_WINDOWS = os.name == "nt"
IS_LINUX = sys.platform.startswith("linux")

APP_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES_DIR = getattr(sys, "_MEIPASS", APP_DIR)

if IS_LINUX:
    _xdg = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    BASE = os.environ.get("MULTIPASS_HOME") or os.path.join(_xdg, "Critica", "MultiPass")
else:
    BASE = APP_DIR

DATA = os.path.join(BASE, "data")
BACKUPS = os.path.join(BASE, "backups")
VAULT_FILE = os.path.join(DATA, "multipass.dat")
LEGACY_FILE = os.path.join(DATA, "multipass.txt")
NAME_FILE = os.path.join(DATA, "name.txt")
BACKUP_FILE = os.path.join(BACKUPS, "multipass.bak")
ICON_PATH = os.path.join(RES_DIR, "assets", "icon.ico")
ICON_PNG_PATH = os.path.join(RES_DIR, "assets", "icon.png")

os.makedirs(DATA, exist_ok=True)
os.makedirs(BACKUPS, exist_ok=True)
