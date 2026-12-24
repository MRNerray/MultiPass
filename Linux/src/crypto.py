"""Шифрование сейфа MultiPass.

Формат 4 (magic MPV4/MPX4/MPJ3): заголовок
  magic (4) | kdf_id (1 = scrypt) | log2(N) (1) | r (1) | p (1) | salt (16) | nonce (12)
  | ciphertext (AES-256-GCM, тег 16 байт в конце)
Параметры KDF хранятся в заголовке и аутентифицируются как associated data,
поэтому их можно поднимать в новых версиях без смены формата.
По умолчанию scrypt N=2^17, r=8, p=1 (~128 МБ памяти).

Старые форматы 3 (MPV3/MPX3/MPJ2, N=2^15) и 2 (MPV2/MPX2/MPJ1, HMAC) читаются
и автоматически пересохраняются в формате 4 при загрузке.
"""
import hashlib
import hmac
import os
import secrets
import time

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC_VAULT, MAGIC_EXPORT = b"MPV4", b"MPX4"
V3_MAGIC = {b"MPV4": b"MPV3", b"MPX4": b"MPX3", b"MPJ3": b"MPJ2"}
V2_MAGIC = {b"MPV3": b"MPV2", b"MPX3": b"MPX2", b"MPJ2": b"MPJ1"}
SALT_SIZE = 16
NONCE_SIZE = 12
TAG_SIZE = 16
PARAM_SIZE = 4
HEADER = PARAM_SIZE + SALT_SIZE + NONCE_SIZE + TAG_SIZE

KDF_SCRYPT = 1
SCRYPT_LOG_N = 17
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_MAXMEM = 256 * 1024 * 1024

_V3_LOG_N = 15
_V3_R = 8
_V3_P = 1
_V3_MAXMEM = 64 * 1024 * 1024


def _log_corrupt(message):
    try:
        from paths import DATA
        os.makedirs(DATA, exist_ok=True)
        with open(os.path.join(DATA, "crypto_errors.log"), "a", encoding="utf-8") as f:
            f.write("%s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), message))
    except Exception:
        pass


def _kdf(password, salt, log_n, r, p, maxmem=None):
    n = 1 << int(log_n)
    if maxmem is None:
        maxmem = max(SCRYPT_MAXMEM, 128 * int(r) * n + 64 * 1024 * 1024)
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=int(r),
        p=int(p),
        dklen=32,
        maxmem=maxmem,
    )


def _seal(password, data, magic):
    salt = secrets.token_bytes(SALT_SIZE)
    nonce = secrets.token_bytes(NONCE_SIZE)
    params = bytes([KDF_SCRYPT, SCRYPT_LOG_N, SCRYPT_R, SCRYPT_P])
    header = magic + params + salt + nonce
    key = _kdf(password, salt, SCRYPT_LOG_N, SCRYPT_R, SCRYPT_P)
    cipher = AESGCM(key).encrypt(nonce, data, header)
    return header + cipher


def _decrypt_v3(password, blob, magic):
    pos = len(magic)
    if len(blob) < pos + SALT_SIZE + NONCE_SIZE + TAG_SIZE:
        return None, "corrupt"
    salt = blob[pos:pos + SALT_SIZE]
    nonce = blob[pos + SALT_SIZE:pos + SALT_SIZE + NONCE_SIZE]
    cipher = blob[pos + SALT_SIZE + NONCE_SIZE:]
    key = _kdf(password, salt, _V3_LOG_N, _V3_R, _V3_P, _V3_MAXMEM)
    return AESGCM(key).decrypt(nonce, cipher, magic), "ok"


def _decrypt_checked(password, blob, magic):
    """Возвращает (plaintext | None, reason): ok / bad_password / corrupt / format."""
    try:
        if blob.startswith(magic):
            if len(blob) < len(magic) + HEADER:
                return None, "corrupt"
            pos = len(magic)
            kdf_id, log_n, r, p = blob[pos], blob[pos + 1], blob[pos + 2], blob[pos + 3]
            if kdf_id != KDF_SCRYPT or not (10 <= log_n <= 22) or not (1 <= r <= 64) or not (1 <= p <= 16):
                return None, "corrupt"
            salt = blob[pos + PARAM_SIZE:pos + PARAM_SIZE + SALT_SIZE]
            nonce = blob[pos + PARAM_SIZE + SALT_SIZE:pos + PARAM_SIZE + SALT_SIZE + NONCE_SIZE]
            cipher = blob[pos + PARAM_SIZE + SALT_SIZE + NONCE_SIZE:]
            header = blob[:pos + PARAM_SIZE + SALT_SIZE + NONCE_SIZE]
            key = _kdf(password, salt, log_n, r, p)
            return AESGCM(key).decrypt(nonce, cipher, header), "ok"
        v3 = V3_MAGIC.get(magic)
        if v3 and blob.startswith(v3):
            return _decrypt_v3(password, blob, v3)
        v2 = V2_MAGIC.get(v3) if v3 else None
        if v2 and blob.startswith(v2):
            data = _open_legacy(password, blob, v2)
            return (data, "ok") if data is not None else (None, "bad_password")
        return None, "format"
    except InvalidTag:
        return None, "bad_password"
    except Exception as exc:
        _log_corrupt("damaged blob (%s): %s" % (magic.decode("ascii", "ignore"), exc))
        return None, "corrupt"


def _open_with_reason(password, blob, magic):
    return _decrypt_checked(password, blob, magic)


def _open(password, blob, magic):
    data, _reason = _decrypt_checked(password, blob, magic)
    return data


# --- чтение устаревшего формата 2 (только для миграции) ---------------------

def _legacy_keys(password, salt):
    key = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=1, dklen=64, maxmem=64 * 1024 * 1024)
    return key[:32], key[32:]


def _legacy_crypt(data, key, nonce):
    stream, counter = bytearray(), 0
    while len(stream) < len(data):
        stream += hmac.new(key, b"mp-ks" + nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest()
        counter += 1
    return bytes(a ^ b for a, b in zip(data, stream))


def _open_legacy(password, blob, magic):
    try:
        if not blob.startswith(magic) or len(blob) < len(magic) + 64:
            return None
        pos = len(magic)
        salt = blob[pos:pos + 16]
        nonce = blob[pos + 16:pos + 32]
        tag = blob[pos + 32:pos + 64]
        cipher = blob[pos + 64:]
        enc_key, mac_key = _legacy_keys(password, salt)
        expected = hmac.new(mac_key, magic + salt + nonce + cipher, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            return None
        return _legacy_crypt(cipher, enc_key, nonce)
    except Exception:
        return None
