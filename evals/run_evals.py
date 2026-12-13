from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from expenseops import ExpenseEngine, PolicyBook, Store, parse_receipt


def run(cases_path: Path) -> dict:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    results = []
    false_approvals = 0
    false_reviews = 0

    for case in cases:
        store = Store(":memory:")
        engine = ExpenseEngine(PolicyBook.from_default(), store)
        repeat = int(case.get("repeat", 1))
        result = None
        for _ in range(repeat):
            result = engine.process(parse_receipt(case["text"]))
        store.close()
        assert result is not None
        actual = result.decision.status
        expected = case["expected_status"]
        passed = actual == expected
        if not passed:
            if expected == "needs_review" and actual == "auto_approve":
                false_approvals += 1
            elif expected == "auto_approve" and actual == "needs_review":
                false_reviews += 1
        results.append(
            {
                "id": case["id"],
                "expected": expected,
                "actual": actual,
                "passed": passed,
                "reasons": list(result.decision.reasons),
                "policy_citation": result.decision.policy_citation,
            }
        )

    total = len(results)
    passed_count = sum(1 for result in results if result["passed"])
    return {
        "total": total,
        "passed": passed_count,
        "accuracy": round(passed_count / total, 4) if total else 0.0,
        "false_approvals": false_approvals,
        "false_reviews": false_reviews,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases",
        type=Path,
        default=Path(__file__).with_name("eval_cases.json"),
    )
    parser.add_argument("--min-accuracy", type=float, default=0.8)
    args = parser.parse_args()

    report = run(args.cases)
    print(json.dumps(report, indent=2))
    if report["accuracy"] < args.min_accuracy or report["false_approvals"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
