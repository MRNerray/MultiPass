import ctypes
import os
import threading
import time

_IS_WIN = os.name == "nt"
_lock = threading.Lock()
_generation = 0
_owned_text = None


def available():
    return _IS_WIN


if _IS_WIN:
    from ctypes import wintypes as wt

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    user32.OpenClipboard.argtypes = [wt.HWND]
    user32.OpenClipboard.restype = wt.BOOL
    user32.CloseClipboard.restype = wt.BOOL
    user32.EmptyClipboard.restype = wt.BOOL
    user32.GetClipboardData.argtypes = [wt.UINT]
    user32.GetClipboardData.restype = wt.HANDLE
    user32.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
    user32.SetClipboardData.restype = wt.HANDLE
    user32.RegisterClipboardFormatW.argtypes = [wt.LPCWSTR]
    user32.RegisterClipboardFormatW.restype = wt.UINT
    kernel32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wt.HGLOBAL
    kernel32.GlobalLock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalFree.argtypes = [wt.HGLOBAL]
    kernel32.GlobalFree.restype = wt.HGLOBAL

    _CF_EXCLUDE_MONITOR = user32.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing")
    _CF_HISTORY = user32.RegisterClipboardFormatW("CanIncludeInClipboardHistory")


def _open_clipboard(retries=10):
    for _ in range(retries):
        if user32.OpenClipboard(None):
            return True
        time.sleep(0.03)
    return False


def _set_dword_format(fmt, value=0):
    if not fmt:
        return False
    data = (ctypes.c_uint32 * 1)(value)
    size = ctypes.sizeof(data)
    handle = kernel32.GlobalAlloc(0x0002, size)
    if not handle:
        return False
    ptr = kernel32.GlobalLock(handle)
    if not ptr:
        kernel32.GlobalFree(handle)
        return False
    ctypes.memmove(ptr, data, size)
    kernel32.GlobalUnlock(handle)
    if not user32.SetClipboardData(fmt, handle):
        kernel32.GlobalFree(handle)
        return False
    return True


def get_text():
    if not _IS_WIN or not _open_clipboard():
        return None
    try:
        handle = user32.GetClipboardData(13)
        if not handle:
            return None
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return None
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    except Exception:
        return None
    finally:
        user32.CloseClipboard()


def set_text(text):
    """Копирует текст и помечает данные как исключённые из истории/облачного буфера."""
    if not _IS_WIN or not _open_clipboard():
        return False
    try:
        user32.EmptyClipboard()
        data = ctypes.create_unicode_buffer(str(text))
        size = ctypes.sizeof(data)
        handle = kernel32.GlobalAlloc(0x0002, size)
        if not handle:
            return False
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            kernel32.GlobalFree(handle)
            return False
        ctypes.memmove(ptr, data, size)
        kernel32.GlobalUnlock(handle)
        if not user32.SetClipboardData(13, handle):
            kernel32.GlobalFree(handle)
            return False
        # Win+V (история) и облачный буфер не должны сохранять пароль.
        try:
            _set_dword_format(_CF_HISTORY, 0)
            _set_dword_format(_CF_EXCLUDE_MONITOR, 0)
        except Exception:
            pass
        return True
    except Exception:
        return False
    finally:
        user32.CloseClipboard()


def clear_text():
    if not _IS_WIN or not _open_clipboard():
        return False
    try:
        user32.EmptyClipboard()
        return True
    except Exception:
        return False
    finally:
        user32.CloseClipboard()


def copy_with_autoclear(text, seconds):
    """Копирует текст и при необходимости очищает буфер, если там всё ещё наш текст."""
    global _generation, _owned_text
    if not _IS_WIN:
        return False
    if not set_text(text):
        return False
    with _lock:
        _generation += 1
        gen = _generation
        _owned_text = text
    seconds = int(seconds or 0)
    if seconds <= 0:
        return True

    def _wipe():
        time.sleep(seconds)
        with _lock:
            if gen != _generation:
                return
            current = get_text()
            if current == _owned_text:
                clear_text()
                globals()["_owned_text"] = None

    threading.Thread(target=_wipe, daemon=True).start()
    return True


def clear_if_owned():
    global _generation, _owned_text
    if not _IS_WIN:
        return
    with _lock:
        if _owned_text is None:
            return
        if get_text() == _owned_text:
            clear_text()
        _generation += 1
        _owned_text = None
