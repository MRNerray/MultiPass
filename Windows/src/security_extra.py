"""Дополнительные защитные механизмы MultiPass: окно, память, HIBP, вложения."""
import ctypes
import hashlib
import os
import threading
import time
import urllib.request


def protect_window(title, retries=40, interval=0.5):
    """Запрещает захват окна (Print Screen, OBS, демонстрация экрана) на Windows."""
    if os.name != "nt":
        return False

    def worker():
        user32 = ctypes.windll.user32
        user32.FindWindowW.restype = ctypes.c_void_p
        for _ in range(max(1, int(retries))):
            try:
                hwnd = user32.FindWindowW(None, str(title))
                if hwnd:
                    value = ctypes.c_uint(0x00000011)  # WDA_EXCLUDEFROMCAPTURE
                    if user32.SetWindowDisplayAffinity(ctypes.c_void_p(hwnd), value) != 0:
                        return
            except Exception:
                pass
            time.sleep(interval)

    threading.Thread(target=worker, name="MultiPassWindowGuard", daemon=True).start()
    return True


def disable_crash_dumps():
    """По возможности отключает создание дампов памяти процесса."""
    if os.name != "nt":
        return
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
        try:
            kernel32.SetThreadErrorMode(0x0001 | 0x0002 | 0x8000, None)
        except Exception:
            pass
    except Exception:
        pass


def hibp_count(password, timeout=4):
    """Проверка пароля в Have I Been Pwned по k-anonymity (отправляются 5 символов SHA-1)."""
    text = str(password or "")
    if not text:
        return 0
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest().upper()
    prefix, suffix = digest[:5], digest[5:]
    try:
        req = urllib.request.Request(
            "https://api.pwnedpasswords.com/range/" + prefix,
            headers={"User-Agent": "MultiPass/1.3.0", "Add-Padding": "true"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(2 * 1024 * 1024).decode("ascii", "ignore")
        for line in data.splitlines():
            part = line.strip().split(":")
            if len(part) == 2 and part[0].upper() == suffix:
                try:
                    return int(part[1])
                except ValueError:
                    return 1
        return 0
    except Exception:
        return None


SUSPICIOUS_EXT = {
    ".exe", ".com", ".bat", ".cmd", ".scr", ".pif", ".msi", ".msp", ".dll", ".sys",
    ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta", ".lnk",
    ".reg", ".jar", ".app", ".run", ".sh", ".bash", ".zsh", ".command", ".apk", ".deb", ".rpm",
}


def suspicious_attachment(name):
    return os.path.splitext(str(name or "").lower())[1] in SUSPICIOUS_EXT


def safe_attachment_name(name):
    base = os.path.basename(str(name or "").replace("\\", "/"))
    base = "".join(ch for ch in base if ch >= " " and ch not in '<>:"/\\|?*').strip(" .")
    return (base or "attachment.bin")[:200]
