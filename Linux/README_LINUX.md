# MultiPass by Critica 1.1.2 — версия для Linux

Это отдельная Linux-редакция MultiPass by Critica: тот же шифрованный сейф паролей, генератор, экспорт/импорт и 241 язык интерфейса, но с Linux-оформлением.

## Чем отличается от Windows-версии

- **Нативная оконная рамка** — без собственных кнопок «свернуть / развернуть / закрыть»: окно оформляет оконный менеджер Linux (X11/Wayland через XWayland).
- **Тема по умолчанию — «Linux»**: тёмная палитра в стиле Yaru/Ubuntu с оранжевым акцентом `#E95420`; в настройках доступны и прежние 7 тем.
- **Шрифты** — `DejaVu Sans` / `DejaVu Sans Mono` (вместо Segoe UI / Consolas).
- **Иконка** — PNG (`assets/icon.png`), ставится через `iconphoto`; `.ico` оставлен для совместимости.
- **Данные** хранятся по стандарту XDG: `~/.local/share/Critica/MultiPass/data` и `.../backups` (переопределяется переменной `MULTIPASS_HOME`). Формат `multipass.dat`, `settings.json`, `name.txt` и `multipass.bak` тот же, что в Windows-версии.

## Требования

- Python 3.8+ с Tk (`python3-tk` в Debian/Ubuntu).
- Библиотеки из Windows-версии: `customtkinter`, `Pillow`, `zxcvbn`.
  - Debian/Ubuntu: `sudo apt install python3-tk python3-pil python3-pil.imagetk`
  - pip: `pip install customtkinter pillow zxcvbn`
- Для запуска из корня папки ничего собирать не нужно.
- Для сборки бинарников нужен `pyinstaller` (`pip install pyinstaller`).

## Запуск

```bash
cd Linux
./run.sh              # GUI
./run-cli.sh          # консольная версия
```

Или напрямую: `python3 src/multipass.py`.

## Установка для текущего пользователя

```bash
cd Linux
bash install.sh
```

Скрипт копирует приложение в `~/.local/share/Critica/MultiPass/app`, создаёт команды `~/.local/bin/multipass` и `~/.local/bin/multipass-cli` и ярлык `~/.local/share/applications/multipass.desktop`. Пакеты из системы он не устанавливает — только проверяет наличие зависимостей.

Запуск после установки: `~/.local/bin/multipass` или через меню приложений.

## Сборка самостоятельных файлов

На Linux-машине:

```bash
cd Linux
bash build_linux.sh
```

Результат: `dist/multipass` и `dist/multipass-cli` (onefile, через PyInstaller).

> **Важно:** готовый бинарник Linux нельзя собрать из-под Windows — PyInstaller не поддерживает кросс-компиляцию. В этой папке лежат исходники и скрипты сборки; запустите `build_linux.sh` на Linux (или в WSL) — получите исполняемые файлы.

## Перенос данных из Windows

Скопируйте `data/multipass.dat`, `data/name.txt` (и при наличии `data/settings.json`) в `~/.local/share/Critica/MultiPass/data/`, а `backups/multipass.bak` — в `~/.local/share/Critica/MultiPass/backups/`. Мастер-пароль останется прежним.
