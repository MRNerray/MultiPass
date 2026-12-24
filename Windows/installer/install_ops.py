import base64
import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
import winreg

APP_NAME = "MultiPass"
BRAND = "Critica"
DISPLAY_NAME = "MultiPass by Critica"
VERSION = "1.2.2"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\MultiPass"
CREATE_NO_WINDOW = 0x08000000
PAYLOAD_FILES = [
    ("multipass.exe", "multipass.exe", "op_copy_main"),
    ("multipass-cli.exe", "multipass-cli.exe", "op_copy_cli"),
    ("icon.ico", "icon.ico", "op_copy_icon"),
    ("Uninstall.exe", "Uninstall.exe", "op_prepare_uninstaller"),
]
DEFAULT_MESSAGES = {
    "op_create_folder": "Создаём папку установки…",
    "op_copy_main": "Копируем MultiPass…",
    "op_copy_cli": "Копируем консольную версию…",
    "op_copy_icon": "Копируем значок…",
    "op_prepare_uninstaller": "Готовим деинсталлятор…",
    "op_shortcuts": "Создаём ярлыки…",
    "op_register": "Регистрируем приложение…",
    "op_done": "Установка завершена.",
    "u_op_shortcuts": "Удаляем ярлыки…",
    "u_op_registry": "Удаляем записи реестра…",
    "u_op_remove": "Удаляем {name}…",
    "u_op_remove_folder": "Удаляем папку {name}…",
    "u_op_done": "Удаление завершено.",
}


def _say(messages, key, **kwargs):
    table = messages or DEFAULT_MESSAGES
    text = table.get(key, DEFAULT_MESSAGES.get(key, key))
    return text.format(**kwargs) if kwargs else text


def default_install_dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
    return os.path.join(base, BRAND, APP_NAME)


def payload_dir():
    env = os.environ.get("MP_PAYLOAD")
    if env:
        return env
    if getattr(sys, "frozen", False):
        return os.path.join(sys._MEIPASS, "payload")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "payload")


def _user_folder(value_name, fallback):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            value, _ = winreg.QueryValueEx(key, value_name)
            return os.path.expandvars(value)
    except OSError:
        return fallback


def desktop_lnk():
    return os.path.join(_user_folder("Desktop", os.path.join(os.path.expanduser("~"), "Desktop")), "MultiPass.lnk")


def start_menu_dir():
    return _user_folder("Programs", os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs"))


def _ps_quote(text):
    return "'" + str(text).replace("'", "''") + "'"


def create_shortcut(lnk_path, target, working_dir="", icon="", description=""):
    script = (
        "$ws = New-Object -ComObject WScript.Shell\n"
        f"$s = $ws.CreateShortcut({_ps_quote(lnk_path)})\n"
        f"$s.TargetPath = {_ps_quote(target)}\n"
        f"$s.WorkingDirectory = {_ps_quote(working_dir)}\n"
        f"$s.IconLocation = {_ps_quote(icon)}\n"
        f"$s.Description = {_ps_quote(description)}\n"
        "$s.Save()\n"
    )
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
        creationflags=CREATE_NO_WINDOW, capture_output=True,
    )
    return result.returncode == 0 and os.path.exists(lnk_path)


def write_registry(install_dir, size_kb):
    exe = os.path.join(install_dir, "multipass.exe")
    uninstaller = os.path.join(install_dir, "Uninstall.exe")
    values = {
        "DisplayName": DISPLAY_NAME,
        "DisplayVersion": VERSION,
        "Publisher": BRAND,
        "InstallLocation": install_dir,
        "DisplayIcon": exe,
        "UninstallString": f'"{uninstaller}"',
    }
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        for name, value in values.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, max(int(size_kb), 1))
        winreg.SetValueEx(key, "InstallDate", 0, winreg.REG_SZ, time.strftime("%Y%m%d"))


def remove_registry():
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except OSError:
        pass


def read_registry_location():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            value, _ = winreg.QueryValueEx(key, "InstallLocation")
            return value
    except OSError:
        return None


def write_install_info(install_dir, desktop, startmenu, lang="ru", theme="dark"):
    with open(os.path.join(install_dir, "install.json"), "w", encoding="utf-8") as f:
        f.write('{"version": "%s", "installed_at": "%s", "desktop": %s, "startmenu": %s, "lang": "%s", "theme": "%s"}' % (
            VERSION, time.strftime("%Y-%m-%d %H:%M:%S"), "true" if desktop else "false", "true" if startmenu else "false",
            lang, theme))


