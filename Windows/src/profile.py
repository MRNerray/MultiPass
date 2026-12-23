from paths import NAME_FILE


def load_user_name():
    try:
        with open(NAME_FILE, encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return ""


def save_user_name(name):
    with open(NAME_FILE, "w", encoding="utf-8") as f:
        f.write(name)
