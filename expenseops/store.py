from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import Decision, Receipt


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: str | Path = "expenseops.db"):
        self.path = str(path)
        self.connection = sqlite3.connect(self.path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                merchant TEXT,
                total REAL,
                subtotal REAL,
                tax REAL,
                expense_date TEXT,
                category TEXT,
                currency TEXT NOT NULL DEFAULT 'USD',
                raw_text TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                policy_citation TEXT,
                confidence REAL NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                expense_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                actor TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (expense_id) REFERENCES expenses(id)
            );

            CREATE INDEX IF NOT EXISTS idx_expenses_fingerprint
            ON expenses (merchant, total, expense_date);
            """
        )
        self.connection.commit()

    def add_expense(self, receipt: Receipt, decision: Decision) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO expenses (
                merchant, total, subtotal, tax, expense_date, category,
                currency, raw_text, status, policy_citation, confidence, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                receipt.merchant,
                receipt.total,
                receipt.subtotal,
                receipt.tax,
                receipt.date,
                receipt.category,
                receipt.currency,
                receipt.raw_text,
                decision.status,
                decision.policy_citation,
                decision.confidence,
                utc_now(),
            ),
        )
        self.connection.commit()
        return int(cursor.lastrowid)

    def get_expense(self, expense_id: int) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
        return dict(row) if row else None

    def list_expenses(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM expenses ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]

    def find_duplicate(
        self,
        merchant: str | None,
        total: float | None,
        expense_date: str | None,
    ) -> dict[str, Any] | None:
        if not merchant or total is None or not expense_date:
            return None
        row = self.connection.execute(
            """
            SELECT * FROM expenses
            WHERE lower(merchant) = lower(?)
              AND abs(total - ?) < 0.01
              AND expense_date = ?
              AND status != 'denied'
            LIMIT 1
            """,
            (merchant.strip(), total, expense_date),
        ).fetchone()
        return dict(row) if row else None

    def update_status(self, expense_id: int, status: str) -> None:
        self.connection.execute(
            "UPDATE expenses SET status = ? WHERE id = ?", (status, expense_id)
        )
        self.connection.commit()

    def add_audit(
        self,
        expense_id: int,
        event_type: str,
        actor: str,
        note: str = "",
    ) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO audit_events (expense_id, event_type, actor, note, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (expense_id, event_type, actor, note, utc_now()),
        )
        self.connection.commit()
        return int(cursor.lastrowid)

    def list_audit(self, expense_id: int | None = None) -> list[dict[str, Any]]:
        if expense_id is None:
            rows = self.connection.execute(
                "SELECT * FROM audit_events ORDER BY id ASC"
            ).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT * FROM audit_events WHERE expense_id = ? ORDER BY id ASC",
                (expense_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def close(self) -> None:
        self.connection.close()
