"""Shamir Secret Sharing (2 из 3) над GF(256) + ключевой файл / recovery-коды."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time

from paths import DATA

# GF(256), полином 0x11B
def _mul(a, b):
    a, b, result = int(a) & 0xFF, int(b) & 0xFF, 0
    for _ in range(8):
        if b & 1:
            result ^= a
        high = a & 0x80
        a = (a << 1) & 0xFF
        if high:
            a ^= 0x1B
        b >>= 1
    return result & 0xFF


def _inv(a):
    a = int(a) & 0xFF
    if a == 0:
        raise ZeroDivisionError
    # a^254 в GF(256)
    result, base, exp = 1, a, 254
    while exp:
        if exp & 1:
            result = _mul(result, base)
        base = _mul(base, base)
        exp >>= 1
    return result


def _div(a, b):
    if int(b) & 0xFF == 0:
        raise ZeroDivisionError
    if int(a) & 0xFF == 0:
        return 0
    return _mul(a, _inv(b))


def split_secret(secret, threshold=2, shares=3, rng=None):
    """Возвращает список (x, bytes) для секрета (bytes)."""
    from secrets import randbelow
    if threshold != 2 or shares != 3:
        raise ValueError("Поддерживается только схема 2 из 3")
    secret = bytes(secret)
    if not secret:
        raise ValueError("Пустой секрет")
    x1, x2, x3 = 1, 2, 3
    coef = [randbelow(255) + 1 for _ in secret]
    def y(x, s, c):
        return s ^ _mul(c, x)
    return [
        (x1, bytes(y(x1, s, c) for s, c in zip(secret, coef))),
        (x2, bytes(y(x2, s, c) for s, c in zip(secret, coef))),
        (x3, bytes(y(x3, s, c) for s, c in zip(secret, coef))),
    ]


def combine_shares(shares):
    """Восстанавливает секрет по любым двум долям (x, bytes)."""
    if len(shares) < 2:
        raise ValueError("Нужны две доли")
    (x1, y1), (x2, y2) = shares[0], shares[1]
    if x1 == x2 or len(y1) != len(y2):
        raise ValueError("Некорректные доли")
    out = bytearray(len(y1))
    for i, (a, b) in enumerate(zip(y1, y2)):
        # f(0) = a * x2/(x2-x1) + b * x1/(x1-x2)
        d = x2 ^ x1
        c1 = _div(x2, d)
        c2 = _div(x1, d)
        out[i] = _mul(a, c1) ^ _mul(b, c2)
    return bytes(out)


def encode_share(x, data):
    raw = bytes([x]) + bytes(data)
    return "MPR1-" + base64.b32encode(raw).decode("ascii").rstrip("=")


def decode_share(text):
    s = str(text or "").strip()
    if not s.upper().startswith("MPR1-"):
        raise ValueError("Неверный код восстановления")
    s = s[5:].strip()
    pad = "=" * ((8 - len(s) % 8) % 8)
    raw = base64.b32decode(s.upper() + pad)
    if len(raw) < 2:
        raise ValueError("Короткий код восстановления")
    return raw[0], raw[1:]


def make_keyfile_blob(secret):
    """Ключевой файл: JSON с версией, секретом и контрольной суммой."""
    raw = bytes(secret)
    return {
        "format": "MultiPass keyfile v1",
        "secret": base64.b64encode(raw).decode("ascii"),
        "check": hashlib.sha256(b"MultiPass-keyfile|" + raw).hexdigest(),
    }


def write_keyfile(path, secret):
    payload = make_keyfile_blob(secret)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def read_keyfile(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or data.get("format") != "MultiPass keyfile v1":
        raise ValueError("Это не ключевой файл MultiPass")
    raw = base64.b64decode(data.get("secret", ""), validate=True)
    expected = hashlib.sha256(b"MultiPass-keyfile|" + raw).hexdigest()
    if not hmac.compare_digest(str(data.get("check", "")), expected):
        raise ValueError("Ключевой файл повреждён")
    return raw


def generate_second_factor():
    secret = secrets.token_bytes(32)
    shares = split_secret(secret, 2, 3)
    codes = [encode_share(x, y) for x, y in shares]
    return secret, codes


def combine_recovery(codes):
    return combine_shares([decode_share(c) for c in codes[:2]])


def factor_fingerprint(secret):
    return hashlib.sha256(b"MultiPass-factor-v1|" + bytes(secret)).hexdigest()


FACTOR_FILE = os.path.join(DATA, "factor.json")


def factor_required():
    try:
        with open(FACTOR_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return bool(isinstance(data, dict) and data.get("enabled"))
    except (OSError, ValueError):
        return False


def set_factor_enabled(enabled, fingerprint=""):
    os.makedirs(DATA, exist_ok=True)
    if enabled:
        payload = {"enabled": True, "fingerprint": str(fingerprint), "created": time.time()}
    else:
        payload = {"enabled": False}
    tmp = FACTOR_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp, FACTOR_FILE)
    return payload


def resolve_factor_spec(spec):
    """Принимает путь к ключевому файлу или строку/список из двух recovery-кодов."""
    if isinstance(spec, (list, tuple)):
        if len(spec) >= 2:
            return combine_recovery(list(spec)[:2])
        raise ValueError("Нужны два кода восстановления")
    text = str(spec or "").strip()
    if not text:
        raise ValueError("Пустой второй фактор")
    if os.path.isfile(text):
        return read_keyfile(text)
    codes = re.findall(r"MPR1-[A-Z2-7=]+", text.upper())
    if len(codes) >= 2:
        return combine_recovery(codes[:2])
    raise ValueError("Не найден ключевой файл или два кода MPR1")
