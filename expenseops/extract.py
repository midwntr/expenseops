from __future__ import annotations

import re
from typing import Any

from .models import Receipt

MONEY = r"([0-9]+(?:\.[0-9]{1,2})?)"
TOTAL_RE = re.compile(rf"(?im)^\s*total\s*[:\-]?\s*\$?\s*{MONEY}\s*$")
SUBTOTAL_RE = re.compile(rf"(?im)^\s*subtotal\s*[:\-]?\s*\$?\s*{MONEY}\s*$")
TAX_RE = re.compile(rf"(?im)^\s*tax\s*[:\-]?\s*\$?\s*{MONEY}\s*$")
DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
DATE_SLASH_RE = re.compile(r"\b(\d{1,2}/\d{1,2}/\d{4})\b")
CATEGORY_RE = re.compile(r"(?im)^\s*category\s*:\s*(.+?)\s*$")
ITEM_RE = re.compile(r"^(?P<description>.+?)\s+\$?(?P<amount>[0-9]+\.[0-9]{2})$")


def _to_float(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return round(float(value), 2)
    except ValueError:
        return None


def _first_match(pattern: re.Pattern[str], text: str) -> str | None:
    match = pattern.search(text)
    return match.group(1) if match else None


def _extract_merchant(lines: list[str]) -> str | None:
    for line in lines:
        candidate = line.strip()
        if not candidate:
            continue
        if re.search(r"(?i)\b(receipt|invoice|total|subtotal|tax|category)\b", candidate):
            continue
        if DATE_RE.fullmatch(candidate) or DATE_SLASH_RE.fullmatch(candidate):
            continue
        return candidate
    return None


def _extract_items(lines: list[str]) -> tuple[dict[str, Any], ...]:
    items: list[dict[str, Any]] = []
    for line in lines:
        stripped = line.strip()
        if re.search(r"(?i)\b(subtotal|total|tax|balance)\b", stripped):
            continue
        match = ITEM_RE.match(stripped)
        if match:
            items.append(
                {
                    "description": match.group("description").strip(),
                    "amount": _to_float(match.group("amount")),
                }
            )
    return tuple(items)


def parse_receipt(text: str) -> Receipt:
    """Parse a plain-text receipt into structured fields.

    The parser is intentionally deterministic: it favors predictable fields over
    perfect OCR. That makes it useful as a baseline before adding a model.
    """
    lines = text.splitlines()
    merchant = _extract_merchant(lines)
    total = _to_float(_first_match(TOTAL_RE, text))
    subtotal = _to_float(_first_match(SUBTOTAL_RE, text))
    tax = _to_float(_first_match(TAX_RE, text))
    date = _first_match(DATE_RE, text) or _first_match(DATE_SLASH_RE, text)
    category = _first_match(CATEGORY_RE, text)
    return Receipt(
        merchant=merchant,
        total=total,
        subtotal=subtotal,
        tax=tax,
        date=date,
        category=category,
        raw_text=text,
        items=_extract_items(lines),
    )


def receipt_from_dict(data: dict[str, Any]) -> Receipt:
    return Receipt(
        merchant=data.get("merchant"),
        total=_to_float(str(data["total"])) if data.get("total") is not None else None,
        subtotal=_to_float(str(data["subtotal"])) if data.get("subtotal") is not None else None,
        tax=_to_float(str(data["tax"])) if data.get("tax") is not None else None,
        date=data.get("date"),
        category=data.get("category"),
        currency=data.get("currency", "USD"),
        raw_text=data.get("raw_text", ""),
        items=tuple(data.get("items", ())),
    )
