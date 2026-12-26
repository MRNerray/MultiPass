"""Шифрование сейфа MultiPass.

Формат 5 (magic MPV5/MPX5/MPJ4):
  magic (4) | kdf_id (1: 1=scrypt, 2=Argon2id) | a (1) | b (1) | c (1) | salt (16) | nonce (12)
  | ciphertext (AES-256-GCM, тег 16 байт в конце)
Для Argon2id: a = log2(memory KiB), b = iterations, c = lanes. Параметры
аутентифицируются как associated data. Для scrypt (старый v4): a=log2(N), b=r, c=p.
Форматы 4 (MPV4/MPX4/MPJ3), 3 (MPV3/MPX3/MPJ2) и 2 (MPV2/MPX2/MPJ1, HMAC)
читаются для прозрачной миграции в Argon2id.
"""
import base64
import hashlib
import hmac
import os
import secrets
import time

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

MAGIC_VAULT, MAGIC_EXPORT = b"MPV5", b"MPX5"
MAGIC_JOURNAL = b"MPJ4"
SALT_SIZE = 16
NONCE_SIZE = 12
TAG_SIZE = 16
PARAM_SIZE = 4
HEADER = PARAM_SIZE + SALT_SIZE + NONCE_SIZE + TAG_SIZE

# Старые magic для каждого нового типа файла.
_LEGACY_V4 = {MAGIC_VAULT: b"MPV4", MAGIC_EXPORT: b"MPX4", MAGIC_JOURNAL: b"MPJ3"}
_LEGACY_V3 = {MAGIC_VAULT: b"MPV3", MAGIC_EXPORT: b"MPX3", MAGIC_JOURNAL: b"MPJ2"}
_LEGACY_V2 = {MAGIC_VAULT: b"MPV2", MAGIC_EXPORT: b"MPX2", MAGIC_JOURNAL: b"MPJ1"}

KDF_SCRYPT = 1
KDF_ARGON2 = 2
SCRYPT_LOG_N = 17
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_MAXMEM = 256 * 1024 * 1024

ARGON2_LOG_MEM = 16          # 64 MiB
ARGON2_ITERATIONS = 2
ARGON2_LANES = 2
ARGON2_TARGET_SECONDS = 0.5
_ARGON2_CACHE = None
_SECOND_FACTOR = None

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


def _calibrate_argon2():
    """Подбирает iterations под скорость машины (цель ~0.5 с), кэширует в процессе."""
    global _ARGON2_CACHE
    if _ARGON2_CACHE is not None:
        return _ARGON2_CACHE
    started = time.perf_counter()
    Argon2id(salt=b"MultiPass-calib!", length=32, iterations=2, lanes=ARGON2_LANES,
             memory_cost=1 << ARGON2_LOG_MEM).derive(b"calibration")
    elapsed = max(0.01, time.perf_counter() - started)
    iterations = int(round(2 * ARGON2_TARGET_SECONDS / elapsed))
    iterations = max(1, min(8, iterations))
    _ARGON2_CACHE = (ARGON2_LOG_MEM, iterations, ARGON2_LANES)
    return _ARGON2_CACHE


def set_second_factor(secret):
    """Устанавливает/сбрасывает второй фактор для последующих seal/open."""
    global _SECOND_FACTOR
    _SECOND_FACTOR = bytes(secret) if secret else None


def has_second_factor():
    return _SECOND_FACTOR is not None


def _effective_password(password, legacy=False):
    """Формирует вход KDF: мастер-пароль + доменно-разделённый HMAC второго фактора.

    Формат v2: domain || len(master) || master || len(HMAC(secret, binding)) || HMAC.
    Старый формат (password + \\x1f + base64(secret)) поддерживается только для чтения
    существующих сейфов и не используется при новой записи.
    """
    base = str(password).encode("utf-8")
    if _SECOND_FACTOR is None:
        return bytearray(base)
    if legacy:
        return bytearray(base + b"\x1f" + base64.b64encode(_SECOND_FACTOR))
    tag = hmac.new(bytes(_SECOND_FACTOR), b"MultiPass second factor binding v2", hashlib.sha256).digest()
    domain = b"MultiPass KDF input v2\x00"
    out = bytearray(len(domain) + 4 + len(base) + 4 + len(tag))
    off = 0
    out[off:off + len(domain)] = domain
    off += len(domain)
    out[off:off + 4] = len(base).to_bytes(4, "big")
    off += 4
    out[off:off + len(base)] = base
    off += len(base)
    out[off:off + 4] = len(tag).to_bytes(4, "big")
    off += 4
    out[off:off + len(tag)] = tag
    return out


def _derive_argon2(password, salt, log_mem, iterations, lanes, legacy_factor=False):
    effective = _effective_password(password, legacy=legacy_factor)
    try:
        return bytearray(Argon2id(
            salt=salt,
            length=32,
            iterations=int(iterations),
            lanes=int(lanes),
            memory_cost=1 << int(log_mem),
        ).derive(effective))
    finally:
        _wipe(effective)


