from app.currency_utils import as_money, round_rupees
from app.models import transfer_payload


def _shares_for_amount(amount, participants):
    total_rupees = int(round(round_rupees(amount)))
    n = len(participants)
    base = total_rupees // n
    remainder = total_rupees % n
    shares = []
    for index in range(n):
        shares.append(float(base + (1 if index < remainder else 0)))
    return shares


def balances_for(expenses, members):
    balances = {member: 0.0 for member in members}
    for expense in expenses:
        amount = round_rupees(expense["amount"])
        participants = expense["participants"] or list(members)
        shares = _shares_for_amount(amount, participants)
        payer = expense["payer"]
        balances[payer] = round(balances[payer] + amount, 2)
        for person, share in zip(participants, shares, strict=True):
            balances[person] = round(balances[person] - share, 2)
    return balances


def settle(expenses, members):
    balances = balances_for(expenses, members)
    debtors = sorted(
        ((round(-amount, 2), name) for name, amount in balances.items() if amount < -0.001)
    )
    creditors = sorted(
        ((round(amount, 2), name) for name, amount in balances.items() if amount > 0.001)
    )
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = round(min(owed, due), 2)
        amount_str = as_money(paid)
        transfers.append(transfer_payload(debtor, creditor, amount_str))
        owed = round(owed - paid, 2)
        due = round(due - paid, 2)
        debtors[i] = (owed, debtor)
        creditors[j] = (due, creditor)
        if owed <= 0:
            i += 1
        if due <= 0:
            j += 1
    return transfers