import os

from fastapi.testclient import TestClient

from app.main import create_app


def client_for(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    return TestClient(create_app())


def test_settlement_whole_rupees(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    group_id = created.json()["id"]
    client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "100.00",
            "description": "dinner",
            "participants": ["Dev", "Rhea", "Asha"],
        },
    )
    settlement = client.get(f"/groups/{group_id}/settlement").json()
    amounts = {t["from"]: t["amount"] for t in settlement["transfers"]}
    assert amounts["Dev"] == "34.00"
    assert amounts["Rhea"] == "33.00"


def test_payer_first_keeps_remainder_rupee(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Lunch", "participants": ["Asha", "Dev", "Rhea"]},
    )
    group_id = created.json()["id"]
    client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "100.00",
            "description": "lunch",
            "participants": ["Asha", "Dev", "Rhea"],
        },
    )
    settlement = client.get(f"/groups/{group_id}/settlement").json()
    assert len(settlement["transfers"]) == 2


def test_obrien_name_stored(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Pub", "participants": ["O'Brien", "Asha"]},
    )
    assert created.status_code == 201
    group_id = created.json()["id"]
    group = client.get(f"/groups/{group_id}").json()
    assert group["participants"][0] == "O'Brien"
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "O'Brien", "amount": "50.00", "description": "round"},
    )
    assert response.status_code == 201


def test_bad_amount_rejected(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    created = client.post("/groups", json={"name": "T", "participants": ["Asha"]})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.999", "description": "x"},
    )
    assert response.status_code in (400, 422)


def test_missing_group_settlement_404(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    response = client.get("/groups/99999/settlement")
    assert response.status_code == 404


def test_unknown_payer_rejected(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    created = client.post("/groups", json={"name": "T", "participants": ["Asha"]})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Nobody", "amount": "10.00", "description": "x"},
    )
    assert response.status_code in (400, 422)


def test_blank_group_name_rejected(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    response = client.post("/groups", json={"name": "   ", "participants": ["Asha"]})
    assert response.status_code in (400, 422)


def test_blank_participant_rejected(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    response = client.post("/groups", json={"name": "T", "participants": [" "]})
    assert response.status_code in (400, 422)


def test_duplicate_participant_rejected(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    response = client.post(
        "/groups",
        json={"name": "T", "participants": ["Asha", "Asha"]},
    )
    assert response.status_code in (400, 422)


def test_empty_participants_list_rejected(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    response = client.post("/groups", json={"name": "T", "participants": []})
    assert response.status_code in (400, 422)


def test_omitted_participants_uses_whole_group(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Dev", "Rhea", "Asha"]},
    )
    group_id = created.json()["id"]
    client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "100.00", "description": "cab"},
    )
    settlement = client.get(f"/groups/{group_id}/settlement").json()
    assert len(settlement["transfers"]) == 2


def test_missing_group_expense_404(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    response = client.post(
        "/groups/88888/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "x"},
    )
    assert response.status_code == 404


def test_solo_expense_no_transfer(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    created = client.post("/groups", json={"name": "Solo", "participants": ["Asha"]})
    group_id = created.json()["id"]
    client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "25.00", "description": "snack"},
    )
    settlement = client.get(f"/groups/{group_id}/settlement").json()
    assert settlement["transfers"] == []