def _kdf(password, salt, log_n, r, p, maxmem=None):
    n = 1 << int(log_n)
    if maxmem is None:
        maxmem = max(SCRYPT_MAXMEM, 128 * int(r) * n + 64 * 1024 * 1024)
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=int(r), p=int(p),
                          dklen=32, maxmem=maxmem)


def _wipe(buf):
    """Best-effort затирание изменяемого буфера.

    Для bytearray используется ctypes.memset по адресу буфера, затем обнуление
    через индексы. Python не даёт абсолютных гарантий: копии строк/bytes и
    внутренние буферы библиотек (OpenSSL/Argon2) могут оставаться в памяти до
    перезаписи аллокатором. Поэтому все ключи и KDF-вход хранятся в bytearray.
    """
    if buf is None:
        return
    try:
        if isinstance(buf, bytearray) and len(buf) > 0:
            import ctypes
            ctypes.memset((ctypes.c_char * len(buf)).from_buffer(buf), 0, len(buf))
    except Exception:
        pass
    try:
        for i in range(len(buf)):
            buf[i] = 0
    except Exception:
        pass


def _seal(password, data, magic):
    salt = secrets.token_bytes(SALT_SIZE)
    nonce = secrets.token_bytes(NONCE_SIZE)
    log_mem, iterations, lanes = _calibrate_argon2()
    params = bytes([KDF_ARGON2, log_mem, iterations, lanes])
    header = magic + params + salt + nonce
    key = _derive_argon2(password, salt, log_mem, iterations, lanes)
    try:
        cipher = AESGCM(bytes(key)).encrypt(nonce, data, header)
    finally:
        _wipe(key)
    return header + cipher


def _decrypt_v4_header(password, blob, magic, legacy_factor=False):
    if len(blob) < len(magic) + HEADER:
        return None, "corrupt"
    pos = len(magic)
    kdf_id, p1, p2, p3 = blob[pos], blob[pos + 1], blob[pos + 2], blob[pos + 3]
    salt = blob[pos + PARAM_SIZE:pos + PARAM_SIZE + SALT_SIZE]
    nonce = blob[pos + PARAM_SIZE + SALT_SIZE:pos + PARAM_SIZE + SALT_SIZE + NONCE_SIZE]
    cipher = blob[pos + PARAM_SIZE + SALT_SIZE + NONCE_SIZE:]
    header = blob[:pos + PARAM_SIZE + SALT_SIZE + NONCE_SIZE]
    key = None
    try:
        if kdf_id == KDF_SCRYPT and 10 <= p1 <= 22 and 1 <= p2 <= 64 and 1 <= p3 <= 16:
            key = bytearray(_kdf(password, salt, p1, p2, p3))
        elif kdf_id == KDF_ARGON2 and 13 <= p1 <= 20 and 1 <= p2 <= 10 and 1 <= p3 <= 4:
            key = _derive_argon2(password, salt, p1, p2, p3, legacy_factor=legacy_factor)
        else:
            return None, "corrupt"
        return AESGCM(bytes(key)).decrypt(nonce, cipher, header), "ok"
    finally:
        _wipe(key)


def _decrypt_v4_with_fallback(password, blob, active_magic):
    try:
        data, reason = _decrypt_v4_header(password, blob, active_magic)
    except InvalidTag:
        data, reason = None, "bad_password"
    if (data is None and reason == "bad_password" and _SECOND_FACTOR is not None
            and len(blob) > len(active_magic) + 4
            and blob[len(active_magic)] == KDF_ARGON2):
        # Совместимость со старыми сейфами, где второй фактор дописывался строкой.
        try:
            data2, _reason2 = _decrypt_v4_header(password, blob, active_magic, legacy_factor=True)
        except InvalidTag:
            data2 = None
        if data2 is not None:
            return data2, "ok"
    return data, reason


def _decrypt_v3(password, blob, magic):
    pos = len(magic)
    if len(blob) < pos + SALT_SIZE + NONCE_SIZE + TAG_SIZE:
        return None, "corrupt"
    salt = blob[pos:pos + SALT_SIZE]
    nonce = blob[pos + SALT_SIZE:pos + SALT_SIZE + NONCE_SIZE]
    cipher = blob[pos + SALT_SIZE + NONCE_SIZE:]
    key = bytearray(_kdf(password, salt, _V3_LOG_N, _V3_R, _V3_P, _V3_MAXMEM))
    try:
        return AESGCM(bytes(key)).decrypt(nonce, cipher, magic), "ok"
    finally:
        _wipe(key)


def _decrypt_checked(password, blob, magic):
    """Возвращает (plaintext | None, reason): ok / bad_password / corrupt / format."""
    try:
        if blob.startswith(magic):
            return _decrypt_v4_with_fallback(password, blob, magic)
        v4 = _LEGACY_V4.get(magic)
        if v4 and blob.startswith(v4):
            return _decrypt_v4_with_fallback(password, blob, v4)
        v3 = _LEGACY_V3.get(magic)
        if v3 and blob.startswith(v3):
            return _decrypt_v3(password, blob, v3)
        v2 = _LEGACY_V2.get(magic)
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
    key = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=1, dklen=64,
                         maxmem=64 * 1024 * 1024)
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
