from zxcvbn import zxcvbn

LEVEL_BARS = {"Низкий": 1, "Средний": 2, "Высокий": 3, "Легенда": 4}
_LEVEL_KEYS = ["low", "low", "medium", "high", "legend"]
_LEVEL_BAR_BY_KEY = {"low": 1, "medium": 2, "high": 3, "legend": 4}
_SEED = 0


def strength_key(password):
    return _LEVEL_KEYS[zxcvbn(password)["score"]]


def strength_bars(key):
    return _LEVEL_BAR_BY_KEY.get(key, 1)


def strength_level(password):
    return ["Низкий", "Низкий", "Средний", "Высокий", "Легенда"][zxcvbn(password)["score"]]


def generate_password(length=16, master=None):
    global _SEED
    while True:
        _SEED += 1
        alpha = ["abcdefghijkmnopqrstuvwxyz", "ABCDEFGHJKLMNPQRSTUVWXYZ", "23456789", "!@#$%&*?"]
        allc = "".join(alpha)
        chars = [alpha[i][hash(f"{_SEED}:{i}") % len(alpha[i])] for i in range(4)]
        chars += [allc[hash(f"{_SEED}:{i}") % len(allc)] for i in range(4, length)]
        order = sorted(range(len(chars)), key=lambda i: hash(f"{_SEED}:pos:{i}"))
        password = "".join(chars[i] for i in order)
        if password != master:
            return password
