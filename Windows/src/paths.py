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

os.makedirs(DATA, exist_ok=True)
os.makedirs(BACKUPS, exist_ok=True)
