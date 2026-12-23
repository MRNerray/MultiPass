import ctypes
import os
import sys
import threading
import time

_IS_WIN = os.name == "nt"


def _send_key(vk=0, scan=0, flags=0):
    if not _IS_WIN:
        return
    from ctypes import wintypes as wt

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
            ("time", wt.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
        ]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
            ("dwFlags", wt.DWORD), ("time", wt.DWORD),
            ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
        ]

    class _INPUTUNION(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]

    inp = INPUT()
    inp.type = 1
    inp.u.ki.wVk = vk
    inp.u.ki.wScan = scan
    inp.u.ki.dwFlags = flags
    inp.u.ki.time = 0
    inp.u.ki.dwExtraInfo = None
    user32 = ctypes.windll.user32
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def type_text(text, delay=0.012):
    if not _IS_WIN or not text:
        return
    for unit in str(text).encode("utf-16-le"):
        pass
    data = str(text).encode("utf-16-le")
    for i in range(0, len(data), 2):
        code = int.from_bytes(data[i:i + 2], "little")
        _send_key(0, code, 0x0004)
        _send_key(0, code, 0x0004 | 0x0002)
        if delay:
            time.sleep(delay)


def press_tab():
    _send_key(0x09, 0, 0)
    _send_key(0x09, 0, 0x0002)


def press_enter():
    _send_key(0x0D, 0, 0)
    _send_key(0x0D, 0, 0x0002)


def type_sequence(login, password, totp_code="", delay=0.012):
    if not _IS_WIN:
        return False
    if login:
        type_text(login, delay)
        press_tab()
        time.sleep(0.05)
    if password:
        type_text(password, delay)
    if totp_code:
        if login or password:
            press_tab()
            time.sleep(0.05)
        type_text(totp_code, delay)
    if login or password or totp_code:
        press_enter()
    return True


