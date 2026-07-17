"""Scoring: turn (prediction, gold) pairs into accuracy numbers."""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from .sut import extract


@dataclass
class Report:
    n: int = 0
    date_exact: int = 0
    vendor_exact: int = 0
    amount_exact: int = 0
    category_exact: int = 0
    category_judged: int = 0
    row_correct: int = 0
    failures: list = field(default_factory=list)

    def _acc(self, k: int) -> float:
        return round(k / self.n, 4) if self.n else 0.0

    def as_dict(self) -> dict:
        return {
            "n": self.n,
            "accuracy": {
                "date": self._acc(self.date_exact),
                "vendor": self._acc(self.vendor_exact),
                "amount": self._acc(self.amount_exact),
                "category_exact_match": self._acc(self.category_exact),
                "category_judged": self._acc(self.category_judged),
                "row_correct": self._acc(self.row_correct),
            },
            "failures": self.failures,
        }


def evaluate(rows: list, judge, buggy: bool = False) -> Report:
    rep = Report()
    for row in rows:
        pred = extract(row["raw"], buggy=buggy)
        d = pred["date"] == row["date"]
        v = pred["vendor"] == row["vendor"]
        a = pred["amount"] == row["amount"]
        c_exact = pred["category"] == row["category"]
        c_judged = judge.match(pred["category"], row["category"])
        row_ok = d and v and a and c_judged

        rep.n += 1
        rep.date_exact += d
        rep.vendor_exact += v
        rep.amount_exact += a
        rep.category_exact += c_exact
        rep.category_judged += c_judged
        rep.row_correct += row_ok
        if not row_ok:
            wrong = []
            if not d:
                wrong.append("date")
            if not v:
                wrong.append("vendor")
            if not a:
                wrong.append("amount")
            if not c_judged:
                wrong.append("category")
            rep.failures.append(
                {"id": row.get("id"), "wrong": wrong, "predicted": pred,
                 "expected": {k: row[k] for k in ("date", "vendor", "amount", "category")}}
            )
    return rep


def evaluate_judge(cases: list, judge) -> dict:
    """Meta-eval: how often does the judge itself agree with human labels?"""
    correct = 0
    misses = []
    for case in cases:
        pred = judge.match(case["candidate"], case["reference"])
        if pred == case["should_match"]:
            correct += 1
        else:
            misses.append(case)
    n = len(cases)
    return {"n": n, "agreement": round(correct / n, 4) if n else 0.0, "misses": misses}


def load_jsonl(path: str) -> list:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]
