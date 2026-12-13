# ExpenseOps

An approval-gated expense compliance agent. It extracts receipt fields, retrieves the relevant policy clause, runs deterministic checks, routes ambiguous expenses to a human, and records every decision in an audit log.

The project is a small, runnable baseline for the pattern described in OpenAI's [receipt inspection](https://developers.openai.com/cookbook/examples/partners/eval_driven_system_design/receipt_inspection) example and Anthropic's [eval guidance](https://www.anthropic.com/research/demystifying-evals-for-ai-agents).

## Why

Expense review is a good agent workflow because the failure modes are concrete:

- a receipt is missing a total or date
- the subtotal, tax, and total do not add up
- the amount exceeds the policy limit
- the same expense is submitted twice
- the receipt does not match any policy clause

The system does not silently approve those cases. It emits a decision, the failed checks, a policy citation, and an audit event. A human can then approve or deny the expense.

## Architecture

```text
receipt text
    |
    v
deterministic extractor  ->  merchant, date, subtotal, tax, total, category
    |
    v
policy retriever         ->  best clause + keyword overlap score
    |
    v
rule engine              ->  required fields, math, limit, duplicate, confidence
    |
    v
decision                 ->  auto_approve | needs_review
    |
    v
SQLite expenses + audit_events
```

The baseline deliberately uses a deterministic parser and a keyword policy retriever so the behavior is testable without API keys. The interfaces are narrow enough to replace either component with OCR, an LLM extractor, or an embedding retriever.

## Quickstart

No third-party packages are required for the core and tests.

```bash
python3 -m unittest discover -s tests -v
python3 evals/run_evals.py
python3 -m expenseops.cli demo
```

The optional HTTP API uses FastAPI:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m expenseops.cli serve
```

Then:

```bash
curl -s http://127.0.0.1:8000/expenses \
  -H 'content-type: application/json' \
  -d '{"text":"Uber\n2026-05-12\nCategory: Travel\nSubtotal 22.00\nTax 2.50\nTotal 24.50"}'
```

## Eval results

The included fixture set has 10 cases. The current baseline passes all 10 with 0 false approvals and 0 false reviews:

```text
total: 10
accuracy: 1.0
false_approvals: 0
false_reviews: 0
```

That result means the rules and fixtures agree, not that the system is production-accurate. The next step is a larger, independently labeled set with adversarial receipts and a held-out split.

## Design decisions

- **Approval gate:** low-confidence and high-risk cases go to `needs_review`; the system never auto-denies.
- **Policy citation:** every decision stores the matched clause ID and title so a reviewer can inspect the rule.
- **Duplicate detection:** merchant + total + date is a simple fingerprint; the store rejects repeated submissions from being auto-approved.
- **Audit trail:** decisions and human reviews are append-only events with actor and timestamp.
- **Deterministic first:** the parser and retriever are baseline implementations, which makes regressions visible before adding a model.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | liveness |
| `POST` | `/expenses` | parse and process a receipt |
| `GET` | `/expenses` | list recent expenses |
| `GET` | `/expenses/{id}` | fetch one expense |
| `POST` | `/expenses/{id}/review` | approve or deny |
| `GET` | `/audit` | list audit events |

## Limitations and next steps

- Replace the line-based parser with OCR or a model extractor and keep the same `Receipt` interface.
- Add a real policy index (BM25 or embeddings) and measure retrieval separately from decision quality.
- Expand the eval set with per-field extraction accuracy, citation correctness, and reviewer override rate.
- Add authentication and role-based access before exposing the review endpoint.
- Run the API against Postgres and add a queue for asynchronous receipt processing.

## Sources

- [OpenAI: receipt inspection, eval-driven system design](https://developers.openai.com/cookbook/examples/partners/eval_driven_system_design/receipt_inspection)
- [OpenAI: evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
- [Anthropic: demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)
- [Anthropic: building effective agents](https://www.anthropic.com/research/building-effective-agents)
