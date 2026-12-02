"""Similarity search with explicit mode labelling and lexical fallback.

Two non-negotiable behaviours:
1. Output is labelled honestly — `is_semantic_rag` is True only when the embedding model
   actually produced the scores; lexical overlap is always `mode='lexical_fallback'`.
2. Retrieved rows are untrusted historical evidence (IDs + non-sensitive metadata only).
   Nothing here can read or write grievance state, and nothing here can alter `app.policy`.
"""
from __future__ import annotations

from app.retrieval import embed

# Operating threshold for normalized E5 cosine, chosen from measured distributions
# (app.retrieval.evaluate, 120 holdout queries): unrelated query top-1 observed at 0.773;
# real-query top-1 p05 = 0.8258, p50 = 0.8915; related-best p05 = 0.8559.
# 0.80 blocks observed unrelated queries while retaining >=95% of genuine queries.
# Best-effort only: retrieval NEVER gates policy or closure decisions.
DEFAULT_MIN_COSINE = 0.80

SEMANTIC_BASIS = "semantic_cosine (multilingual-e5-small, normalized)"
LEXICAL_BASIS = "lexical_overlap + category + exact broad_taluka (LEXICAL FALLBACK, NOT semantic RAG)"


def _base(**overrides) -> dict:
    payload = {
        "mode": "semantic",
        "is_semantic_rag": False,
        "model": None,
        "retrieval_status": "OK",
        "threshold": None,
        "fallback_reason": None,
        "results": [],
        "stats": {},
    }
    payload.update(overrides)
    return payload


def _lexical_fallback(query: str, k: int, data_dir, reason: str) -> dict:
    """Deterministic lexical retrieval via the existing baseline; labelled as fallback."""
    try:
        from app import insights
        from app.retrieval.index import load_history, redact

        rows, stats = load_history(data_dir)
        complaint = {
            "description_redacted": redact(query),
            "category_id": "",
            "broad_location": "",
        }
        raw = insights.case_memory(complaint, rows, limit=k)
        results = [
            {
                "historical_grievance_id": r["historical_grievance_id"],
                "category_id": r["category_id"],
                "score": round(float(r["score"]), 4),
                "past_status": r.get("past_status", ""),
                "basis": LEXICAL_BASIS,
            }
            for r in raw
        ]
        return _base(
            mode="lexical_fallback",
            is_semantic_rag=False,
            model=None,
            retrieval_status="FALLBACK_LEXICAL",
            fallback_reason=reason,
            results=results,
            stats={
                "history_rows": stats.get("loaded_rows", 0),
                "excluded_protected": sum(
                    1 for r in rows if r["sensitive"] or r["identity_hiding"]
                ),
            },
        )
    except Exception as exc:  # fallback itself failed: never fabricate results
        return _base(
            mode="lexical_fallback",
            retrieval_status="NO_RESULTS",
            fallback_reason=f"fallback failed: {type(exc).__name__}: {exc}"[:300],
        )


def search(
    query: str,
    k: int = 5,
    *,
    threshold: float | None = None,
    data_dir=None,
    force_rebuild: bool = False,
) -> dict:
    """Return ranked similar historical complaints, or an explicit no-result status.

    Statuses: OK | NO_RELEVANT_RESULTS | EMPTY_QUERY | FALLBACK_LEXICAL | NO_RESULTS.
    """
    if k < 1:
        raise ValueError("k must be >= 1")
    text = embed.normalize_text(query)
    if not text:
        return _base(retrieval_status="EMPTY_QUERY", mode="none")

    if not embed.enabled():
        return _lexical_fallback(text, k, data_dir, "E5 disabled by local configuration")

    try:
        from app.retrieval import index as index_mod

        built = index_mod.load_or_build(data_dir, force=force_rebuild)
    except Exception as exc:  # ModelUnavailable, missing runtime, cache/disk failure
        return _lexical_fallback(text, k, data_dir, reason=f"{type(exc).__name__}: {exc}"[:300])

    try:
        query_vector = embed.encode([text], "query")[0]
    except embed.ModelUnavailable as exc:
        return _lexical_fallback(text, k, data_dir, reason=f"{type(exc).__name__}: {exc}"[:300])

    import numpy as np

    matrix = built["matrix"]
    scores = matrix @ query_vector
    min_cosine = DEFAULT_MIN_COSINE if threshold is None else float(threshold)
    order = np.argsort(-scores)
    results = []
    for idx in order[:k]:
        score = float(scores[idx])
        if score < min_cosine:
            break
        row = built["records"][int(idx)]
        results.append(
            {
                "historical_grievance_id": row["grievance_id"],
                "category_id": row["category_id"],
                "broad_location_taluka": row["broad_location_taluka"],
                "past_status": row["status"],
                "score": round(score, 4),
                "basis": SEMANTIC_BASIS,
            }
        )
    status = "OK" if results else "NO_RELEVANT_RESULTS"
    return _base(
        mode="semantic",
        is_semantic_rag=True,
        model=embed.MODEL_NAME,
        retrieval_status=status,
        threshold=round(min_cosine, 4),
        results=results,
        stats=built["stats"],
    )
