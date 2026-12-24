import base64
import email.utils
import os
import shutil
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

from paths import BACKUPS, VAULT_FILE, restrict_permissions


class _HttpsOnlyRedirect(urllib.request.HTTPRedirectHandler):
    """Запрещает перенаправления WebDAV на не-HTTPS адреса."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not str(newurl).lower().startswith("https://"):
            raise urllib.error.URLError("WebDAV: redirect to non-HTTPS URL is not allowed")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener():
    context = ssl.create_default_context()
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=context), _HttpsOnlyRedirect())


def _is_https_url(url):
    try:
        parts = urllib.parse.urlsplit(str(url or "").strip())
        return parts.scheme.lower() == "https" and bool(parts.netloc)
    except Exception:
        return False


def _t(tr, key, fallback, **params):
    if tr is not None:
        try:
            text = tr(key, **params)
            if text and text != key:
                return text
        except Exception:
            pass
    try:
        return fallback.format(**params) if params else fallback
    except Exception:
        return fallback


def _conflict_path(folder, prefix):
    os.makedirs(folder, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = os.path.join(folder, "%s-%s" % (prefix, stamp))
    path = base + ".dat"
    i = 1
    while os.path.exists(path):
        path = "%s-%d.dat" % (base, i)
        i += 1
    return path


def _save_conflict(folder, content, prefix="multipass.conflict"):
    path = _conflict_path(folder, prefix)
    with open(path, "wb") as f:
        f.write(content)
    restrict_permissions(path)
    return path


def _replace_vault(content, password):
    """Проверяет, что новые байты расшифровываются паролем, и заменяет локальный сейф."""
    import vault_core
    tmp = VAULT_FILE + ".sync.tmp"
    with open(tmp, "wb") as f:
        f.write(content)
    restrict_permissions(tmp)
    old = None
    if os.path.isfile(VAULT_FILE):
        with open(VAULT_FILE, "rb") as f:
            old = f.read()
    try:
        os.replace(tmp, VAULT_FILE)
        restrict_permissions(VAULT_FILE)
        entries = vault_core.load_entries(password)
        if entries is None:
            raise ValueError("wrong master password")
        return entries
    except Exception:
        if old is not None:
            with open(VAULT_FILE, "wb") as f:
                f.write(old)
            restrict_permissions(VAULT_FILE)
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def sync_folder(vault_file, remote_dir, password, tr=None):
    if not remote_dir:
        return {"error": _t(tr, "sync_error_folder_empty", "Sync folder is empty.")}
    os.makedirs(remote_dir, exist_ok=True)
    remote = os.path.join(remote_dir, "multipass.dat")
    local_exists = os.path.isfile(vault_file)
    local_m = os.path.getmtime(vault_file) if local_exists else 0
    local_bytes = b""
    if local_exists:
        with open(vault_file, "rb") as f:
            local_bytes = f.read()
    conflict = None
    if os.path.isfile(remote):
        remote_m = os.path.getmtime(remote)
        with open(remote, "rb") as f:
            remote_bytes = f.read()
        if local_exists and remote_bytes == local_bytes:
            return {"ok": True, "action": "none", "status": _t(tr, "sync_no_changes", "Synced: no changes")}
        if remote_m > local_m + 1.5:
            if local_exists:
                conflict = _save_conflict(remote_dir, local_bytes, "multipass.conflict")
            try:
                entries = _replace_vault(remote_bytes, password)
            except Exception as exc:
                return {"error": _t(tr, "sync_error_remote_open", "Could not open remote vault: {err}", err=exc), "conflict": conflict}
            status = _t(tr, "sync_downloaded_folder", "Received from sync folder")
            if conflict:
                status += " · " + _t(tr, "sync_conflict_local_saved", "local version saved: {name}", name=os.path.basename(conflict))
            return {"ok": True, "action": "downloaded", "entries": entries, "conflict": conflict, "status": status}
        # Локальная версия новее: сохраняем удалённую копию в конфликт перед загрузкой.
        if local_exists and remote_bytes != local_bytes:
            conflict = _save_conflict(remote_dir, remote_bytes, "multipass.conflict")
    if not os.path.isfile(vault_file):
        return {"error": _t(tr, "sync_error_local_missing", "Local vault not found.")}
    tmp = remote + ".tmp"
    shutil.copy2(vault_file, tmp)
    restrict_permissions(tmp)
    os.replace(tmp, remote)
    status = _t(tr, "sync_uploaded_folder", "Sent to sync folder")
    if conflict:
        status += " · " + _t(tr, "sync_conflict_remote_saved", "remote version saved: {name}", name=os.path.basename(conflict))
    return {"ok": True, "action": "uploaded", "conflict": conflict, "status": status}


def _auth_header(user, password):
    token = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
    return {"Authorization": "Basic " + token}


def sync_webdav(vault_file, url, user, remote_password, master_password, tr=None):
    url = str(url or "").strip()
    if not _is_https_url(url):
        return {"error": _t(tr, "sync_error_https", "WebDAV requires HTTPS (https:// is mandatory).")}
    headers = _auth_header(user, remote_password)
    opener = _opener()
    local_exists = os.path.isfile(vault_file)
    local_m = os.path.getmtime(vault_file) if local_exists else 0
    local_bytes = b""
    if local_exists:
        with open(vault_file, "rb") as f:
            local_bytes = f.read()
    remote_content = None
    remote_m = 0
    etag = ""
    last_modified = ""
    try:
        req = urllib.request.Request(url, headers={**headers, "User-Agent": "MultiPass/1.2.2"}, method="GET")
        with opener.open(req, timeout=25) as resp:
            remote_content = resp.read()
            etag = resp.headers.get("ETag") or ""
            last_modified = resp.headers.get("Last-Modified") or ""
            if last_modified:
                try:
                    remote_m = email.utils.parsedate_to_datetime(last_modified).timestamp()
                except Exception:
                    remote_m = 0
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            return {"error": _t(tr, "sync_error_webdav_get", "WebDAV GET {code} error", code=exc.code)}
    except Exception as exc:
        if "non-HTTPS" in str(exc):
            return {"error": _t(tr, "sync_error_redirect", "WebDAV: redirect to non-HTTPS URL is not allowed.")}
        return {"error": _t(tr, "sync_error_generic", "WebDAV error: {err}", err=exc)}

    conflict = None
    put_headers = {}
    if remote_content is not None:
        if local_exists and remote_content == local_bytes:
            return {"ok": True, "action": "none", "status": _t(tr, "sync_no_changes", "Synced: no changes")}
        if remote_m and remote_m > local_m + 1.5:
            if local_exists:
                conflict = _save_conflict(BACKUPS, local_bytes, "multipass-webdav-conflict")
            try:
                entries = _replace_vault(remote_content, master_password)
            except Exception as exc:
                return {"error": _t(tr, "sync_error_remote_open", "Could not open remote vault: {err}", err=exc), "conflict": conflict}
            status = _t(tr, "sync_downloaded_webdav", "Received from WebDAV")
            if conflict:
                status += " · " + _t(tr, "sync_conflict_local_saved", "local version saved: {name}", name=os.path.basename(conflict))
            return {"ok": True, "action": "downloaded", "entries": entries, "conflict": conflict, "status": status}
        # Удалённая версия отличается. Сохраняем её в конфликт и не перезаписываем молча.
        conflict = _save_conflict(BACKUPS, remote_content, "multipass-webdav-remote-conflict")
        if not remote_m:
            return {"error": _t(tr, "sync_error_conflict_no_lm", "WebDAV: version conflict (no Last-Modified). Remote copy saved: {path}", path=conflict), "conflict": conflict}
        if etag:
            put_headers["If-Match"] = etag
        else:
            put_headers["If-Unmodified-Since"] = last_modified
    else:
        put_headers["If-None-Match"] = "*"

    try:
        req = urllib.request.Request(
            url, data=local_bytes, method="PUT",
            headers={**headers, "Content-Type": "application/octet-stream", "User-Agent": "MultiPass/1.2.2", **put_headers},
        )
        with opener.open(req, timeout=30) as resp:
            if resp.status >= 300:
                return {"error": _t(tr, "sync_error_webdav_put", "WebDAV PUT {code} error", code=resp.status), "conflict": conflict}
    except urllib.error.HTTPError as exc:
        if exc.code in (409, 412, 423):
            return {"error": _t(tr, "sync_error_conflict_put", "WebDAV: version conflict while saving. Remote copy: {path}", path=conflict or "—"), "conflict": conflict}
        return {"error": _t(tr, "sync_error_webdav_put", "WebDAV PUT {code} error", code=exc.code), "conflict": conflict}
    except Exception as exc:
        return {"error": _t(tr, "sync_error_generic", "WebDAV error: {err}", err=exc), "conflict": conflict}
    status = _t(tr, "sync_uploaded_webdav", "Sent to WebDAV")
    if conflict:
        status += " · " + _t(tr, "sync_conflict_remote_saved", "remote version saved: {name}", name=os.path.basename(conflict))
    return {"ok": True, "action": "uploaded", "conflict": conflict, "status": status}


def sync_vault(mode, path, user, remote_password, master_password, tr=None):
    if mode == "folder":
        return sync_folder(VAULT_FILE, path, master_password, tr=tr)
    if mode == "webdav":
        return sync_webdav(VAULT_FILE, path, user, remote_password, master_password, tr=tr)
    return {"error": _t(tr, "sync_disabled", "Sync is disabled.")}
