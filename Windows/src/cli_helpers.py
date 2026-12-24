import getpass
import sys

from passwords import MIN_MASTER_LENGTH, master_password_problem
from services import SERVICES


def secret(prompt):
    return getpass.getpass(prompt) if sys.stdin.isatty() else input(prompt)


def hint_line():
    return "\nПароль при вводе скрыт — не беспокойтесь." if sys.stdin.isatty() else ""


def ask_master():
    while True:
        p = secret(f"Придумайте мастер-пароль (минимум {MIN_MASTER_LENGTH} символов, не словарный): ").strip()
        problem = master_password_problem(p)
        if not problem:
            return p
        if problem == "short":
            print(f"Мастер-пароль должен быть не короче {MIN_MASTER_LENGTH} символов.")
        else:
            print("Мастер-пароль слишком простой. Используйте длинную фразу или сочетание букв, цифр и символов.")


def choose_service(current=None):
    print("Популярные сервисы:")
    for start in range(0, len(SERVICES), 5):
        chunk = [f"{i}. {SERVICES[i - 1]}" for i in range(start + 1, min(start + 5, len(SERVICES)) + 1)]
        print("  " + "   ".join(chunk))
    hint = f" [{current}]" if current else ""
    raw = input(f"Сервис (номер или название){hint}: ").strip()
    if not raw:
        return current or ""
    return SERVICES[int(raw) - 1] if raw.isdigit() and 1 <= int(raw) <= len(SERVICES) else raw


def ask_number(entries, prompt="Номер записи: "):
    raw = input(prompt).strip()
    if raw.isdigit() and 1 <= int(raw) <= len(entries):
        return int(raw) - 1
    print("Нет такой записи.")
    return None
