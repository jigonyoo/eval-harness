"""The regression gate itself, as tests.

These encode the contract: the fixed pipeline must clear the gate, and the
harness must *catch* the known bug (buggy pipeline must fall below the gate).
A green CI here means "no silent quality drop shipped".
"""
import os

from eval_harness.judges import OfflineJudge
from eval_harness.metrics import evaluate, evaluate_judge, load_jsonl

ROOT = os.path.dirname(os.path.dirname(__file__))
GOLD = load_jsonl(os.path.join(ROOT, "data", "goldenset.jsonl"))
JUDGE_CASES = load_jsonl(os.path.join(ROOT, "data", "judge_cases.jsonl"))
THRESHOLD = 0.90


def test_fixed_pipeline_clears_gate():
    rep = evaluate(GOLD, OfflineJudge(), buggy=False).as_dict()
    assert rep["accuracy"]["row_correct"] >= THRESHOLD


def test_harness_catches_the_amount_bug():
    rep = evaluate(GOLD, OfflineJudge(), buggy=True).as_dict()
    # if this ever passes the gate, the harness has gone blind to the defect
    assert rep["accuracy"]["row_correct"] < THRESHOLD
    assert rep["accuracy"]["amount"] < 0.6


def test_judge_beats_exact_match_on_category():
    rep = evaluate(GOLD, OfflineJudge(), buggy=False).as_dict()
    acc = rep["accuracy"]
    # exact match badly under-counts synonyms; the judge recovers them
    assert acc["category_exact_match"] < 0.2
    assert acc["category_judged"] >= 0.95


def test_judge_is_not_a_rubber_stamp():
    jrep = evaluate_judge(JUDGE_CASES, OfflineJudge())
    # high but honestly < 100%: the offline judge misses unseen synonyms
    assert jrep["agreement"] >= 0.85