class DesktopIntegration:
    """Трей, глобальные горячие клавиши (Windows, ctypes без внешних зависимостей)."""

    WM_USER = 0x0400
    WM_TRAY = WM_USER + 20
    WM_HOTKEY = 0x0312
    WM_CLOSE = 0x0010
    WM_DESTROY = 0x0002
    WM_COMMAND = 0x0111
    WM_LBUTTONUP = 0x0202
    WM_LBUTTONDBLCLK = 0x0203
    WM_RBUTTONUP = 0x0205
    NIM_ADD = 0
    NIM_DELETE = 2
    CF_UNICODETEXT = 13

    def __init__(self, callbacks):
        self.callbacks = callbacks or {}
        self.ready = False
        self.hotkeys_ready = False
        self._thread = None
        self._hwnd = None
        self._hicon = None
        self._nid = None
        self._wndproc = None
        self._stop = False
        self._started = threading.Event()

    @property
    def supported(self):
        return _IS_WIN

    def start(self):
        if not _IS_WIN or self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="MultiPassTray", daemon=True)
        self._thread.start()
        self._started.wait(3)

    def stop(self):
        if _IS_WIN and self._hwnd:
            try:
                ctypes.windll.user32.PostMessageW(self._hwnd, self.WM_CLOSE, 0, 0)
            except Exception:
                pass
        self._stop = True

    def _fire(self, name):
        fn = self.callbacks.get(name)
        if fn:
            try:
                threading.Thread(target=fn, daemon=True).start()
            except Exception:
                pass

    def _run(self):
        try:
            self._create_window_and_icon()
            self._pump()
        except Exception:
            self.ready = False
        finally:
            self._cleanup()

    def _create_window_and_icon(self):
        from ctypes import wintypes as wt

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        shell32 = ctypes.windll.shell32
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        class NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT),
                ("uFlags", wt.UINT), ("uCallbackMessage", wt.UINT), ("hIcon", wt.HICON),
                ("szTip", wt.WCHAR * 128), ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD),
                ("szInfo", wt.WCHAR * 256), ("uVersion", wt.UINT), ("szInfoTitle", wt.WCHAR * 64),
                ("dwInfoFlags", wt.DWORD), ("guidItem", GUID), ("hBalloonIcon", wt.HICON),
            ]

        WNDPROC_TYPE = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

        user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
        user32.DefWindowProcW.restype = LRESULT

        def wndproc(hwnd, msg, wparam, lparam):
            try:
                if msg == self.WM_TRAY:
                    low = int(lparam) & 0xFFFF
                    if low in (self.WM_LBUTTONUP, self.WM_LBUTTONDBLCLK):
                        self._fire("show")
                    elif low == self.WM_RBUTTONUP:
                        self._show_menu(hwnd)
                    return 0
                if msg == self.WM_HOTKEY:
                    enabled = self.callbacks.get("hotkeys_enabled")
                    if callable(enabled):
                        enabled = enabled()
                    if enabled is not False:
                        mapping = {1: "toggle", 2: "lock", 3: "autotype"}
                        action = mapping.get(int(wparam))
                        if action:
                            self._fire(action)
                    return 0
                if msg == self.WM_CLOSE:
                    self._delete_icon()
                    user32.DestroyWindow(hwnd)
                    return 0
                if msg == self.WM_DESTROY:
                    user32.PostQuitMessage(0)
                    return 0
            except Exception:
                pass
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc = WNDPROC_TYPE(wndproc)
        hinst = kernel32.GetModuleHandleW(None)
        class_name = "MultiPassTrayWindowClass"
        wc = wt.WNDCLASSW() if hasattr(wt, "WNDCLASSW") else None
        if wc is None:
            class WNDCLASSW(ctypes.Structure):
                _fields_ = [
                    ("style", wt.UINT), ("lpfnWndProc", WNDPROC_TYPE),
                    ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                    ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON), ("hCursor", getattr(wt, "HCURSOR", wt.HANDLE)),
                    ("hbrBackground", wt.HBRUSH), ("lpszMenuName", wt.LPCWSTR),
                    ("lpszClassName", wt.LPCWSTR),
                ]
            wc = WNDCLASSW()
        wc.style = 0
        wc.lpfnWndProc = self._wndproc
        wc.cbClsExtra = 0
        wc.cbWndExtra = 0
        wc.hInstance = hinst
        wc.hIcon = 0
        wc.hCursor = 0
        wc.hbrBackground = 0
        wc.lpszMenuName = None
        wc.lpszClassName = class_name
        try:
            user32.RegisterClassW(ctypes.byref(wc))
        except Exception:
            pass

        user32.CreateWindowExW.restype = wt.HWND
        user32.CreateWindowExW.argtypes = [
            wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID,
        ]
        self._hwnd = user32.CreateWindowExW(0, class_name, "MultiPass", 0, 0, 0, 0, 0, None, None, hinst, None)
        if not self._hwnd:
            self._started.set()
            return

        # иконка из exe (PyInstaller resource) или системная
        hicon = None
        try:
            large = wt.HICON()
            small = wt.HICON()
            shell32.ExtractIconExW.restype = wt.UINT
            cnt = shell32.ExtractIconExW(sys.executable, 0, ctypes.byref(large), ctypes.byref(small), 1)
            if cnt and (large.value or small.value):
                hicon = large if large.value else small
        except Exception:
            hicon = None
        if not hicon:
            try:
                hicon = user32.LoadIconW(None, ctypes.c_void_p(32512))
            except Exception:
                hicon = None
        self._hicon = hicon

        shell32.Shell_NotifyIconW.argtypes = [wt.DWORD, ctypes.c_void_p]
        shell32.Shell_NotifyIconW.restype = wt.BOOL
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        nid.uFlags = 0x0001 | 0x0002 | 0x0004  # NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = self.WM_TRAY
        nid.hIcon = hicon or 0
        nid.szTip = "MultiPass by Critica"
        shell32.Shell_NotifyIconW(self.NIM_ADD, ctypes.byref(nid))
        self._nid = nid
        self.ready = True

        # глобальные горячие клавиши: Ctrl+Alt+M / L / A
        MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x0001, 0x0002, 0x4000
        user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
        user32.RegisterHotKey.restype = wt.BOOL
        ok = 0
        for hot_id, vk in ((1, ord("M")), (2, ord("L")), (3, ord("A"))):
            if user32.RegisterHotKey(self._hwnd, hot_id, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, vk):
                ok += 1
        self.hotkeys_ready = ok > 0
        self._started.set()

    def _show_menu(self, hwnd):
        from ctypes import wintypes as wt

        user32 = ctypes.windll.user32
        menu = user32.CreatePopupMenu()
        items = [
            (1, self._tr("tray_show", "Открыть MultiPass")),
            (2, self._tr("tray_hide", "Скрыть MultiPass")),
            (3, self._tr("tray_lock", "Заблокировать")),
            (4, self._tr("tray_autotype", "Автоввод")),
            (5, self._tr("tray_exit", "Выход")),
        ]
        for mid, text in items:
            user32.AppendMenuW(menu, 0x0000, mid, text)
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(hwnd)
        user32.TrackPopupMenu.restype = wt.UINT
        cmd = user32.TrackPopupMenu(menu, 0x0102 | 0x0002, pt.x, pt.y, 0, hwnd, None)
        user32.PostMessageW(hwnd, 0, 0, 0)
        user32.DestroyMenu(menu)
        actions = {1: "show", 2: "hide", 3: "lock", 4: "autotype", 5: "exit"}
        if cmd in actions:
            self._fire(actions[cmd])

    def _tr(self, key, fallback):
        try:
            from extra_i18n import EXTRA_EN, EXTRA_RU
            lang = self.callbacks.get("lang")
            if callable(lang):
                lang = lang()
            return EXTRA_RU.get(key, fallback) if lang == "ru" else EXTRA_EN.get(key, fallback)
        except Exception:
            return fallback

    def _pump(self):
        from ctypes import wintypes as wt
        user32 = ctypes.windll.user32
        msg = wt.MSG()
        while not self._stop:
            ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if ret <= 0:
                break
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _delete_icon(self):
        try:
            if self._nid is not None:
                shell32 = ctypes.windll.shell32
                shell32.Shell_NotifyIconW(self.NIM_DELETE, ctypes.byref(self._nid))
                self._nid = None
            if self._hwnd:
                user32 = ctypes.windll.user32
                for hot_id in (1, 2, 3):
                    try:
                        user32.UnregisterHotKey(self._hwnd, hot_id)
                    except Exception:
                        pass
        except Exception:
            pass

    def _cleanup(self):
        try:
            self._delete_icon()
        except Exception:
            pass
        self.ready = False
