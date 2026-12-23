import base64
import email.utils
import os
import shutil
import time
import urllib.error
import urllib.request

from paths import VAULT_FILE


def _replace_vault(content, password):
    """Проверяет, что новые байты расшифровываются паролем, и заменяет локальный сейф."""
    import vault_core
    tmp = VAULT_FILE + ".sync.tmp"
    with open(tmp, "wb") as f:
        f.write(content)
    # временно проверяем через отдельный файл
    old = None
    if os.path.isfile(VAULT_FILE):
        with open(VAULT_FILE, "rb") as f:
            old = f.read()
    try:
        os.replace(tmp, VAULT_FILE)
        entries = vault_core.load_entries(password)
        if entries is None:
            raise ValueError("wrong master password")
        return entries
    except Exception:
        if old is not None:
            with open(VAULT_FILE, "wb") as f:
                f.write(old)
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def sync_folder(vault_file, remote_dir, password):
    if not remote_dir:
        return {"error": "Sync folder is empty"}
    os.makedirs(remote_dir, exist_ok=True)
    remote = os.path.join(remote_dir, "multipass.dat")
    local_m = os.path.getmtime(vault_file) if os.path.isfile(vault_file) else 0
    if os.path.isfile(remote):
        remote_m = os.path.getmtime(remote)
        if remote_m > local_m + 1.5:
            with open(remote, "rb") as f:
                content = f.read()
            entries = _replace_vault(content, password)
            return {"ok": True, "action": "downloaded", "entries": entries, "status": "Получено из папки синхронизации"}
    tmp = remote + ".tmp"
    shutil.copy2(vault_file, tmp)
    os.replace(tmp, remote)
    return {"ok": True, "action": "uploaded", "status": "Отправлено в папку синхронизации"}


def _auth_header(user, password):
    token = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
    return {"Authorization": "Basic " + token}


def sync_webdav(vault_file, url, user, remote_password, master_password):
    if not url.lower().startswith(("http://", "https://")):
        return {"error": "WebDAV URL must start with http:// or https://"}
    headers = _auth_header(user, remote_password)
    local_m = os.path.getmtime(vault_file) if os.path.isfile(vault_file) else 0
    remote_content = None
    remote_m = 0
    try:
        req = urllib.request.Request(url, headers={**headers, "User-Agent": "MultiPass/1.2.1"}, method="GET")
        with urllib.request.urlopen(req, timeout=25) as resp:
            remote_content = resp.read()
            lm = resp.headers.get("Last-Modified")
            if lm:
                try:
                    remote_m = email.utils.parsedate_to_datetime(lm).timestamp()
                except Exception:
                    remote_m = 0
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            return {"error": f"WebDAV GET {exc.code}"}
    except Exception as exc:
        return {"error": f"WebDAV: {exc}"}
    if remote_content and remote_m > local_m + 1.5:
        try:
            entries = _replace_vault(remote_content, master_password)
        except Exception as exc:
            return {"error": f"Remote vault cannot be opened: {exc}"}
        return {"ok": True, "action": "downloaded", "entries": entries, "status": "Получено из WebDAV"}
    try:
        with open(vault_file, "rb") as f:
            content = f.read()
        req = urllib.request.Request(url, data=content, headers={**headers, "Content-Type": "application/octet-stream", "User-Agent": "MultiPass/1.2.1"}, method="PUT")
        with urllib.request.urlopen(req, timeout=30) as resp:
            if resp.status >= 300:
                return {"error": f"WebDAV PUT {resp.status}"}
    except Exception as exc:
        return {"error": f"WebDAV: {exc}"}
    return {"ok": True, "action": "uploaded", "status": "Отправлено в WebDAV"}


def sync_vault(mode, path, user, remote_password, master_password):
    if mode == "folder":
        return sync_folder(VAULT_FILE, path, master_password)
    if mode == "webdav":
        return sync_webdav(VAULT_FILE, path, user, remote_password, master_password)
    return {"error": "Sync is off"}