def read_install_info(install_dir):
    try:
        with open(os.path.join(install_dir, "install.json"), encoding="utf-8") as f:
            data = json.loads(f.read())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def install(payload, target, desktop=True, startmenu=True, progress=None, messages=None, lang="ru", theme="dark"):
    def emit(value, message):
        if progress:
            progress(max(0.0, min(1.0, value)), message)

    if not os.path.isdir(payload):
        raise FileNotFoundError("Installer payload not found.")
    os.makedirs(target, exist_ok=True)
    emit(0.03, _say(messages, "op_create_folder"))
    total = 0
    for source, _, _ in PAYLOAD_FILES:
        path = os.path.join(payload, source)
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Installer payload is missing {source}.")
        total += os.path.getsize(path)
    copied = 0
    for source, dest, message_key in PAYLOAD_FILES:
        source_path = os.path.join(payload, source)
        dest_path = os.path.join(target, dest)
        message = _say(messages, message_key)
        emit(0.05 + 0.82 * copied / total, message)
        with open(source_path, "rb") as src, open(dest_path, "wb") as dst:
            while True:
                chunk = src.read(512 * 1024)
                if not chunk:
                    break
                dst.write(chunk)
                copied += len(chunk)
                emit(0.05 + 0.82 * copied / total, message)
    launcher = os.path.join(target, "multipass.exe")
    cli = os.path.join(target, "multipass-cli.exe")
    icon = os.path.join(target, "icon.ico")
    emit(0.89, _say(messages, "op_shortcuts"))
    if desktop:
        create_shortcut(desktop_lnk(), launcher, target, icon, "MultiPass by Critica")
    if startmenu:
        folder = start_menu_dir()
        os.makedirs(folder, exist_ok=True)
        create_shortcut(os.path.join(folder, "MultiPass.lnk"), launcher, target, icon, "MultiPass by Critica")
        create_shortcut(os.path.join(folder, "MultiPass CLI.lnk"), cli, target, icon, "MultiPass CLI by Critica")
    emit(0.95, _say(messages, "op_register"))
    write_registry(target, total // 1024)
    write_install_info(target, desktop, startmenu, lang, theme)
    emit(1.0, _say(messages, "op_done"))


def remove_shortcuts():
    for link in (desktop_lnk(), os.path.join(start_menu_dir(), "MultiPass.lnk"), os.path.join(start_menu_dir(), "MultiPass CLI.lnk")):
        try:
            os.remove(link)
        except OSError:
            pass


def installed_size(install_dir):
    total = 0
    for root, _, files in os.walk(install_dir):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def uninstall(install_dir, remove_data=False, progress=None, messages=None):
    def emit(value, message):
        if progress:
            progress(max(0.0, min(1.0, value)), message)

    emit(0.05, _say(messages, "u_op_shortcuts"))
    remove_shortcuts()
    emit(0.18, _say(messages, "u_op_registry"))
    remove_registry()
    targets = ["multipass.exe", "multipass-cli.exe", "icon.ico", "install.json"]
    if remove_data:
        targets += ["data", "backups"]
    total = len(targets)
    for index, name in enumerate(targets):
        path = os.path.join(install_dir, name)
        if os.path.isdir(path):
            emit(0.25 + 0.7 * index / max(total, 1), _say(messages, "u_op_remove_folder", name=name))
        else:
            emit(0.25 + 0.7 * index / max(total, 1), _say(messages, "u_op_remove", name=name))
        try:
            if os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=True)
            elif os.path.exists(path):
                os.remove(path)
        except OSError:
            pass
    emit(1.0, _say(messages, "u_op_done"))


def schedule_self_cleanup(install_dir, remove_data, keep_data):
    uninstaller = os.path.join(install_dir, "Uninstall.exe")
    if keep_data:
        command = f"Start-Sleep -Milliseconds 900; Remove-Item -LiteralPath {_ps_quote(uninstaller)} -Force -ErrorAction SilentlyContinue"
    else:
        command = f"Start-Sleep -Milliseconds 900; Remove-Item -LiteralPath {_ps_quote(install_dir)} -Recurse -Force -ErrorAction SilentlyContinue"
    subprocess.Popen(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", command],
        creationflags=0x00000008 | 0x00000200,
    )
