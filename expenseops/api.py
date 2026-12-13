from __future__ import annotations

import os
from dataclasses import asdict
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .engine import ExpenseEngine
from .extract import parse_receipt
from .policy import PolicyBook
from .store import Store

app = FastAPI(title="ExpenseOps", version="0.1.0")
store = Store(os.getenv("EXPENSEOPS_DB", "expenseops.db"))
engine = ExpenseEngine(PolicyBook.from_default(), store)


class ExpenseRequest(BaseModel):
    text: str = Field(min_length=1, description="Plain-text receipt contents")


class ReviewRequest(BaseModel):
    action: Literal["approve", "deny"]
    reviewer: str = Field(min_length=1)
    note: str = ""


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/expenses", status_code=201)
def create_expense(payload: ExpenseRequest) -> dict:
    receipt = parse_receipt(payload.text)
    result = engine.process(receipt)
    return {
        "expense_id": result.expense_id,
        "receipt": asdict(result.receipt),
        "decision": asdict(result.decision),
    }


@app.get("/expenses")
def list_expenses(limit: int = 50) -> list[dict]:
    return store.list_expenses(limit=limit)


@app.get("/expenses/{expense_id}")
def get_expense(expense_id: int) -> dict:
    expense = store.get_expense(expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="expense not found")
    return expense


@app.post("/expenses/{expense_id}/review")
def review_expense(expense_id: int, payload: ReviewRequest) -> dict:
    try:
        return engine.review(
            expense_id,
            action=payload.action,
            reviewer=payload.reviewer,
            note=payload.note,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/audit")
def audit(expense_id: int | None = None) -> list[dict]:
    return store.list_audit(expense_id=expense_id)
