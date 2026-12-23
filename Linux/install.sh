#!/usr/bin/env bash
# Установка MultiPass by Critica (Linux) для текущего пользователя.
# Ничего не ставит из пакетов — только копирует файлы приложения.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="${PREFIX:-$HOME/.local}"
BIN_DIR="$PREFIX/bin"
APP_DIR="$PREFIX/share/Critica/MultiPass/app"
ICON_DIR="$PREFIX/share/icons/hicolor/256x256/apps"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Ошибка: не найден python3. Установите Python 3 и повторите." >&2
    exit 1
fi

if ! python3 - <<'PY' >/dev/null 2>&1
import customtkinter, PIL, zxcvbn  # noqa: F401
PY
then
    echo "Не найдены зависимости: customtkinter, Pillow и/или zxcvbn." >&2
    echo "Установите их вручную (например: pip install customtkinter pillow zxcvbn) и повторите." >&2
    echo "Для Tk на Debian/Ubuntu также может понадобиться: sudo apt install python3-tk python3-pil.imagetk" >&2
    exit 1
fi

mkdir -p "$BIN_DIR" "$APP_DIR" "$ICON_DIR" "$DESKTOP_DIR"
rm -rf "$APP_DIR/src" "$APP_DIR/assets"
cp -r "$ROOT/src" "$APP_DIR/src"
cp -r "$ROOT/assets" "$APP_DIR/assets"

cat > "$BIN_DIR/multipass" <<EOF
#!/usr/bin/env bash
exec python3 "$APP_DIR/src/multipass.py" "\$@"
EOF
cat > "$BIN_DIR/multipass-cli" <<EOF
#!/usr/bin/env bash
exec python3 "$APP_DIR/src/multipass_cli.py" "\$@"
EOF
chmod +x "$BIN_DIR/multipass" "$BIN_DIR/multipass-cli"

cp "$ROOT/assets/icon.png" "$ICON_DIR/multipass.png"

cat > "$DESKTOP_DIR/multipass.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.1.2
Name=MultiPass by Critica
Comment=Локальный менеджер паролей MultiPass by Critica
Exec=$BIN_DIR/multipass
Icon=multipass
Terminal=false
Categories=Utility;Security;
StartupNotify=true
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q "$PREFIX/share/icons/hicolor" >/dev/null 2>&1 || true
fi

echo "Готово. Запуск: $BIN_DIR/multipass"
echo "Консольная версия: $BIN_DIR/multipass-cli"
echo "Пункт меню: $DESKTOP_DIR/multipass.desktop"
