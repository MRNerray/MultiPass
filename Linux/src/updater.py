"""Проверка подписанных обновлений MultiPass.

Манифест — JSON: {"version": "...", "url": "https://...", "sha256": "<hex>", "signature": "<base64>"}
Подпись Ed25519 над строкой "version|url|sha256". Файл обновления обязан
совпасть по SHA-256; без корректной подписи установка отклоняется.
"""
import base64
import hashlib
import json
import os
import secrets
import tempfile
import urllib.request

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from paths import DATA

PUBLIC_KEY_PEM = b"""-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEArq5q3qcwYo4xxGGrKEePdsXVAE2GUOvi2nBZKF/fEsQ=
-----END PUBLIC KEY-----
"""
PRIVATE_KEY_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "update-signing-private.pem")
MAX_UPDATE_BYTES = 300 * 1024 * 1024


def _canonical(version, url, sha256):
    return ("%s|%s|%s" % (str(version), str(url), str(sha256).lower())).encode("utf-8")


def load_public_key(pem=None):
    raw = pem if pem is not None else PUBLIC_KEY_PEM
    return serialization.load_pem_public_key(raw)


def verify_manifest(manifest_path, version=None, public_key_pem=None):
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as exc:
        return {"ok": False, "error": "Не удалось прочитать манифест: %s" % exc}
    if not isinstance(data, dict):
        return {"ok": False, "error": "Манифест должен быть JSON-объектом."}
    for key in ("version", "url", "sha256", "signature"):
        if not isinstance(data.get(key), str) or not data.get(key).strip():
            return {"ok": False, "error": "В манифесте нет поля %s." % key}
    sha = data["sha256"].strip().lower()
    if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
        return {"ok": False, "error": "Некорректный SHA-256 в манифесте."}
    url = data["url"].strip()
    if not url.lower().startswith("https://"):
        return {"ok": False, "error": "URL обновления должен начинаться с https://."}
    if version is not None and str(data["version"]).strip() == str(version).strip():
        return {"ok": False, "error": "Установлена эта же версия.", "same": True}
    try:
        sig = base64.b64decode(data["signature"], validate=True)
        load_public_key(public_key_pem).verify(sig, _canonical(data["version"], url, sha))
    except (InvalidSignature, ValueError, Exception):
        return {"ok": False, "error": "Подпись манифеста недействительна."}
    return {"ok": True, "manifest": {"version": data["version"].strip(), "url": url, "sha256": sha}}


def verify_file(path, sha256):
    try:
        h = hashlib.sha256()
        size = 0
        with open(path, "rb") as f:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_UPDATE_BYTES:
                    return {"ok": False, "error": "Файл обновления слишком большой."}
                h.update(chunk)
        actual = h.hexdigest()
        if actual.lower() != str(sha256).lower():
            return {"ok": False, "error": "SHA-256 файла не совпадает с манифестом."}
        return {"ok": True, "size": size, "sha256": actual}
    except OSError as exc:
        return {"ok": False, "error": "Не удалось прочитать файл: %s" % exc}


def download_verified(manifest, target_dir=None):
    """Скачивает файл по HTTPS, проверяет SHA-256 и возвращает путь."""
    url = manifest.get("url", "")
    if not str(url).lower().startswith("https://"):
        return {"ok": False, "error": "Разрешены только HTTPS-обновления."}
    target_dir = target_dir or os.path.join(DATA, "updates")
    os.makedirs(target_dir, exist_ok=True)
    name = os.path.basename(url.split("?")[0]) or "MultiPass-Setup.exe"
    target = os.path.join(target_dir, "%s-%s" % (manifest.get("version", "new"), name))
    tmp = target + ".part"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MultiPass/1.3.0"})
        with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as f:
            total = 0
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPDATE_BYTES:
                    raise ValueError("update too big")
                f.write(chunk)
        check = verify_file(tmp, manifest.get("sha256", ""))
        if not check.get("ok"):
            try:
                os.remove(tmp)
            except OSError:
                pass
            return check
        os.replace(tmp, target)
        return {"ok": True, "path": target, "sha256": check["sha256"]}
    except Exception as exc:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        return {"ok": False, "error": "Ошибка загрузки: %s" % exc}


def sign_manifest(version, url, sha256, private_key_path=None):
    key_path = private_key_path or PRIVATE_KEY_PATH
    with open(key_path, "rb") as f:
        key = serialization.load_pem_private_key(f.read(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("Нужен Ed25519 private key")
    sig = key.sign(_canonical(version, url, sha256))
    return {"version": version, "url": url, "sha256": sha256.lower(),
            "signature": base64.b64encode(sig).decode("ascii")}
