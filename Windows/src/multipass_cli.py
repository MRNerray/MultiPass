import os

import vault_core as vc
from cli_helpers import ask_master, ask_number, choose_service, hint_line, secret
from passwords import generate_password, strength_level
from profile import load_user_name, save_user_name

master, entries = None, []


def show_list():
    if not entries:
        print("Записей нет.")
        return
    for i, (service, login, password) in enumerate(entries, 1):
        print(f"{i}. {service} — {login}")


def save_entry(service, login, password, index=None):
    if not service:
        print("Нужно указать сервис.")
        return
    if password == master:
        print("Пароль не должен совпадать с мастер-паролем.")
        return
    record = [service, login, password]
    if index is None:
        entries.append(record)
    else:
        old = entries[index]
        entries[index] = record
    try:
        vc.save_entries(master, entries)
    except OSError as exc:
        if index is None:
            entries.pop()
        else:
            entries[index] = old
        print(f"Не удалось сохранить: {exc}")
        return
    action = "изменена" if index is not None else "добавлена"
    print(f"Запись {action}. Надёжность: {strength_level(password)}")


def add_entry():
    service = choose_service()
    login = input("Логин: ").strip()
    password = secret("Пароль (Enter — сгенерировать): ").strip()
    if not password:
        password = generate_password(16, master)
        print(f"Сгенерирован пароль: {password}")
    save_entry(service, login, password)


def show_password():
    show_list()
    if not entries:
        return
    index = ask_number(entries)
    if index is None:
        return
    service, login, password = entries[index]
    print(f"Сервис: {service}\nЛогин: {login}\nПароль: {password}\nНадёжность: {strength_level(password)}")


def edit_entry():
    show_list()
    if not entries:
        return
    index = ask_number(entries, "Номер для изменения: ")
    if index is None:
        return
    service, login, password = entries[index]
    new_service = choose_service(service)
    new_login = input(f"Логин [{login}]: ").strip() or login
    new_password = secret("Новый пароль (Enter — оставить старый): ").strip() or password
    if [new_service, new_login, new_password] == [service, login, password]:
        print("Без изменений.")
        return
    save_entry(new_service, new_login, new_password, index)


def delete_entry():
    show_list()
    if not entries:
        return
    index = ask_number(entries, "Номер для удаления: ")
    if index is None:
        return
    removed = entries.pop(index)
    try:
        vc.save_entries(master, entries)
    except OSError as exc:
        entries.insert(index, removed)
        print(f"Не удалось удалить: {exc}")
        return
    print(f"Удалено: {removed[0]}")


def find_entries():
    if not entries:
        print("Записей нет.")
        return
    query = input("Сервис или логин: ").strip().lower()
    if not query:
        print("Пустой запрос.")
        return
    found = [(i, e) for i, e in enumerate(entries, 1) if query in e[0].lower() or query in e[1].lower()]
    if not found:
        print("Ничего не найдено.")
    for i, entry in found:
        print(f"{i}. {entry[0]} — {entry[1]}")


def change_master():
    global master
    current = secret("Текущий мастер-пароль: ")
    if current != master:
        print("Текущий пароль указан неверно.")
        return
    new = ask_master()
    if new == master:
        print("Новый пароль должен отличаться от текущего.")
        return
    try:
        vc.save_entries(new, entries)
    except OSError as exc:
        print(f"Не удалось сохранить: {exc}")
        return
    master = new
    print("Мастер-пароль изменён. Хранилище перешифровано.")


def export_vault():
    default = os.path.join(vc.DATA, "multipass-export.mpvault")
    path = input(f"Файл экспорта [{default}]: ").strip().strip('"') or default
    password = secret("Пароль для экспорта (минимум 6 символов): ").strip()
    if len(password) < 6:
        print("Пароль для экспорта слишком короткий.")
        return
    try:
        vc.export_entries(path, password, entries)
    except OSError as exc:
        print(f"Не удалось экспортировать: {exc}")
        return
    print(f"Экспортировано записей: {len(entries)}.")


def import_vault():
    path = input("Файл импорта: ").strip().strip('"')
    if not path:
        print("Путь не указан.")
        return
    imported = vc.import_entries(path, secret("Пароль файла: "))
    if imported is None:
        print("Неверный пароль или повреждённый файл.")
        return
    added = [e for e in imported if e not in entries]
    if not added:
        print("Новых записей для импорта нет.")
        return
    entries.extend(added)
    try:
        vc.save_entries(master, entries)
    except OSError as exc:
        del entries[-len(added):]
        print(f"Не удалось сохранить: {exc}")
        return
    print(f"Импортировано записей: {len(added)}.")


def login():
    global master, entries
    name = load_user_name()
    if name:
        print(f"Здравствуйте, {name}!{hint_line()}")
    else:
        name = input("Как вас зовут? ").strip() or "друг"
        save_user_name(name)
        print(f"Приятно познакомиться, {name}!{hint_line()}")
    if vc.vault_exists():
        while True:
            pw = secret("Мастер-пароль: ")
            loaded = vc.load_entries(pw)
            if loaded is not None:
                master, entries = pw, loaded
                break
            print("Неверный мастер-пароль.")
    elif vc.legacy_exists() and vc.load_legacy()[0]:
        old_master, old_entries = vc.load_legacy()
        if secret("Мастер-пароль: ") != old_master:
            print("Неверный мастер-пароль.")
            raise SystemExit(1)
        entries = [list(e) for e in old_entries]
        if len(old_master) < 6:
            print("Старый мастер-пароль короче 6 символов. Придумайте новый.")
            master = ask_master()
            vc.save_entries(master, entries, cleanup_legacy=True)
            print("Мастер-пароль изменён. Данные зашифрованы.")
        else:
            master = old_master
            vc.save_entries(master, entries, cleanup_legacy=True)
            print("Данные зашифрованы.")
    else:
        master = ask_master()
        vc.save_entries(master, [], cleanup_legacy=True)
        print("Мастер-пароль сохранён.")


def menu_loop():
    while True:
        print("\nMultiPass by Critica\n1. Список  2. Показать пароль  3. Добавить  4. Удалить")
        print("5. Сгенерировать пароль  6. Проверить пароль  7. Изменить  8. Найти")
        print("9. Сменить мастер-пароль  10. Экспорт  11. Импорт  0. Выход")
        choice = input("Пункт: ").strip()
        if choice == "1":
            show_list()
        elif choice == "2":
            show_password()
        elif choice == "3":
            add_entry()
        elif choice == "4":
            delete_entry()
        elif choice == "5":
            raw = input("Длина пароля [16]: ").strip()
            length = int(raw) if raw.isdigit() and 8 <= int(raw) <= 64 else 16
            password = generate_password(length, master)
            print(f"Пароль: {password}\nНадёжность: {strength_level(password)}")
        elif choice == "6":
            password = secret("Пароль для проверки: ")
            print(f"Надёжность: {strength_level(password)}")
        elif choice == "7":
            edit_entry()
        elif choice == "8":
            find_entries()
        elif choice == "9":
            change_master()
        elif choice == "10":
            export_vault()
        elif choice == "11":
            import_vault()
        elif choice == "0":
            print("До свидания!")
            break
        else:
            print("Нет такого пункта.")


def main():
    login()
    menu_loop()


if __name__ == "__main__":
    main()
