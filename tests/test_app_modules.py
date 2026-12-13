import os

import pytest
from fastapi.testclient import TestClient

from app import config, currency_utils, models
from app.expense_checks import validate_expense
from app.db import get_group, insert_group, list_expenses
from app.exceptions import swallow
from app.main import create_app
from app.notifications import format_summary
from app.settlement_engine import balances_for, settle


def test_config_paths(monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", "/tmp/x.db")
    assert config.database_path() == "/tmp/x.db"
    monkeypatch.setenv("SPLITBILL_CURRENCY", "INR")
    assert config.currency_label() == "INR"


def test_currency_utils():
    assert currency_utils.normalize_amount("12.50") == "12.50"
    assert currency_utils.as_money(12.5) == "12.50"
    assert currency_utils.as_money("9.00") == "9.00"
    assert currency_utils.round_rupees("10.00") == 10.0
    with pytest.raises(ValueError):
        currency_utils.normalize_amount("10.999")
    with pytest.raises(ValueError):
        currency_utils.normalize_amount(5)
    with pytest.raises(ValueError):
        currency_utils.to_float("not-money")
    with pytest.raises(ValueError):
        currency_utils.to_float(None)


def test_models_payloads():
    group = models.group_payload(1, "G", ["A"])
    assert group["id"] == 1
    expense = models.expense_payload(2, "A", "1.00", "d", ["A"])
    assert expense["amount"] == "1.00"
    transfer = models.transfer_payload("A", "B", "1.00")
    assert transfer["to"] == "B"


def test_swallow_maps_errors():
    @swallow
    def boom(kind):
        if kind == "missing":
            raise LookupError("missing")
        if kind == "type":
            raise TypeError("bad type")
        raise ValueError("amount")

    assert boom("missing").status_code == 404
    assert boom("bad").status_code == 422
    assert boom("type").status_code == 422


def test_db_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "unit.db"))
    group_id = insert_group("G", ["O'Brien"])
    row = get_group(group_id)
    assert row["participants"] == ["O'Brien"]
    assert get_group(9999) is None


def test_settle_engine_direct():
    expenses = [
        {
            "payer": "Asha",
            "amount": "100.00",
            "participants": ["Dev", "Rhea", "Asha"],
        }
    ]
    transfers = settle(expenses, ["Dev", "Rhea", "Asha"])
    by_from = {t["from"]: t["amount"] for t in transfers}
    assert by_from["Dev"] == "34.00"
    balances = balances_for(expenses, ["Dev", "Rhea", "Asha"])
    assert balances["Asha"] > 0


def test_format_summary():
    text = format_summary("Trip", [{"from": "A", "to": "B", "amount": "1.00"}])
    assert "Trip" in text
    assert format_summary("Trip", []) == "Trip is settled"


def test_summary_route(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "sum.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "50.00", "description": "cab"},
    )
    response = client.get(f"/groups/{group_id}/summary")
    assert response.status_code == 200
    assert "Trip" in response.json()["summary"]


def test_list_expenses_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "empty.db"))
    group_id = insert_group("G", ["A"])
    assert list_expenses(group_id) == []


def test_validate_expense_branches():
    members = ["Asha", "Dev"]
    body = {
        "payer": "Asha",
        "amount": "10.00",
        "description": "ok",
        "participants": ["Asha", "Dev"],
    }
    assert validate_expense(body, members)[0] == "Asha"
    with pytest.raises(ValueError):
        validate_expense([], members)
    with pytest.raises(ValueError):
        validate_expense({"payer": "", "amount": "1.00"}, members)
    with pytest.raises(ValueError):
        validate_expense({"payer": "Asha", "amount": "0.00"}, members)
    with pytest.raises(ValueError):
        validate_expense({"payer": "Asha", "amount": "1.00", "description": 9}, members)
    with pytest.raises(ValueError):
        validate_expense({"payer": "Asha", "amount": "1.00", "participants": []}, members)
    with pytest.raises(ValueError):
        validate_expense(
            {"payer": "Asha", "amount": "1.00", "participants": ["Ghost"]},
            members,
        )
    with pytest.raises(ValueError):
        validate_expense(
            {"payer": "Asha", "amount": "1.00", "participants": ["Asha", "Asha"]},
            members,
        )
    with pytest.raises(ValueError):
        validate_expense(
            {"payer": "Asha", "amount": "1.00", "participants": [1]},
            members,
        )
    with pytest.raises(ValueError):
        validate_expense(
            {"payer": "Asha", "amount": "1.00", "participants": ["   "]},
            members,
        )


def test_read_group_404(tmp_path, monkeypatch):
    client = TestClient(create_app())
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "g.db"))
    assert client.get("/groups/40404").status_code == 404


def test_summary_missing_group_404(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "s.db"))
    client = TestClient(create_app())
    assert client.get("/groups/12345/summary").status_code == 404


def test_require_name_rejects_non_dict():
    from app.routes_groups import _require_name

    with pytest.raises(ValueError):
        _require_name("not-a-dict")