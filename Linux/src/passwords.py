import math
import secrets
import string

from zxcvbn import zxcvbn

from wordlist import WORDS

LEVEL_BARS = {"Низкий": 1, "Средний": 2, "Высокий": 3, "Легенда": 4}
_LEVEL_KEYS = ["low", "low", "medium", "high", "legend"]
_LEVEL_BAR_BY_KEY = {"low": 1, "medium": 2, "high": 3, "legend": 4}

UPPER = "ABCDEFGHJKLMNPQRSTUVWXYZ"
LOWER = "abcdefghijkmnopqrstuvwxyz"
DIGITS = "23456789"
SYMBOLS = "!@#$%&*?-+="
SIMILAR = set("Il1O0o")

MIN_MASTER_LENGTH = 10
MIN_MASTER_SCORE = 3
DEFAULT_PASSPHRASE_WORDS = 6


def master_password_problem(password):
    """Возвращает '' если мастер-пароль подходит, иначе 'short' или 'weak'."""
    if not password or len(password) < MIN_MASTER_LENGTH:
        return "short"
    if zxcvbn(password)["score"] < MIN_MASTER_SCORE:
        return "weak"
    return ""


def passphrase_entropy(words_count, digits_tail=False):
    bits = int(words_count) * math.log2(max(2, len(WORDS)))
    if digits_tail:
        bits += math.log2(100)
    return round(bits, 1)


def strength_key(password):
    return _LEVEL_KEYS[zxcvbn(password)["score"]]


def strength_bars(key):
    return _LEVEL_BAR_BY_KEY.get(key, 1)


def strength_level(password):
    return ["Низкий", "Низкий", "Средний", "Высокий", "Легенда"][zxcvbn(password)["score"]]


def _charset(upper, lower, digits, symbols, exclude_similar=False):
    groups = []
    if lower:
        groups.append(LOWER)
    if upper:
        groups.append(UPPER)
    if digits:
        groups.append(DIGITS)
    if symbols:
        groups.append(SYMBOLS)
    if not groups:
        groups = [LOWER, DIGITS]
    if exclude_similar:
        groups = ["".join(c for c in g if c not in SIMILAR) or g for g in groups]
    return groups


def generate_by_options(options=None, master=None):
    opts = dict(options or {})
    preset = opts.get("preset", "strong")
    rng = secrets.SystemRandom()

    def _clean(value):
        return value if value != master else None

    if preset == "pin":
        length = max(4, min(12, int(opts.get("length") or 6)))
        value = "".join(rng.choice("0123456789") for _ in range(length))
        return _clean(value) or generate_by_options({"preset": "pin", "length": length}, master)
    if preset == "passphrase":
        count = max(3, min(10, int(opts.get("words") or DEFAULT_PASSPHRASE_WORDS)))
        sep = str(opts.get("separator") or "-")[:4]
        capitalize = bool(opts.get("capitalize", False))
        words = []
        for _ in range(count):
            word = rng.choice(WORDS)
            if capitalize:
                word = word[:1].upper() + word[1:]
            words.append(word)
        value = sep.join(words)
        if opts.get("digits_tail"):
            value += str(rng.randint(0, 99))
        return _clean(value) or generate_by_options({"preset": "passphrase", "words": count, "separator": sep, "capitalize": capitalize, "digits_tail": bool(opts.get("digits_tail"))}, master)

    if preset == "strong":
        length, flags = 16, (True, True, True, True, False)
    elif preset == "easy":
        length, flags = 16, (True, True, True, False, True)
        length = int(opts.get("length") or length)
    else:
        length = int(opts.get("length") or 16)
        flags = (
            bool(opts.get("upper", True)),
            bool(opts.get("lower", True)),
            bool(opts.get("digits", True)),
            bool(opts.get("symbols", True)),
            bool(opts.get("exclude_similar", False)),
        )
    length = max(4, min(64, length))
    upper, lower, digits, symbols, exclude_similar = flags
    groups = _charset(upper, lower, digits, symbols, exclude_similar)
    required = [rng.choice(g) for g in groups]
    all_chars = "".join(groups)
    if len(required) > length:
        chars = required[:length]
    else:
        chars = required + [rng.choice(all_chars) for _ in range(length - len(required))]
    rng.shuffle(chars)
    value = "".join(chars)
    if value == master:
        return generate_by_options(opts, master)
    return value


def generate_password(length=16, master=None):
    return generate_by_options({"preset": "custom", "length": length}, master)
