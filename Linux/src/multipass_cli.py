import os

import audit_tool
import login_guard
import totp_tool
import vault_core as vc
from cli_helpers import ask_master, ask_number, choose_service, hint_line, secret
from passwords import MIN_MASTER_LENGTH, generate_by_options, master_password_problem, strength_level
from profile import load_user_name, remove_user_name
from settings import clean_private, load_legacy_private, load_settings, save_settings

master, entries = None, []


def show_list():
    if not entries:
        print("Записей нет.")
        return
    for i, e in enumerate(entries, 1):
        tags = ("  #" + " #".join(e.get("tags") or [])) if e.get("tags") else ""
        print(f"{i}. {e.get('service', '')} — {e.get('login', '')}{tags}")


def save_entry(service, login, password, category="other", tags=None, notes="", totp="", index=None):
    if not service:
        print("Нужно указать сервис.")
        return
    if password == master:
        print("Пароль не должен совпадать с мастер-паролем.")
        return
    if totp and totp_tool.parse_secret(totp) is None:
        print("Неверный секрет TOTP.")
        return
    tags = [t.strip() for t in (tags or []) if t.strip()]
    if index is None:
        record = vc.new_entry(service, login, password)
        record.update({"category": category, "tags": tags, "notes": notes, "totp": totp})
        entries.append(record)
        idx = len(entries) - 1
        old = None
    else:
        old = entries[index]
        record = dict(old)
        record.update({"service": service, "login": login, "password": password,
                       "category": category, "tags": tags, "notes": notes, "totp": totp})
        if old.get("password") != password:
            history = list(old.get("history") or [])
            history.append({"pwd": old.get("password", ""), "at": old.get("updated") or old.get("created")})
            record["history"] = history[-vc.MAX_HISTORY:]
        entries[index] = record
        idx = index
    try:
        vc.save_entries(master, entries)
    except OSError as exc:
        if old is None:
            entries.pop()
        else:
            entries[idx] = old
        print(f"Не удалось сохранить: {exc}")
        return
    action = "изменена" if index is not None else "добавлена"
    print(f"Запись {action}. Надёжность: {strength_level(password)}")


def add_entry():
    service = choose_service()
    login = input("Логин: ").strip()
    password = secret("Пароль (Enter — сгенерировать): ").strip()
    if not password:
        password = generate_by_options({"preset": "strong"}, master)
        print(f"Сгенерирован пароль: {password}")
    category = input("Категория [other]: ").strip() or "other"
    tags = [t.strip() for t in input("Теги через запятую: ").split(",") if t.strip()]
    notes = input("Заметки: ").strip()
    totp = secret("Секрет TOTP (Enter — пропустить): ").strip()
    save_entry(service, login, password, category, tags, notes, totp)


def edit_entry():
    show_list()
    if not entries:
        return
    index = ask_number(entries, "Номер для изменения: ")
    if index is None:
        return
    e = entries[index]
    new_service = choose_service(e.get("service", "")) or e.get("service", "")
    new_login = input(f"Логин [{e.get('login', '')}]: ").strip() or e.get("login", "")
    new_password = secret("Новый пароль (Enter — оставить старый): ").strip() or e.get("password", "")
    new_category = input(f"Категория [{e.get('category', 'other')}]: ").strip() or e.get("category", "other")
    tags_default = ", ".join(e.get("tags") or [])
    new_tags = [t.strip() for t in (input(f"Теги [{tags_default}]: ").strip() or tags_default).split(",") if t.strip()]
    new_notes = input(f"Заметки [{e.get('notes', '')}]: ").strip() or e.get("notes", "")
    new_totp = secret("Секрет TOTP (Enter — оставить): ").strip() or e.get("totp", "")
    save_entry(new_service, new_login, new_password, new_category, new_tags, new_notes, new_totp, index)


