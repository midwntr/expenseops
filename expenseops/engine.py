from __future__ import annotations

from .models import Decision, PolicyMatch, ProcessResult, Receipt
from .policy import PolicyBook
from .rules import MIN_POLICY_CONFIDENCE, check_rules
from .store import Store


class ExpenseEngine:
    def __init__(self, policy_book: PolicyBook, store: Store):
        self.policy_book = policy_book
        self.store = store

    def process(self, receipt: Receipt) -> ProcessResult:
        match: PolicyMatch | None = None
        matches = self.policy_book.retrieve(receipt, top_k=1)
        if matches:
            match = matches[0]

        duplicate = self.store.find_duplicate(
            receipt.merchant, receipt.total, receipt.date
        )
        rule_results = check_rules(receipt, match, duplicate is not None)
        failures = tuple(result for result in rule_results if not result.passed)

        status = "needs_review" if failures else "auto_approve"
        decision = Decision(
            status=status,
            reasons=tuple(result.message for result in failures),
            policy_citation=(
                match.clause.citation
                if match is not None and match.score >= MIN_POLICY_CONFIDENCE
                else None
            ),
            confidence=match.score if match else 0.0,
        )
        expense_id = self.store.add_expense(receipt, decision)
        self.store.add_audit(
            expense_id=expense_id,
            event_type="decision",
            actor="system",
            note=status,
        )
        return ProcessResult(expense_id=expense_id, receipt=receipt, decision=decision)

    def review(
        self,
        expense_id: int,
        action: str,
        reviewer: str,
        note: str = "",
    ) -> dict:
        if action not in {"approve", "deny"}:
            raise ValueError("action must be 'approve' or 'deny'")
        expense = self.store.get_expense(expense_id)
        if expense is None:
            raise KeyError(f"expense {expense_id} not found")
        if expense["status"] in {"approved", "denied"}:
            raise ValueError(f"expense {expense_id} is already finalized")

        status = "approved" if action == "approve" else "denied"
        self.store.update_status(expense_id, status)
        self.store.add_audit(
            expense_id=expense_id,
            event_type="human_review",
            actor=reviewer,
            note=f"{status}: {note}".strip(),
        )
        updated = self.store.get_expense(expense_id)
        assert updated is not None
        return updated
