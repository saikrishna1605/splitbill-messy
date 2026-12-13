from app.currency_utils import normalize_amount


def _require_dict(payload):
    if not isinstance(payload, dict):
        raise ValueError("body")


def _require_payer(payload, members):
    payer = payload.get("payer")
    if not isinstance(payer, str) or not payer.strip():
        raise ValueError("payer")
    if payer not in members:
        raise ValueError("payer")
    return payer


def _require_amount(payload):
    return normalize_amount(payload.get("amount"))


def _require_description(payload):
    description = payload.get("description") or ""
    if not isinstance(description, str):
        raise ValueError("description")
    return description.strip()


def _require_participants(payload, members):
    chosen = payload.get("participants")
    if chosen is None:
        return list(members)
    if not isinstance(chosen, list) or len(chosen) == 0:
        raise ValueError("participants")
    cleaned = []
    for person in chosen:
        if not isinstance(person, str):
            raise ValueError("participant")
        if person.strip() == "":
            raise ValueError("participant")
        if person not in members:
            raise ValueError("participant")
        if person in cleaned:
            raise ValueError("duplicate")
        cleaned.append(person)
    return cleaned


def validate_expense(payload, members):
    _require_dict(payload)
    payer = _require_payer(payload, members)
    amount = _require_amount(payload)
    description = _require_description(payload)
    participants = _require_participants(payload, members)
    return payer, amount, description, participants