from __future__ import annotations

import unittest

from expenseops import ExpenseEngine, PolicyBook, Store, parse_receipt


CLEAN_RECEIPT = """Uber
Uber Trip
2026-05-12
Category: Travel
Subtotal 22.00
Tax 2.50
Total 24.50
"""


class ExpenseOpsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.engine = ExpenseEngine(PolicyBook.from_default(), self.store)

    def tearDown(self) -> None:
        self.store.close()

    def test_parse_receipt(self) -> None:
        receipt = parse_receipt(CLEAN_RECEIPT)
        self.assertEqual(receipt.merchant, "Uber")
        self.assertEqual(receipt.total, 24.50)
        self.assertEqual(receipt.subtotal, 22.00)
        self.assertEqual(receipt.tax, 2.50)
        self.assertEqual(receipt.date, "2026-05-12")
        self.assertEqual(receipt.category, "Travel")

    def test_clean_receipt_is_auto_approved_with_policy_citation(self) -> None:
        result = self.engine.process(parse_receipt(CLEAN_RECEIPT))
        self.assertEqual(result.decision.status, "auto_approve")
        self.assertEqual(result.decision.reasons, ())
        self.assertIn("P1", result.decision.policy_citation or "")
        self.assertGreater(result.decision.confidence, 0)

    def test_math_mismatch_needs_review(self) -> None:
        receipt = parse_receipt(
            """Corner Cafe
2026-05-14
Category: Meals
Subtotal 40.00
Tax 4.00
Total 45.00
"""
        )
        result = self.engine.process(receipt)
        self.assertEqual(result.decision.status, "needs_review")
        self.assertTrue(any("Subtotal + tax" in reason for reason in result.decision.reasons))

    def test_amount_over_limit_needs_review(self) -> None:
        receipt = parse_receipt(
            """Acme Hotel
2026-05-13
Category: Travel
Subtotal 120.00
Tax 12.00
Total 132.00
"""
        )
        result = self.engine.process(receipt)
        self.assertEqual(result.decision.status, "needs_review")
        self.assertTrue(any("exceeds" in reason for reason in result.decision.reasons))

    def test_duplicate_submission_needs_review(self) -> None:
        receipt = parse_receipt(CLEAN_RECEIPT)
        first = self.engine.process(receipt)
        second = self.engine.process(receipt)
        self.assertEqual(first.decision.status, "auto_approve")
        self.assertEqual(second.decision.status, "needs_review")
        self.assertTrue(any("prior expense" in reason for reason in second.decision.reasons))

    def test_human_review_updates_status_and_audit_log(self) -> None:
        receipt = parse_receipt(
            """Acme Hotel
2026-05-13
Category: Travel
Subtotal 120.00
Tax 12.00
Total 132.00
"""
        )
        result = self.engine.process(receipt)
        updated = self.engine.review(
            result.expense_id,
            action="approve",
            reviewer="manager@example.com",
            note="Approved for client visit.",
        )
        self.assertEqual(updated["status"], "approved")
        audit = self.store.list_audit(result.expense_id)
        self.assertEqual([event["event_type"] for event in audit], ["decision", "human_review"])
        self.assertEqual(audit[-1]["actor"], "manager@example.com")

    def test_unknown_policy_needs_review(self) -> None:
        receipt = parse_receipt(
            """Unknown Vendor
2026-05-16
Category: Miscellaneous
Subtotal 10.00
Tax 1.00
Total 11.00
"""
        )
        result = self.engine.process(receipt)
        self.assertEqual(result.decision.status, "needs_review")
        self.assertTrue(any("No policy clause" in reason for reason in result.decision.reasons))


if __name__ == "__main__":
    unittest.main()