def show_password():
    show_list()
    if not entries:
        return
    index = ask_number(entries)
    if index is None:
        return
    e = entries[index]
    print(f"Сервис: {e.get('service')}\nЛогин: {e.get('login')}\nПароль: {e.get('password')}\n"
          f"Категория: {e.get('category')}\nТеги: {', '.join(e.get('tags') or [])}\n"
          f"Заметки: {e.get('notes', '')}\nНадёжность: {strength_level(e.get('password', ''))}")
    if e.get("totp"):
        info = totp_tool.generate_code(e["totp"])
        if info:
            print(f"TOTP: {info['code']} ({info['remaining']} с)")
        else:
            print("TOTP: неверный секрет")
    if e.get("attachments"):
        print("Вложения: " + ", ".join(f"{a.get('name')} ({a.get('size')} Б)" for a in e["attachments"]))
    if e.get("history"):
        print(f"История: {len(e['history'])} старых паролей")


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
    print(f"Удалено: {removed.get('service', '')}")


def find_entries():
    if not entries:
        print("Записей нет.")
        return
    query = input("Сервис, логин или тег: ").strip().lower()
    if not query:
        print("Пустой запрос.")
        return
    found = [(i, e) for i, e in enumerate(entries, 1)
             if query in e.get("service", "").lower() or query in e.get("login", "").lower()
             or any(query in str(t).lower() for t in e.get("tags") or [])]
    if not found:
        print("Ничего не найдено.")
    for i, e in found:
        print(f"{i}. {e.get('service', '')} — {e.get('login', '')}")


def audit_entries():
    report = audit_tool.analyze(entries)
    print(f"Всего: {report['total']}, слабых: {report['weak']}, повторяются: {report['reused']}, "
          f"старых: {report['old']}, оценка: {report['score']}")
    for issue in report["issues"]:
        print(f"  {issue['service']} — {', '.join(issue['codes'])}")


def change_master():
    global master
    remaining = login_guard.locked_for()
    if remaining > 0:
        print(f"Смена пароля временно заблокирована. Повторите через {int(remaining) + 1} с.")
        return
    current = secret("Текущий мастер-пароль: ")
    if current != master:
        fails, delay = login_guard.register_failure()
        login_guard.record_attempt(False)
        if delay:
            print(f"Слишком много попыток. Повторите через {int(delay)} с.")
        else:
            print("Текущий пароль указан неверно.")
        return
    login_guard.reset()
    login_guard.record_attempt(True)
    new = ask_master()
    if new == master:
        print("Новый пароль должен отличаться от текущего.")
        return
    data = vc.load_all(master)
    meta = data.get("meta") if data and isinstance(data.get("meta"), dict) else {}
    trash = data.get("trash") if data else None
    try:
        vc.save_entries(new, entries, trash=trash, meta=meta)
    except OSError as exc:
        print(f"Не удалось сохранить: {exc}")
        return
    master = new
    print("Мастер-пароль изменён. Хранилище перешифровано.")


def export_vault():
    default = os.path.join(vc.DATA, "multipass-export.mpvault")
    path = input(f"Файл экспорта [{default}]: ").strip().strip('"') or default
    password = secret(f"Пароль для экспорта (минимум {MIN_MASTER_LENGTH} символов): ").strip()
    problem = master_password_problem(password)
    if problem:
        print("Пароль для экспорта слишком короткий." if problem == "short" else "Пароль для экспорта слишком простой.")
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


def _build_meta(meta=None):
    combined = {}
    try:
        combined.update(load_legacy_private())
    except Exception:
        pass
    if isinstance(meta, dict):
        combined.update(meta)
    cleaned = clean_private(combined)
    name = ""
    if isinstance(meta, dict):
        name = str(meta.get("name") or "").strip()[:200]
    if not name:
        name = load_user_name()
    cleaned["name"] = name[:200]
    return cleaned


def _cleanup_plaintext():
    remove_user_name()
    try:
        save_settings(load_settings())
    except Exception:
        pass


