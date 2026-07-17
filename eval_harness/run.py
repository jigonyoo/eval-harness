"""CLI entrypoint: score a pipeline against the golden set and gate on it.

    python -m eval_harness.run                      # fixed pipeline (default)
    python -m eval_harness.run --buggy              # reproduce the shipped bug
    python -m eval_harness.run --threshold 0.9      # fail under 90% row-correct

Exit code is non-zero when row-correct accuracy drops below --threshold, so
this doubles as a CI regression gate (see .github/workflows/ci.yml).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .judges import get_judge
from .metrics import evaluate, evaluate_judge, load_jsonl

HERE = os.path.dirname(__file__)
ROOT = os.path.dirname(HERE)


def _bar(acc: float, width: int = 24) -> str:
    filled = round(acc * width)
    return "█" * filled + "·" * (width - filled)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="eval-harness")
    p.add_argument("--data", default=os.path.join(ROOT, "data", "goldenset.jsonl"))
    p.add_argument("--judge-cases", default=os.path.join(ROOT, "data", "judge_cases.jsonl"))
    p.add_argument("--buggy", action="store_true", help="run the known-buggy pipeline")
    p.add_argument("--threshold", type=float, default=0.90,
                   help="min row-correct accuracy before the gate fails (default 0.90)")
    p.add_argument("--report", default=None, help="write full JSON report to this path")
    args = p.parse_args(argv)

    rows = load_jsonl(args.data)
    judge = get_judge()
    rep = evaluate(rows, judge, buggy=args.buggy)
    jrep = evaluate_judge(load_jsonl(args.judge_cases), judge)
    d = rep.as_dict()
    acc = d["accuracy"]

    mode = "BUGGY" if args.buggy else "fixed"
    print(f"\n  eval-harness · pipeline={mode} · judge={judge.name} · n={d['n']}")
    print("  " + "-" * 52)
    for label, key in [
        ("date          ", "date"),
        ("vendor        ", "vendor"),
        ("amount        ", "amount"),
        ("category (==)  ", "category_exact_match"),
        ("category (judge)", "category_judged"),
    ]:
        print(f"  {label} {_bar(acc[key])} {acc[key]*100:5.1f}%")
    print("  " + "-" * 52)
    print(f"  ROW-CORRECT     {_bar(acc['row_correct'])} {acc['row_correct']*100:5.1f}%"
          f"   (gate ≥ {args.threshold*100:.0f}%)")
    print(f"  judge self-check: {jrep['agreement']*100:.1f}% agreement on {jrep['n']} labeled cases")
    if jrep["misses"]:
        print(f"    (judge missed {len(jrep['misses'])}: "
              + ", ".join(f"{m['candidate']}~{m['reference']}" for m in jrep["misses"]) + ")")
    if rep.failures:
        print(f"  {len(rep.failures)} failing row(s):")
        for f in rep.failures[:8]:
            exp, got = f["expected"], f["predicted"]
            print(f"    - {f['id']}: wrong {f['wrong']} -> got amount={got['amount']!r} "
                  f"want {exp['amount']!r}")

    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump({"mode": mode, "judge": judge.name, **d, "judge_selfcheck": jrep},
                      fh, indent=2, ensure_ascii=False)
        print(f"  report -> {args.report}")

    passed = acc["row_correct"] >= args.threshold
    print(f"\n  GATE: {'PASS ✅' if passed else 'FAIL ❌'}\n")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
