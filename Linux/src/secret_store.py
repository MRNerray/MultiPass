"""Безопасное хранение учётных данных синхронизации.

Windows — Credential Manager (advapi32 CredWriteW/CredReadW/CredDeleteW).
Linux — Secret Service через secret-tool (libsecret) или keyring, если доступны.
Пароли никогда не записываются в settings.json открытым текстом.
"""
import os
import shutil
import subprocess

SERVICE = "MultiPass"
ACCOUNT = "WebDAV"
TARGET = "MultiPass/WebDAV"


def _win_credentials():
    import ctypes
    from ctypes import wintypes

    class FILETIME(ctypes.Structure):
        _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

    class CREDENTIAL_ATTRIBUTE(ctypes.Structure):
        _fields_ = [
            ("Keyword", wintypes.LPWSTR),
            ("Flags", wintypes.DWORD),
            ("ValueSize", wintypes.DWORD),
            ("Value", ctypes.POINTER(ctypes.c_byte)),
        ]

    class CREDENTIAL(ctypes.Structure):
        _fields_ = [
            ("Flags", wintypes.DWORD),
            ("Type", wintypes.DWORD),
            ("TargetName", wintypes.LPWSTR),
            ("Comment", wintypes.LPWSTR),
            ("LastWritten", FILETIME),
            ("CredentialBlobSize", wintypes.DWORD),
            ("CredentialBlob", ctypes.POINTER(ctypes.c_byte)),
            ("Persist", wintypes.DWORD),
            ("AttributeCount", wintypes.DWORD),
            ("Attributes", ctypes.POINTER(CREDENTIAL_ATTRIBUTE)),
            ("TargetAlias", wintypes.LPWSTR),
            ("UserName", wintypes.LPWSTR),
        ]

    advapi32 = ctypes.windll.advapi32
    return ctypes, wintypes, CREDENTIAL, advapi32


def _win_set(value):
    try:
        ctypes, wintypes, CREDENTIAL, advapi32 = _win_credentials()
        blob = value.encode("utf-8")
        buf = (ctypes.c_byte * len(blob)).from_buffer_copy(blob)
        cred = CREDENTIAL()
        cred.Flags = 0
        cred.Type = 1  # CRED_TYPE_GENERIC
        cred.TargetName = TARGET
        cred.Comment = "MultiPass WebDAV credentials"
        cred.CredentialBlobSize = len(blob)
        cred.CredentialBlob = ctypes.cast(buf, ctypes.POINTER(ctypes.c_byte))
        cred.Persist = 2  # CRED_PERSIST_LOCAL_MACHINE
        cred.AttributeCount = 0
        cred.Attributes = None
        cred.TargetAlias = None
        cred.UserName = SERVICE
        advapi32.CredWriteW.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        advapi32.CredWriteW.restype = wintypes.BOOL
        return bool(advapi32.CredWriteW(ctypes.byref(cred), 0))
    except Exception:
        return False


def _win_get():
    try:
        ctypes, wintypes, CREDENTIAL, advapi32 = _win_credentials()
        advapi32.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)]
        advapi32.CredReadW.restype = wintypes.BOOL
        advapi32.CredFree.argtypes = [ctypes.c_void_p]
        advapi32.CredFree.restype = None
        ptr = ctypes.c_void_p()
        if not advapi32.CredReadW(TARGET, 1, 0, ctypes.byref(ptr)):
            return ""
        try:
            cred = ctypes.cast(ptr, ctypes.POINTER(CREDENTIAL)).contents
            if not cred.CredentialBlob or not cred.CredentialBlobSize:
                return ""
            raw = ctypes.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
            return raw.decode("utf-8")
        finally:
            advapi32.CredFree(ptr)
    except Exception:
        return ""


def _win_delete():
    try:
        ctypes, wintypes, CREDENTIAL, advapi32 = _win_credentials()
        advapi32.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        advapi32.CredDeleteW.restype = wintypes.BOOL
        return bool(advapi32.CredDeleteW(TARGET, 1, 0))
    except Exception:
        return False


def _secret_tool():
    return shutil.which("secret-tool")


def _linux_secret_tool_set(value):
    tool = _secret_tool()
    if not tool:
        return False
    try:
        res = subprocess.run(
            [tool, "store", "--label", "MultiPass WebDAV", "service", SERVICE, "account", ACCOUNT],
            input=value.encode("utf-8"),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
        return res.returncode == 0
    except Exception:
        return False


def _linux_secret_tool_get():
    tool = _secret_tool()
    if not tool:
        return None
    try:
        res = subprocess.run(
            [tool, "lookup", "service", SERVICE, "account", ACCOUNT],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
        if res.returncode != 0:
            return ""
        return res.stdout.decode("utf-8").rstrip("\n")
    except Exception:
        return None


def _linux_secret_tool_delete():
    tool = _secret_tool()
    if not tool:
        return False
    try:
        res = subprocess.run(
            [tool, "clear", "service", SERVICE, "account", ACCOUNT],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
        return res.returncode == 0
    except Exception:
        return False


def _keyring_module():
    try:
        import keyring  # type: ignore
        return keyring
    except Exception:
        return None


def set_password(value):
    value = str(value or "")
    if not value:
        return delete_password()
    if os.name == "nt":
        return _win_set(value)
    if _secret_tool():
        if _linux_secret_tool_set(value):
            return True
    kr = _keyring_module()
    if kr is not None:
        try:
            kr.set_password(SERVICE, ACCOUNT, value)
            return True
        except Exception:
            return False
    return False


def get_password():
    if os.name == "nt":
        return _win_get()
    got = _linux_secret_tool_get()
    if got is not None:
        return got
    kr = _keyring_module()
    if kr is not None:
        try:
            return kr.get_password(SERVICE, ACCOUNT) or ""
        except Exception:
            return ""
    return ""


def delete_password():
    if os.name == "nt":
        return _win_delete()
    if _secret_tool():
        _linux_secret_tool_delete()
    kr = _keyring_module()
    if kr is not None:
        try:
            kr.delete_password(SERVICE, ACCOUNT)
        except Exception:
            pass
    return True


def available():
    return os.name == "nt" or bool(_secret_tool()) or _keyring_module() is not None
