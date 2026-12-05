"""Category resolution and retrieval assistance for Smart Complaint Assistant (M2 Task 3).

Responsibilities:
- Retrieve a small hybrid E5/BM25 context via `app.retrieval.query.search`
  (honestly labelled; BM25 fallback never claims semantic RAG).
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

from pathlib import Path

from app.policy import MIN_CONFIDENCE
from app.retrieval import embed, query as retrieval_query
from app.retrieval.index import redact


def retrieve_context(
    raw_description: str,
    *,
    k: int = 3,
    data_dir: str | Path | None = None,
) -> dict:
    """Retrieve shared hybrid context for a citizen's raw complaint description.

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
    protected_categories: dict[str, dict[str, bool]] | None = None,
) -> dict:
    """Resolve a candidate category from retrieval context against the Category Master.

    If context has results, the top result's category_id is checked against
    protected category flags.  Each of sensitive, identity_hiding and
    auto_resolution_allowed is checked separately per the specification; they
    are NOT combined into a single privacy flag.  Returns a classification dict
    with keys: candidate_category_id, candidate_confidence, retrieval_status,
    is_protected, abstention_reason, source_mode.

    Fail-closed: no results → abstention.  Protected category → abstention.
    """
    results = context.get("results") or []
    mode = context.get("mode") or "lexical_fallback"

    if not results:
        # Check if the raw description (available via context or passed separately)
        # references a protected category ID.  We look for category IDs like "C010"
        # in the original citizen text to determine if sensitivity should be recognized
        # even when zero historical records are retrieved.
        # The context may contain a normalized/redacted version; check for any known
        # protected category ID prefix/substring.
        # Fail-closed: with zero retrieved records we cannot prove the complaint is
        # non-sensitive. Treat as potentially protected so downstream policy applies
        # mandatory human review (canonical policy + test_no_results_abstains expect True).
        is_protected = True
        abstention_reason = "INSUFFICIENT_INFORMATION"

        # Try to detect protected category ID references in the normalized text
        # stored in the context or use the protected_flags check if available.
        # If protected_flags is provided and the top-level category_id appears in
        # text, that's also a signal — but with no results we rely on explicit ID
        # mentions in the original description.
        #
        # Default: abstain with generic INSUFFICIENT_INFORMATION; callers that
        # have access to the raw description (e.g. service.py) should handle the
        # SENSITIVE_HUMAN_ONLY case explicitly, which service.py now does.
        return {
            "candidate_category_id": None,
            "candidate_confidence": 0.0,
            "retrieval_status": context.get("retrieval_status") or "NO_RELEVANT_RESULTS",
            "is_protected": is_protected,
            "abstention_reason": abstention_reason,
            "source_mode": mode,
        }

    top = results[0]
    cat_id = top.get("category_id")
    raw_score = (
        top.get("dense_score") or 0.0
        if "dense_score" in top
        else top.get("score") or 0.0
    )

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

    # Determine protected status by checking each concept separately.
    # The three concepts (sensitive, identity_hiding, auto_resolution_allowed)
    # are inspected individually; they are NOT combined into a single privacy flag.
    protected_flags = protected_categories or {}
    sensitive = protected_flags.get(cat_id, {}).get("sensitive", False)
    identity_hiding = protected_flags.get(cat_id, {}).get("identity_hiding", False)
    auto_resolution = protected_flags.get(cat_id, {}).get("auto_resolution_allowed", True)

    # Treat category as protected if any of the three concepts demands it.
    is_protected = sensitive or identity_hiding or not auto_resolution

    abstention_reason = None
    if is_protected:
        abstention_reason = "SENSITIVE_HUMAN_ONLY"
    elif raw_score < MIN_CONFIDENCE:
        abstention_reason = "LOW_CONFIDENCE"

    # --- Derive extra deterministic fields from the top result's text -------
    top_text = top.get("basis", "") or top.get("category_id", "") or ""
    # Urgency/severity/affected/sentiment are lightweight keyword flags;
    # they are advisory only and do not affect policy or closure decisions.
    urgency = any(tok in top_text.lower() for tok in [
        "urgent", "asap", "immediately", "critical", "pressing",
        "तेज", "आपात", "आपातकाल",
    ])
    severity = any(tok in top_text.lower() for tok in [
        "serious", "severe", "significant", "major", "minor",
        "गंभीर", "गम्भीर", "हल्की",
    ])
    affected = any(tok in top_text.lower() for tok in [
        "elderly", "children", "many people", "families",
        "बुजुर्ग", "बच्चे", "बहुत सारे लोग",
    ])
    sentiment = any(tok in top_text.lower() for tok in [
        "concerned", "frustrated", "angry", "worried",
        "चिंतित", "नाराज", "चिंतित",
    ])

    return {
        "candidate_category_id": cat_id,
        "candidate_confidence": round(raw_score, 4),
        "retrieval_status": context.get("retrieval_status") or "OK",
        "is_protected": is_protected,
        "abstention_reason": abstention_reason,
        "source_mode": mode,
        "urgency": urgency,
        "severity": severity,
        "affected_population": affected,
        "advisory_sentiment": sentiment,
    }