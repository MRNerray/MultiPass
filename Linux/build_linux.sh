#!/usr/bin/env bash
# Сборка самостоятельных исполняемых файлов Linux через PyInstaller.
# Запускать на Linux (PyInstaller не умеет кросс-компиляцию с Windows).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if ! python3 -m PyInstaller --version >/dev/null 2>&1; then
    echo "Ошибка: не установлен PyInstaller. Установите: pip install pyinstaller" >&2
    exit 1
fi

python3 -m PyInstaller --noconfirm multipass-linux.spec
python3 -m PyInstaller --noconfirm multipass-cli-linux.spec

echo "Готово: dist/multipass и dist/multipass-cli"
