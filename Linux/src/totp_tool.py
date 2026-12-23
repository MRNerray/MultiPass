import base64
import hashlib
import hmac
import struct
import time
from urllib.parse import parse_qs, urlparse


def _decode_base32(secret_text):
    s = "".join(str(secret_text or "").split()).replace("-", "").upper()
    if not s:
        return None
    pad = (-len(s)) % 8
    try:
        raw = base64.b32decode(s + "=" * pad, casefold=True)
    except Exception:
        return None
    return raw, s


def parse_secret(raw):
    """Возвращает dict(secret, digits, period, algorithm) или None."""
    text = (raw or "").strip()
    if not text:
        return None
    digits, period, algorithm = 6, 30, "sha1"
    if text.lower().startswith("otpauth://"):
        try:
            parsed = urlparse(text)
            params = parse_qs(parsed.query)
            secret = (params.get("secret") or [""])[0]
            digits = int((params.get("digits") or ["6"])[0])
            period = int((params.get("period") or ["30"])[0])
            algorithm = (params.get("algorithm") or ["sha1"])[0].lower()
        except Exception:
            return None
    else:
        secret = text
    if digits not in (6, 7, 8):
        return None
    if not (1 <= period <= 300):
        return None
    if algorithm not in ("sha1", "sha256", "sha512"):
        return None
    decoded = _decode_base32(secret)
    if decoded is None:
        return None
    return {"secret": decoded[1], "digits": digits, "period": period, "algorithm": algorithm}


def generate_code(raw, at=None):
    info = parse_secret(raw)
    if info is None:
        return None
    raw_secret, _ = _decode_base32(info["secret"])
    counter = int((time.time() if at is None else at) // info["period"])
    digest = getattr(hashlib, info["algorithm"])
    mac = hmac.new(raw_secret, struct.pack(">Q", counter), digest).digest()
    offset = mac[-1] & 0x0F
    value = struct.unpack(">I", mac[offset:offset + 4])[0] & 0x7FFFFFFF
    code = str(value % (10 ** info["digits"])).zfill(info["digits"])
    remaining = info["period"] - int((time.time() if at is None else at) % info["period"])
    return {"code": code, "remaining": remaining, "period": info["period"], "digits": info["digits"]}
