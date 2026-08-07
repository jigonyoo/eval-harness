# eval-harness

[![CI](https://github.com/jigonyoo/eval-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/jigonyoo/eval-harness/actions/workflows/ci.yml)

**Golden-set regression testing for LLM & extraction pipelines.** Catches quality drops *before* they ship, with an LLM-as-judge for the fields where exact match is unfair, and a CI gate that fails the build when accuracy regresses.

> Runs offline. `docker compose up` needs **no API key and no network** — the demo, tests, and CI are fully reproducible.

---

## The problem

You changed a prompt / a regex / a model version. Did quality go up or down? "It looks fine on a few examples" is how silent regressions ship. This harness turns *"looks fine"* into a number, and turns that number into a build gate.

The repo ships a tiny expense-line extractor (`date · vendor · amount · category`) as the *system under test*, plus a real bug we hit in production, so you can watch the gate do its job.

## Quickstart

```bash
docker compose up            # score the fixed pipeline, print the scorecard (offline)
# or, with Python only:
make demo                    # before/after — the bug vs the fix
make test                    # the contract tests (pytest)
```

## What it caught (before → after)

A real defect: the amount parser grabbed the **first number** in the line — a store #, ZIP, or order id — instead of the dollar amount. `2024-03-14 STARBUCKS #1234 ... $6.75` was extracted as `1234.00`.

Scored on the 25-row golden set, `--threshold 0.90`:

| metric | BEFORE (shipped bug) | AFTER (fix) |
|---|---|---|
| **row-correct** (all fields right) | **48.0%** | **100.0%** |
| amount exact | 48.0% | 100.0% |
| date / vendor exact | 100% / 100% | 100% / 100% |
| CI gate (≥ 90%) | ❌ **FAIL** | ✅ **PASS** |

The buggy pipeline is blocked at the gate; the fix ships. That 48 → 100 is the whole point — the harness saw it, a human eyeballing five rows would not.

## Exact match isn't enough — so there's a judge

The pipeline emits colloquial category labels (`Dining`, `Grocery`, `Commute`) while the golden set uses canon (`Meals`, `Groceries`, `Transport`). Exact string match punishes a *correct* answer:

| category scored by… | accuracy |
|---|---|
| exact string match | **0.0%** |
| **LLM-as-judge** (semantic) | **100.0%** |

So `category` is graded by a judge, not `==`. Two backends ship:

- **`OfflineJudge`** (default) — a deterministic synonym table. Zero deps, zero network → reproducible CI.
- **`LLMJudge`** — a real model call (OpenAI or Anthropic), enabled with `EVAL_JUDGE=llm` + an API key. Generalizes to synonyms the table has never seen.

The judge is itself evaluated against human labels so it can't be a rubber stamp:

```
judge self-check: 90.0% agreement on 10 labeled cases   (misses: Java~Meals)
```

That 90% (not 100%) is honest: the offline judge doesn't know `Java` means coffee. The real `LLMJudge` does — which is exactly when you'd turn it on.

## The CI gate

`.github/workflows/ci.yml` does three things on every push/PR:

1. runs the contract tests (`pytest`),
2. runs the gate on the golden set — **build fails if row-correct < 90%**,
3. proves the harness still *catches* the bug (a buggy run that passes the gate is itself a failure — a blind harness is worse than none).

## Plug in your own pipeline

The harness doesn't care how your system works — only what it outputs.

- Golden set → `data/goldenset.jsonl` (`raw` in, expected fields out).
- Your pipeline → replace `eval_harness/sut.py`'s `extract()` (call your LLM/API here).
- Choose which fields are exact-match vs judged → `eval_harness/metrics.py`.
- Tune the gate → `--threshold`.

## Honest limitations

- **The golden set is small (25 rows)** — a demonstrator, not a benchmark. Real coverage means dozens–hundreds of labeled rows per failure mode.
- **The offline judge only knows seeded synonyms.** Novel phrasings need `EVAL_JUDGE=llm`; that path costs tokens, adds latency, and is non-deterministic (mitigate with `temperature=0` + caching).
- **LLM-as-judge has known biases** (verbosity, self-preference). Treat judged scores as a signal, not ground truth; keep exact-match on structured fields.
- **The shipped bug is illustrative.** It's a realistic parsing defect, deliberately included so the before/after is reproducible — not scraped from a client repo.

## Layout

```
eval_harness/   sut.py · judges.py · metrics.py · run.py
data/           goldenset.jsonl · judge_cases.jsonl
tests/          test_regression.py      # the gate, as tests
Dockerfile · docker-compose.yml · .github/workflows/ci.yml
```

MIT © 2026 Jigon Yoo
