import hashlib
import hmac
import secrets

MAGIC_VAULT, MAGIC_EXPORT, HEADER = b"MPV2", b"MPX2", 64


def _keys(password, salt):
    key = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=1, dklen=64, maxmem=64 * 1024 * 1024)
    return key[:32], key[32:]


def _crypt(data, key, nonce):
    stream, counter = bytearray(), 0
    while len(stream) < len(data):
        stream += hmac.new(key, b"mp-ks" + nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest()
        counter += 1
    return bytes(a ^ b for a, b in zip(data, stream))


def _seal(password, data, magic):
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(16)
    enc_key, mac_key = _keys(password, salt)
    cipher = _crypt(data, enc_key, nonce)
    tag = hmac.new(mac_key, magic + salt + nonce + cipher, hashlib.sha256).digest()
    return magic + salt + nonce + tag + cipher


def _open(password, blob, magic):
    try:
        if not blob.startswith(magic) or len(blob) < len(magic) + HEADER:
            return None
        pos = len(magic)
        salt, nonce, tag, cipher = blob[pos:pos + 16], blob[pos + 16:pos + 32], blob[pos + 32:pos + 64], blob[pos + 64:]
        enc_key, mac_key = _keys(password, salt)
        expected = hmac.new(mac_key, magic + salt + nonce + cipher, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            return None
        return _crypt(cipher, enc_key, nonce)
    except Exception:
        return None