def login():
    global master, entries
    if vc.vault_exists():
        while True:
            remaining = login_guard.locked_for()
            if remaining > 0:
                print(f"Вход временно заблокирован. Повторите через {int(remaining) + 1} с.")
                raise SystemExit(1)
            pw = secret("Мастер-пароль: ")
            data = vc.load_all(pw)
            if data is not None:
                login_guard.reset()
                login_guard.record_attempt(True)
                master, entries = pw, data["entries"]
                stored = data.get("meta") if isinstance(data.get("meta"), dict) else {}
                meta = _build_meta(stored)
                saved = True
                if meta != stored:
                    try:
                        saved = bool(vc.save_meta(pw, meta))
                    except OSError:
                        saved = False
                if saved:
                    _cleanup_plaintext()
                else:
                    meta = stored
                name = str(meta.get("name") or "").strip()
                if not name:
                    name = input("Как вас зовут? ").strip() or "друг"
                    meta = dict(meta)
                    meta["name"] = name
                    try:
                        vc.save_meta(pw, meta)
                        _cleanup_plaintext()
                    except OSError:
                        pass
                print(f"Здравствуйте, {name}!{hint_line()}")
                break
            fails, delay = login_guard.register_failure()
            login_guard.record_attempt(False)
            if delay:
                print(f"Слишком много попыток. Повторите через {int(delay)} с.")
            else:
                print("Неверный мастер-пароль.")
    elif vc.legacy_exists() and vc.load_legacy()[0]:
        remaining = login_guard.locked_for()
        if remaining > 0:
            print(f"Вход временно заблокирован. Повторите через {int(remaining) + 1} с.")
            raise SystemExit(1)
        old_master, old_entries = vc.load_legacy()
        if secret("Мастер-пароль: ") != old_master:
            fails, delay = login_guard.register_failure()
            login_guard.record_attempt(False)
            print(f"Слишком много попыток. Повторите через {int(delay)} с." if delay else "Неверный мастер-пароль.")
            raise SystemExit(1)
        login_guard.reset()
        login_guard.record_attempt(True)
        name = load_user_name()
        if not name:
            name = input("Как вас зовут? ").strip() or "друг"
        entries = vc.normalize_entries(old_entries)
        meta = _build_meta({})
        meta["name"] = name
        if master_password_problem(old_master):
            print("Старый мастер-пароль короче 6 символов. Придумайте новый.")
            master = ask_master()
            vc.save_entries(master, entries, cleanup_legacy=True, meta=meta)
            print("Мастер-пароль изменён. Данные зашифрованы.")
        else:
            master = old_master
            vc.save_entries(master, entries, cleanup_legacy=True, meta=meta)
            print("Данные зашифрованы.")
        _cleanup_plaintext()
        print(f"Здравствуйте, {name}!{hint_line()}")
    else:
        name = input("Как вас зовут? ").strip() or "друг"
        print(f"Приятно познакомиться, {name}!{hint_line()}")
        master = ask_master()
        entries = []
        meta = _build_meta({})
        meta["name"] = name
        vc.save_entries(master, entries, cleanup_legacy=True, meta=meta)
        login_guard.reset()
        login_guard.record_attempt(True)
        _cleanup_plaintext()
        print("Мастер-пароль сохранён.")


def menu_loop():
    presets = {"1": "strong", "2": "easy", "3": "pin", "4": "passphrase"}
    while True:
        print("\nMultiPass by Critica\n1. Список  2. Показать пароль  3. Добавить  4. Удалить")
        print("5. Сгенерировать пароль  6. Проверить пароль  7. Изменить  8. Найти")
        print("9. Сменить мастер-пароль  10. Экспорт  11. Импорт  12. Аудит  0. Выход")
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
            print("Пресет: 1. Надёжный 2. Удобный 3. PIN 4. Парольная фраза")
            p = input("Пресет [1]: ").strip() or "1"
            preset = presets.get(p, "strong")
            opts = {"preset": preset}
            if preset in ("easy", "pin"):
                raw = input("Длина [16/6]: ").strip()
                if raw.isdigit():
                    opts["length"] = int(raw)
            password = generate_by_options(opts, master)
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
        elif choice == "12":
            audit_entries()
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
