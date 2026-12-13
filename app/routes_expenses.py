from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.db import get_group, insert_expense, list_expenses
from app.exceptions import swallow
from app.expense_checks import validate_expense
from app.models import expense_payload
from app.notifications import format_summary
from app.settlement_engine import settle

router = APIRouter()


@router.post("/groups/{group_id}/expenses")
@swallow
def post_expense(group_id: int, payload: dict):
    group = get_group(group_id)
    if group is None:
        raise LookupError("missing")
    payer, amount, description, participants = validate_expense(payload, group["participants"])
    expense_id = insert_expense(group_id, payer, amount, description, participants)
    body = expense_payload(expense_id, payer, amount, description, participants)
    return JSONResponse(status_code=201, content=body)


@router.get("/groups/{group_id}/settlement")
@swallow
def read_settlement(group_id: int):
    group = get_group(group_id)
    if group is None:
        raise LookupError("missing")
    expenses = list_expenses(group_id)
    return JSONResponse(content={"transfers": settle(expenses, group["participants"])})


@router.get("/groups/{group_id}/summary")
@swallow
def read_summary(group_id: int):
    group = get_group(group_id)
    if group is None:
        raise LookupError("missing")
    transfers = settle(list_expenses(group_id), group["participants"])
    return JSONResponse(content={"summary": format_summary(group["name"], transfers)})