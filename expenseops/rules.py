from __future__ import annotations

from .models import PolicyMatch, Receipt, RuleResult

AMOUNT_LIMIT = 50.0
MATH_TOLERANCE = 0.01
MIN_POLICY_CONFIDENCE = 0.08


def check_rules(
    receipt: Receipt,
    policy_match: PolicyMatch | None,
    duplicate: bool,
) -> tuple[RuleResult, ...]:
    results: list[RuleResult] = []

    missing = [
        name
        for name, value in (
            ("merchant", receipt.merchant),
            ("total", receipt.total),
            ("date", receipt.date),
        )
        if value in (None, "")
    ]
    results.append(
        RuleResult(
            name="REQUIRED_FIELDS",
            passed=not missing,
            message=(
                "All required fields present."
                if not missing
                else f"Missing required fields: {', '.join(missing)}."
            ),
        )
    )

    if receipt.total is None:
        results.append(
            RuleResult(
                name="AMOUNT_LIMIT",
                passed=False,
                message="Cannot evaluate amount limit without a total.",
            )
        )
    else:
        results.append(
            RuleResult(
                name="AMOUNT_LIMIT",
                passed=receipt.total <= AMOUNT_LIMIT,
                message=(
                    f"Total ${receipt.total:.2f} is within the ${AMOUNT_LIMIT:.2f} limit."
                    if receipt.total <= AMOUNT_LIMIT
                    else f"Total ${receipt.total:.2f} exceeds the ${AMOUNT_LIMIT:.2f} limit."
                ),
            )
        )

    math_ok = True
    math_message = "Math checks out."
    if receipt.subtotal is not None and receipt.tax is not None and receipt.total is not None:
        expected = round(receipt.subtotal + receipt.tax, 2)
        math_ok = abs(expected - receipt.total) <= MATH_TOLERANCE
        math_message = (
            f"Subtotal + tax = ${expected:.2f}, matching total."
            if math_ok
            else f"Subtotal + tax = ${expected:.2f}, but total is ${receipt.total:.2f}."
        )
    results.append(RuleResult(name="MATH_CHECK", passed=math_ok, message=math_message))

    results.append(
        RuleResult(
            name="DUPLICATE_CHECK",
            passed=not duplicate,
            message=(
                "No matching prior expense."
                if not duplicate
                else "A matching prior expense already exists."
            ),
        )
    )

    score = policy_match.score if policy_match else 0.0
    results.append(
        RuleResult(
            name="POLICY_MATCH",
            passed=policy_match is not None and score >= MIN_POLICY_CONFIDENCE,
            message=(
                f"Matched {policy_match.clause.citation} (score {score:.3f})."
                if policy_match is not None and score >= MIN_POLICY_CONFIDENCE
                else f"No policy clause matched with confidence >= {MIN_POLICY_CONFIDENCE:.2f}."
            ),
        )
    )

    return tuple(results)
