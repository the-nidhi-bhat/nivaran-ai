"""Smart Complaint Assistant — structured draft service (baseline lexical, CI-safe).

Milestone M2, Task 1: baseline lexical structured-draft generation.

Responsibilities (recommendation-only):
- Normalize the citizen's raw description via `app.retrieval.embed.normalize_text`.
- Redact demo-grade PII before any retrieval/embedding via `app.retrieval.index.redact`.
- Retrieve a small amount of labelled lexical baseline context via
  `app.retrieval.query.search` (honestly labelled `lexical_fallback`; never claims
  semantic RAG when the optional embedding stack is absent).
- Return the structured draft dict for the deterministic draft -> confirm -> policy -> ProofLock chain.

Safety boundaries honoured here:
- Recommendation-only: this module never writes grievances, never sets policy
  booleans and never auto-submits. The deterministic policy (`app.policy`) stays the
  sole authority over any action.
- Fail-closed: candidate confidence below the authoritative `app.policy.MIN_CONFIDENCE`
  abstains; uncertain/insufficient drafts are never submitted downstream.
- CI-safe: no numpy / sentence-transformers imports at module level; retrieval degrades
  to the labelled lexical baseline instead of failing.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from app.policy import MIN_CONFIDENCE
from app.retrieval import embed, query
from app.retrieval.index import redact


@dataclass(frozen=True)
class IntakeInput:
    """Raw Smart Complaint Assistant intake payload (citizen text + language hints)."""

    raw_description: str
    language_hints: str | Sequence[str] | None = None


class IntakeService:
    """Builds recommendation-only structured complaint drafts (baseline lexical)."""

    def __init__(self, *, data_dir: str | Path | None = None, k: int = 3) -> None:
        self._data_dir = data_dir
        self._k = k if k >= 1 else 1

    def build_structured_draft(self, intake: IntakeInput) -> dict:
        normalized = embed.normalize_text(intake.raw_description)
        context = query.search(redact(normalized), k=self._k, data_dir=self._data_dir)
        source_mode = str(context.get("mode") or "lexical_fallback")
        results = list(context.get("results") or [])

        candidate_category_id = results[0].get("category_id") if results else None
        raw_score = float(results[0].get("score") or 0.0) if results else 0.0
        candidate_confidence = round(raw_score, 4) if results else 0.0

        abstention_reason = None
        if not candidate_category_id:
            abstention_reason = "INSUFFICIENT_INFORMATION"
        elif raw_score < MIN_CONFIDENCE:
            abstention_reason = "LOW_CONFIDENCE"

        return {
            "candidate_category_id": candidate_category_id,
            "candidate_confidence": candidate_confidence,
            "normalized_description": normalized,
            "extracted_facts": [],
            "open_questions": [],
            "abstention_reason": abstention_reason,
            "retrieval_context": context,
            "source_mode": source_mode,
        }
