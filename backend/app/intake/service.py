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
- Protected-category awareness: categories flagged sensitive/identity_hiding/auto_resolution_allowed=False
  in the Category Master are honoured with SENSITIVE_HUMAN_ONLY abstention; a protected
  category may be correctly suggested but remains subject to deterministic privacy and
  human-review policy.  Never make a grievance unclassifiable merely because its
  historical records are protected.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from app.policy import MIN_CONFIDENCE
from app.retrieval import embed, query
from app.retrieval.index import redact


def _load_protected_categories(data_dir: str | Path | None = None) -> set[str]:
    """Load protected category IDs from the Category Master CSV.

    Returns the set of category IDs where sensitive=True or identity_hiding=True
    or auto_resolution_allowed=False.  These are the categories that must receive
    mandatory human review and never auto-close.
    """
    import csv
    from pathlib import Path
    master_path = Path(data_dir or "data") / "grievance_category_master.csv"
    protected: set[str] = set()
    if master_path.is_file():
        with open(master_path, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                sensitive = row.get("sensitive", "").strip().lower() == "true"
                identity_hiding = row.get("identity_hiding", "").strip().lower() == "true"
                auto_resolution = row.get("auto_resolution_allowed", "").strip().lower() == "true"
                if sensitive or identity_hiding or not auto_resolution:
                    protected.add(row["category_id"])
    return protected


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

        # Resolve the top candidate category against the Category Master.
        from app.intake.classify import resolve_category
        protected = _load_protected_categories(self._data_dir)
        resolution = resolve_category(context, protected_categories=protected) if results else {
            "candidate_category_id": None,
            "candidate_confidence": 0.0,
            "retrieval_status": context.get("retrieval_status") or "NO_RELEVANT_RESULTS",
            "is_protected": True,
            "abstention_reason": "INSUFFICIENT_INFORMATION",
            "source_mode": source_mode,
        }

        candidate_category_id = resolution.get("candidate_category_id")
        raw_score = resolution.get("candidate_confidence", 0.0)  # already rounded in resolve_category
        candidate_confidence = raw_score

        abstention_reason = resolution.get("abstention_reason")

        # If resolution abstained for low confidence or protected category,
        # preserve the fallback behaviour for the draft output.
        if not candidate_category_id:
            # keep existing fallback: INSUFFICIENT_INFORMATION if no candidate at all
            if abstention_reason is None:
                abstention_reason = "INSUFFICIENT_INFORMATION"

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
