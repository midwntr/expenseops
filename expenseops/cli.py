from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .engine import ExpenseEngine
from .extract import parse_receipt
from .policy import PolicyBook
from .store import Store

SAMPLE_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_receipts.json"


def demo() -> None:
    samples = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    store = Store(":memory:")
    engine = ExpenseEngine(PolicyBook.from_default(), store)
    for sample in samples:
        result = engine.process(parse_receipt(sample["text"]))
        print(
            json.dumps(
                {
                    "sample": sample["name"],
                    "expense_id": result.expense_id,
                    "receipt": asdict(result.receipt),
                    "decision": asdict(result.decision),
                },
                indent=2,
            )
        )
    store.close()


def serve() -> None:
    import uvicorn

    uvicorn.run("expenseops.api:app", host="127.0.0.1", port=8000, reload=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="ExpenseOps command line")
    parser.add_argument("command", choices=["demo", "serve"])
    args = parser.parse_args()
    if args.command == "demo":
        demo()
    else:
        serve()


if __name__ == "__main__":
    main()
