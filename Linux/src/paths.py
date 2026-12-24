import os
import sys

BASE = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
BACKUPS = os.path.join(BASE, "backups")
VAULT_FILE = os.path.join(DATA, "multipass.dat")
LEGACY_FILE = os.path.join(DATA, "multipass.txt")
NAME_FILE = os.path.join(DATA, "name.txt")
BACKUP_FILE = os.path.join(BACKUPS, "multipass.bak")
RES_DIR = getattr(sys, "_MEIPASS", BASE)
ICON_PATH = os.path.join(RES_DIR, "assets", "icon.ico")


def restrict_permissions(path, mode=0o600):
    """На POSIX выставляет права 600 на файл (на Windows — no-op)."""
    if os.name == "nt":
        return
    try:
        os.chmod(path, mode)
    except OSError:
        pass


def restrict_dir(path):
    if os.name == "nt":
        return
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass


os.makedirs(DATA, exist_ok=True)
os.makedirs(BACKUPS, exist_ok=True)
restrict_dir(DATA)
restrict_dir(BACKUPS)
