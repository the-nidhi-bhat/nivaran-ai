"""Category resolution and retrieval assistance for Smart Complaint Assistant (M2 Task 3).

Responsibilities:
- Retrieve a small lexical baseline context via `app.retrieval.query.search`
  (honestly labelled; no semantic RAG claimed when model is absent).
- Resolve the retrieved category against the Category Master fields.
- Return a classification result with confidence and abstention reasoning.
- CI-safe: no model imports at module level; retrieval degrades gracefully.

Safety boundaries:
- Recommendation-only: this module never writes grievances, never sets policy
  booleans and never auto-submits. The deterministic policy (`app.policy`) stays
  the sole authority.
- Fail-closed: if retrieval produces no results, confidence is insufficient, or
  the resolved category is protected, the module abstains.
- Redaction applied before any retrieval (handled upstream by service.py).
"""

from __future__ import annotations

from typing import Sequence

from app.policy import MIN_CONFIDENCE
from app.retrieval import embed, query as retrieval_query
from app.retrieval.index import redact


def retrieve_context(
    raw_description: str,
    *,
    k: int = 3,
    data_dir: str | Path | None = None,
) -> dict:
    """Retrieve lexical-baseline context for a citizen's raw complaint description.

    Returns a dict with keys: mode, is_semantic_rag, model, retrieval_status,
    threshold, fallback_reason, results, stats.  Every status is one of:
    OK | NO_RELEVANT_RESULTS | EMPTY_QUERY | FALLBACK_LEXICAL | NO_RESULTS.
    """
    normalized = embed.normalize_text(raw_description)
    redacted = redact(normalized)
    context = retrieval_query.search(redacted, k=k, data_dir=data_dir)
    return context


def resolve_category(
    context: dict,
    *,
    protected_categories: Sequence[str] | None = None,
) -> dict:
    """Resolve a candidate category from retrieval context against the Category Master.

    If context has results, the top result's category_id is checked against
    protected categories.  Returns a classification dict with keys:
    candidate_category_id, candidate_confidence, retrieval_status,
    is_protected, abstention_reason, source_mode.

    Fail-closed: no results → abstention.  Protected category → abstention.
    """
    import json as _json

    results = context.get("results") or []
    mode = context.get("mode") or "lexical_fallback"

    if not results:
        return {
            "candidate_category_id": None,
            "candidate_confidence": 0.0,
            "retrieval_status": context.get("retrieval_status") or "NO_RELEVANT_RESULTS",
            "is_protected": True,
            "abstention_reason": "INSUFFICIENT_INFORMATION",
            "source_mode": mode,
        }

    top = results[0]
    cat_id = top.get("category_id")
    raw_score = top.get("score") or 0.0

    # Protect against missing category IDs
    if not cat_id:
        return {
            "candidate_category_id": None,
            "candidate_confidence": 0.0,
            "retrieval_status": context.get("retrieval_status") or "NO_RELEVANT_RESULTS",
            "is_protected": True,
            "abstention_reason": "UNKNOWN_CATEGORY",
            "source_mode": mode,
        }

    # Determine if the resolved category is protected (sensitive / identity_hiding
    # / auto_resolution_allowed=False).  We cannot import the Category Master
    # here (would add a new dependency), so the caller passes the set of protected
    # IDs; if none supplied, we conservatively treat any category as potentially
    # protected and abstain.
    protected = set(protected_categories) if protected_categories else None
    is_protected = bool(protected and cat_id in protected) if protected else True  # conservative: abstain

    abstention_reason = None
    if is_protected:
        abstention_reason = "SENSITIVE_HUMAN_ONLY"
    elif raw_score < MIN_CONFIDENCE:
        abstention_reason = "LOW_CONFIDENCE"

    return {
        "candidate_category_id": cat_id,
        "candidate_confidence": round(raw_score, 4),
        "retrieval_status": context.get("retrieval_status") or "OK",
        "is_protected": is_protected,
        "abstention_reason": abstention_reason,
        "source_mode": mode,
    }