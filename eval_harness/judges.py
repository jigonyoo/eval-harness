"""Judges decide whether a free-form field is *semantically* correct.

Exact string match is too strict for fields like `category`, where the
pipeline may emit "Dining" while the golden label is "Meals". A judge closes
that gap.

Two backends ship here:

* ``OfflineJudge`` — deterministic synonym table. This is the DEFAULT so that
  ``docker compose up`` and CI are fully reproducible with **no API key and no
  network**. Its knowledge is limited to the seeded synonyms (see LIMITATIONS
  in the README).
* ``LLMJudge`` — calls a real model (OpenAI or Anthropic) when
  ``EVAL_JUDGE=llm`` and a key is present. Generalizes to synonyms the offline
  table has never seen.

``get_judge()`` picks the backend from the environment.
"""
from __future__ import annotations

import os

# canonical bucket -> synonyms that mean the same thing
_SYNONYMS = {
    "meals": {"meals", "dining", "restaurant", "food", "coffee"},
    "groceries": {"groceries", "grocery", "supermarket"},
    "transport": {"transport", "commute", "rideshare", "fuel", "gas"},
    "supplies": {"supplies", "office supplies", "equipment"},
    "travel": {"travel", "trips", "airfare", "lodging", "hotel"},
    "utilities": {"utilities", "bills", "telecom"},
    "other": {"other", "uncategorized", "misc"},
}
_CANON = {syn: bucket for bucket, syns in _SYNONYMS.items() for syn in syns}


class OfflineJudge:
    name = "offline-synonym"

    def match(self, candidate: str, reference: str) -> bool:
        c = _CANON.get(candidate.strip().lower())
        r = _CANON.get(reference.strip().lower())
        if c is not None and r is not None:
            return c == r
        # unknown term: fall back to conservative exact match
        return candidate.strip().lower() == reference.strip().lower()


class LLMJudge:
    name = "llm"

    def __init__(self) -> None:
        self.provider = None
        if os.getenv("OPENAI_API_KEY"):
            self.provider = "openai"
        elif os.getenv("ANTHROPIC_API_KEY"):
            self.provider = "anthropic"
        if self.provider is None:
            raise RuntimeError("EVAL_JUDGE=llm but no OPENAI_API_KEY/ANTHROPIC_API_KEY set")

    _PROMPT = (
        "You are grading an expense categorizer. Reply with exactly 'yes' or 'no'.\n"
        "Do these two category labels mean the same spending bucket?\n"
        "Candidate: {candidate}\nReference: {reference}"
    )

    def match(self, candidate: str, reference: str) -> bool:
        prompt = self._PROMPT.format(candidate=candidate, reference=reference)
        if self.provider == "openai":
            from openai import OpenAI  # imported lazily so offline runs need no dep

            out = OpenAI().chat.completions.create(
                model=os.getenv("EVAL_JUDGE_MODEL", "gpt-4o-mini"),
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
            )
            text = out.choices[0].message.content
        else:
            import anthropic

            out = anthropic.Anthropic().messages.create(
                model=os.getenv("EVAL_JUDGE_MODEL", "claude-3-5-haiku-latest"),
                max_tokens=4,
                messages=[{"role": "user", "content": prompt}],
            )
            text = out.content[0].text
        return text.strip().lower().startswith("y")


def get_judge():
    if os.getenv("EVAL_JUDGE", "offline").lower() == "llm":
        return LLMJudge()
    return OfflineJudge()
