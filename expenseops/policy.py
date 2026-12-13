from __future__ import annotations

import math
import re
from pathlib import Path

from .models import PolicyClause, PolicyMatch, Receipt

TOKEN_RE = re.compile(r"[a-z0-9]+")
SECTION_RE = re.compile(r"(?m)^##\s+(P\d+):\s*(.+?)\s*$")
KEYWORDS_RE = re.compile(r"(?im)^\s*Keywords:\s*(.+?)\s*$")


def tokenize(text: str) -> set[str]:
    return {token for token in TOKEN_RE.findall(text.lower()) if len(token) > 1}


class PolicyBook:
    def __init__(self, clauses: list[PolicyClause]):
        self.clauses = clauses

    @classmethod
    def from_markdown(cls, path: str | Path) -> "PolicyBook":
        text = Path(path).read_text(encoding="utf-8")
        matches = list(SECTION_RE.finditer(text))
        clauses: list[PolicyClause] = []
        for index, match in enumerate(matches):
            body_start = match.end()
            body_end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            body = text[body_start:body_end].strip()
            keywords_match = KEYWORDS_RE.search(body)
            keywords = ()
            if keywords_match:
                keywords = tuple(
                    token for token in TOKEN_RE.findall(keywords_match.group(1).lower())
                    if len(token) > 1
                )
            clauses.append(
                PolicyClause(
                    clause_id=match.group(1),
                    title=match.group(2).strip(),
                    text=body,
                    keywords=keywords,
                )
            )
        return cls(clauses)

    @classmethod
    def from_default(cls) -> "PolicyBook":
        path = Path(__file__).resolve().parent.parent / "data" / "policies.md"
        return cls.from_markdown(path)

    def retrieve(self, receipt: Receipt, top_k: int = 2) -> list[PolicyMatch]:
        receipt_tokens = tokenize(
            " ".join(
                part
                for part in (
                    receipt.merchant or "",
                    receipt.category or "",
                    receipt.raw_text,
                )
                if part
            )
        )
        scored: list[PolicyMatch] = []
        for clause in self.clauses:
            clause_tokens = set(clause.keywords)
            if not receipt_tokens or not clause_tokens:
                score = 0.0
            else:
                overlap = len(receipt_tokens & clause_tokens)
                score = overlap / math.sqrt(len(receipt_tokens) * len(clause_tokens))
            scored.append(PolicyMatch(clause=clause, score=round(score, 4)))
        scored.sort(key=lambda match: match.score, reverse=True)
        return scored[:top_k]
