"""System Under Test (SUT): a tiny expense-line extractor.

This stands in for whatever LLM/regex pipeline you actually ship. The harness
does not care how it works — it only feeds it `raw` strings and scores the
structured output against the golden set.

The `buggy` flag reproduces a REAL defect we hit in production: the amount
parser grabbed the first number in the line (a store #, ZIP, or order id)
instead of the dollar amount. `make demo` runs both versions so the harness
can show the before/after the regression gate would have caught.
"""
from __future__ import annotations

import re

DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
# buggy: first number-ish token anywhere in the (de-dated) line
FIRST_NUM_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)")
# fixed: the money token, i.e. a $-prefixed value with cents
MONEY_RE = re.compile(r"\$\s?(\d[\d,]*\.\d{2})")

# Merchant keyword -> the label THIS pipeline emits. Note these are colloquial
# synonyms ("Dining", "Grocery"), not the golden-set canon ("Meals",
# "Groceries") — which is exactly why exact-match under-counts and you need a
# judge. See judges.py.
CATEGORY_RULES = [
    (("STARBUCKS", "PEET", "DUNKIN"), "Dining"),
    (("WHOLE FOODS", "TRADER JOE", "SAFEWAY", "WALMART", "TARGET"), "Grocery"),
    (("UBER", "LYFT", "SHELL", "CHEVRON"), "Commute"),
    (("AMAZON", "BEST BUY"), "Office Supplies"),
    (("DELTA", "UNITED", "MARRIOTT", "HILTON"), "Trips"),
    (("COMCAST", "AT&T"), "Bills"),
]


def _normalize_amount(raw_num: str) -> str:
    try:
        return f"{float(raw_num.replace(',', '')):.2f}"
    except ValueError:
        return ""


def _extract_date(text: str) -> str:
    m = DATE_RE.search(text)
    return m.group(1) if m else ""


def _extract_vendor(de_dated: str) -> str:
    tokens = de_dated.strip().split()
    picked = []
    for tok in tokens:
        if tok.startswith("#") or any(ch.isdigit() for ch in tok) or tok.startswith("$"):
            break
        picked.append(tok)
    return " ".join(picked)


def _extract_amount(de_dated: str, buggy: bool) -> str:
    if buggy:
        m = FIRST_NUM_RE.search(de_dated)
        return _normalize_amount(m.group(1)) if m else ""
    m = MONEY_RE.search(de_dated)
    if m:
        return _normalize_amount(m.group(1))
    # fallback: last number with cents
    nums = re.findall(r"(\d[\d,]*\.\d{2})", de_dated)
    return _normalize_amount(nums[-1]) if nums else ""


def _extract_category(vendor: str) -> str:
    v = vendor.upper()
    for keys, label in CATEGORY_RULES:
        if any(k in v for k in keys):
            return label
    return "Uncategorized"


def extract(raw: str, buggy: bool = False) -> dict:
    """Return the structured record the pipeline produces for one raw line."""
    date = _extract_date(raw)
    de_dated = DATE_RE.sub("", raw, count=1)
    vendor = _extract_vendor(de_dated)
    return {
        "date": date,
        "vendor": vendor,
        "amount": _extract_amount(de_dated, buggy=buggy),
        "category": _extract_category(vendor),
    }
