from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Receipt:
    merchant: str | None
    total: float | None
    subtotal: float | None = None
    tax: float | None = None
    date: str | None = None
    category: str | None = None
    currency: str = "USD"
    raw_text: str = ""
    items: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    @property
    def fingerprint(self) -> str:
        merchant = (self.merchant or "unknown").strip().lower()
        total = f"{self.total:.2f}" if self.total is not None else "unknown"
        return f"{merchant}|{total}|{self.date or 'unknown'}"


@dataclass(frozen=True)
class PolicyClause:
    clause_id: str
    title: str
    text: str
    keywords: tuple[str, ...]

    @property
    def citation(self) -> str:
        return f"{self.clause_id}: {self.title}"


@dataclass(frozen=True)
class PolicyMatch:
    clause: PolicyClause
    score: float


@dataclass(frozen=True)
class RuleResult:
    name: str
    passed: bool
    message: str


@dataclass(frozen=True)
class Decision:
    status: str
    reasons: tuple[str, ...]
    policy_citation: str | None
    confidence: float


@dataclass(frozen=True)
class ProcessResult:
    expense_id: int
    receipt: Receipt
    decision: Decision
