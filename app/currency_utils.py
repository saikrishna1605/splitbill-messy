import re

_AMOUNT_RE = re.compile(r"^\d+\.\d{2}$")


def normalize_amount(raw):
    if not isinstance(raw, str):
        raise ValueError("amount")
    text = raw.strip().replace("Rs", "").replace("₹", "").strip()
    if not _AMOUNT_RE.fullmatch(text):
        raise ValueError("amount")
    value = float(text)
    if value <= 0:
        raise ValueError("amount")
    return text


def to_float(value):
    if isinstance(value, str):
        cleaned = value.strip().replace("Rs", "").replace("₹", "")
        try:
            return float(cleaned)
        except ValueError:
            raise ValueError("amount") from None
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError("amount") from None


def round_rupees(value):
    return round(to_float(value), 2)


def as_money(value):
    if isinstance(value, str):
        number = round_rupees(value)
    else:
        number = round(float(value), 2)
    return f"{number:.2f}"