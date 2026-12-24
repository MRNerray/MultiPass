import os

from paths import NAME_FILE

# Имя больше не пишется на диск открытым текстом: оно хранится только
# в зашифрованных метаданных сейфа (data/multipass.dat).
# Здесь остаётся чтение устаревшего name.txt для миграции и временное имя
# для старых экранов в пределах одного запуска.

_pending_name = ""


def load_user_name():
    """Читает устаревший name.txt (нужен только для миграции в сейф)."""
    try:
        with open(NAME_FILE, encoding="utf-8") as f:
            return f.read().strip()[:200]
    except OSError:
        return _pending_name


def save_user_name(name):
    """Устаревший API: сохраняет имя только в памяти, без записи на диск."""
    global _pending_name
    _pending_name = str(name or "").strip()[:200]
    return None


def remove_user_name():
    """Удаляет устаревший открытый name.txt и сбрасывает временное имя."""
    global _pending_name
    _pending_name = ""
    try:
        os.remove(NAME_FILE)
    except OSError:
        pass
