"""Privacy-filtered hybrid retrieval with an explicit lexical-only fallback."""
from __future__ import annotations

from collections import Counter
import math
import re
import time
import unicodedata
from typing import Iterable

from app.observability.local import trace
from app.retrieval import embed
from app.retrieval.index import redact

DEFAULT_MIN_COSINE = 0.84
MIN_BM25_SCORE = 4.0
RRF_CONSTANT = 60
_CANDIDATE_MULTIPLIER = 4
_MIN_CANDIDATES = 25
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "been", "by", "for", "from",
    "has", "have", "in", "is", "it", "my", "near", "no", "not", "of", "on",
    "or", "our", "please", "the", "their", "there", "this", "to", "was", "we",
    "were", "with", "you", "area", "complaint", "grievance", "issue", "problem",
})

SEMANTIC_BASIS = "multilingual-e5-small cosine similarity"
HYBRID_BASIS = "dense E5 and BM25 reciprocal-rank fusion"
LEXICAL_BASIS = "BM25 lexical fallback (LEXICAL, NOT semantic RAG)"


def _base(**overrides) -> dict:
    payload = {
        "mode": "semantic",
        "is_semantic_rag": False,
        "model": None,
        "retrieval_status": "OK",
        "threshold": None,
        "fallback_reason": None,
        "ranking_method": None,
        "results": [],
        "stats": {},
    }
    payload.update(overrides)
    return payload


def _tokens(text: str) -> list[str]:
    normalized = embed.normalize_text(text).casefold()
    words = "".join(ch if unicodedata.category(ch)[0] in {"L", "M", "N"} else " " for ch in normalized)
    return [word for word in words.split() if len(word) > 1 and word not in _STOPWORDS]


_QUERY_TERMS = {
    "रेशन": "ration",
    "राशन": "ration",
    "rashan": "ration",
    "शौचालय": "toilet",
    "shauchalay": "toilet",
    "साफ": "cleaned",
    "कचरा": "litter",
    "kachra": "litter",
    "पशुवैद्य": "veterinary",
    "pashu": "veterinary",
    "पाणी": "water", "पानी": "water", "पाण्याच्या": "water",
    "पाइप": "pipe", "पाईप": "pipe", "पाइपलाइन": "pipeline",
    "गळती": "leaking", "लीक": "leaking", "leakage": "leaking",
    "गटार": "drain", "नाली": "drain", "नाला": "drain",
    "तुंबले": "blocked", "जाम": "blocked",
    "बदबू": "smell", "दुर्गंधी": "smell",
    "खड्डे": "pothole", "गड्ढे": "pothole", "potholes": "pothole",
    "सड़क": "road", "रस्त्यावर": "road", "रस्ता": "road",
    "दिवा": "streetlight", "स्ट्रीट": "street", "लाइट": "light",
    "streetlight": "streetlights", "garbage": "waste",
    "उचलला": "collected", "उठाया": "collected",
    "नळाला": "supply", "नल": "supply", "पुरवठा": "supply",
    "आपूर्ति": "supply", "अनियमित": "irregular",

}


def _bm25_scores(query: str, passages: list[str], *, k1: float = 1.5, b: float = 0.75) -> list[float]:
    """Return Okapi BM25 scores; tokens preserve Unicode scripts."""
    query_terms = set(_tokens(query))
    query_terms.update(_QUERY_TERMS[token] for token in tuple(query_terms) if token in _QUERY_TERMS)
    # Local lexical expansion only. Keep the original script and score only
    # actual corpus matches. Never inject a category ID or relax thresholds.
    if {"street", "light"} <= query_terms or "streetlight" in query_terms:
        query_terms.update(("streetlight", "streetlights"))
        if "बंद" in query_terms:
            query_terms.update(("switched", "off"))
    if "कचरा" in query_terms and "collected" in query_terms:
        query_terms.update(("waste", "collection"))
    documents = [_tokens(passage) for passage in passages]
    if not query_terms or not documents:
        return [0.0] * len(documents)

    document_frequency: Counter[str] = Counter()
    for document in documents:
        document_frequency.update(set(document))

    average_length = sum(map(len, documents)) / len(documents) or 1.0
    scores = []
    for document in documents:
        frequencies = Counter(document)
        score = 0.0
        if len(query_terms) >= 3 and len(query_terms.intersection(frequencies)) < 2:
            scores.append(score)
            continue
        for term in query_terms:
            frequency = frequencies.get(term, 0)
            if not frequency:
                continue
            idf = math.log(
                1.0 + (len(documents) - document_frequency[term] + 0.5)
                / (document_frequency[term] + 0.5)
            )
            denominator = frequency + k1 * (
                1.0 - b + b * len(document) / average_length
            )
            score += idf * frequency * (k1 + 1.0) / denominator
        scores.append(score)
    return scores


def _normalized_location(value: str) -> str:
    return " ".join(embed.normalize_text(value).casefold().split())


def _rank_candidates(
    query_text: str,
    built: dict,
    query_vector,
    *,
    k: int,
    threshold: float,
    category_id: str | None = None,
    allowed_locations: Iterable[str] | None = None,
    strategy: str = "hybrid",
    min_bm25_score: float = 0.0,
) -> tuple[list[dict], dict]:
    """Rank one already-built corpus; internal strategy is also used by dev evaluation."""
    if strategy not in {"hybrid", "dense", "bm25"}:
        raise ValueError(f"unknown retrieval strategy: {strategy!r}")
    if strategy in {"hybrid", "dense"} and query_vector is None:
        raise ValueError("dense retrieval requires a query vector")

    normalized_category = (category_id or "").strip().upper()
    if normalized_category and not re.fullmatch(r"C\d{3,}", normalized_category):
        raise ValueError("category_id must be a Category Master ID")
    locations = None
    if allowed_locations is not None:
        locations = {_normalized_location(location) for location in allowed_locations}
        locations.discard("")

    records = built["records"]
    passages = built["passages"]
    indices = [
        i for i, row in enumerate(records)
        if not any(row.get(flag) for flag in ("sensitive", "identity_hiding", "protected_disclosure_review"))
        and (not normalized_category or row["category_id"] == normalized_category)
        and (
            locations is None
            or _normalized_location(row.get("broad_location_taluka", "")) in locations
        )
    ]
    limit = max(_MIN_CANDIDATES, k * _CANDIDATE_MULTIPLIER)
    dense_ranks: dict[int, int] = {}
    dense_scores: dict[int, float] = {}
    if query_vector is not None and strategy in {"hybrid", "dense"} and indices:
        matrix = built["matrix"][indices]
        scores = matrix @ query_vector
        order = sorted(range(len(indices)), key=lambda i: (-float(scores[i]), records[indices[i]]["grievance_id"]))
        for rank, local_index in enumerate(order[:limit], start=1):
            score = float(scores[local_index])
            if not math.isfinite(score) or score > 1.00001:
                raise ValueError("Invalid embedding similarity")
            if score < threshold:
                break
            source_index = indices[local_index]
            dense_ranks[source_index] = rank
            dense_scores[source_index] = score

    # Calculate IDF before narrowing to the authorized candidate set. A single
    # in-scope record would otherwise score below threshold even on exact text.
    safe = [i for i, row in enumerate(records) if not any(
        row.get(flag) for flag in ("sensitive", "identity_hiding", "protected_disclosure_review"))]
    scores_by_index = dict(zip(safe, _bm25_scores(query_text, [passages[i] for i in safe])))
    lexical_scores = [scores_by_index[i] for i in indices]
    lexical_order = sorted(
        range(len(indices)),
        key=lambda i: (-lexical_scores[i], records[indices[i]]["grievance_id"]),
    )
    lexical_ranks: dict[int, int] = {}
    lexical_score_by_index: dict[int, float] = {}
    for rank, local_index in enumerate(lexical_order[:limit], start=1):
        score = lexical_scores[local_index]
        if score < min_bm25_score or score <= 0:
            break
        source_index = indices[local_index]
        lexical_ranks[source_index] = rank
        lexical_score_by_index[source_index] = score

    if strategy == "dense":
        candidate_indices = set(dense_ranks)
    elif strategy == "bm25":
        candidate_indices = set(lexical_ranks)
    else:
        candidate_indices = set(dense_ranks) | set(lexical_ranks)

    def ranking_score(source_index: int) -> float:
        if strategy == "dense":
            return 1.0 / (RRF_CONSTANT + dense_ranks[source_index])
        if strategy == "bm25":
            return lexical_score_by_index[source_index]
        return (
            (1.0 / (RRF_CONSTANT + dense_ranks[source_index]) if source_index in dense_ranks else 0.0)
            + (1.0 / (RRF_CONSTANT + lexical_ranks[source_index]) if source_index in lexical_ranks else 0.0)
        )

    ranked = sorted(
        candidate_indices,
        key=lambda i: (
            -ranking_score(i),
            -dense_scores.get(i, 0.0),
            -lexical_score_by_index.get(i, 0.0),
            records[i]["grievance_id"],
        ),
    )[:k]

    results = []
    for source_index in ranked:
        row = records[source_index]
        dense_score = dense_scores.get(source_index)
        lexical_score = lexical_score_by_index.get(source_index)
        if strategy == "hybrid":
            basis = HYBRID_BASIS if dense_score is not None and lexical_score is not None else (
                SEMANTIC_BASIS if dense_score is not None else "BM25 lexical relevance"
            )
            score = ranking_score(source_index)
            explanation = (
                "Both dense and lexical rankings contributed."
                if dense_score is not None and lexical_score is not None
                else ("Dense similarity passed the configured threshold." if dense_score is not None
                      else "BM25 matched complaint terms.")
            )
        elif strategy == "dense":
            basis = SEMANTIC_BASIS
            score = dense_score or 0.0
            explanation = "Dense similarity passed the configured threshold."
        else:
            basis = LEXICAL_BASIS
            score = lexical_score or 0.0
            explanation = "BM25 matched complaint terms; no semantic score is claimed."

        results.append({
            "historical_grievance_id": row["grievance_id"],
            "category_id": row["category_id"],
            "broad_location_taluka": row.get("broad_location_taluka", ""),
            "past_status": row.get("status", ""),
            "resolution_signals": row.get("resolution_signals", []),
            "score": round(float(score), 6),
            "rrf_score": round(ranking_score(source_index), 6),
            "dense_score": round(dense_score, 4) if dense_score is not None else None,
            "bm25_score": round(lexical_score, 4) if lexical_score is not None else None,
            "basis": basis,
            "retrieval_explanation": explanation,
        })

    return results, {
        "eligible_records": len(indices),
        "dense_candidates": len(dense_ranks),
        "lexical_candidates": len(lexical_ranks),
        "ranking_method": "reciprocal_rank_fusion" if strategy == "hybrid" else strategy,
    }


def _lexical_fallback(
    query: str,
    k: int,
    data_dir,
    reason: str,
    category_id: str | None,
    allowed_locations: Iterable[str] | None,
) -> dict:
    """BM25 fallback over the canonical, protected-record-filtered corpus."""
    try:
        from app.retrieval import index as index_mod

        corpus = index_mod.build_corpus(data_dir)
        results, rank_stats = _rank_candidates(
            query,
            corpus,
            None,
            k=k,
            threshold=DEFAULT_MIN_COSINE,
            category_id=category_id,
            allowed_locations=allowed_locations,
            strategy="bm25",
            min_bm25_score=MIN_BM25_SCORE,
        )
        stats = {**corpus["stats"], **rank_stats}
        return _base(
            mode="lexical_fallback",
            is_semantic_rag=False,
            model=None,
            retrieval_status="FALLBACK_LEXICAL" if results else "NO_RELEVANT_RESULTS",
            fallback_reason=reason,
            ranking_method="bm25",
            results=results,
            stats=stats,
        )
    except Exception as exc:
        return _base(
            mode="lexical_fallback",
            retrieval_status="NO_RESULTS",
            fallback_reason=f"BM25_FALLBACK_FAILED:{type(exc).__name__}",
            ranking_method="bm25",
        )


def _search(
    query: str,
    k: int = 5,
    *,
    threshold: float | None = None,
    data_dir=None,
    force_rebuild: bool = False,
    category_id: str | None = None,
    allowed_locations: Iterable[str] | None = None,
) -> dict:
    """Return privacy-filtered hybrid evidence or an explicit no-result/fallback state."""
    if k < 1:
        raise ValueError("k must be >= 1")
    text = redact(embed.normalize_text(query))
    if not text:
        return _base(retrieval_status="EMPTY_QUERY", mode="none")

    min_cosine = DEFAULT_MIN_COSINE if threshold is None else float(threshold)
    if not math.isfinite(min_cosine) or not 0.0 <= min_cosine <= 1.0:
        raise ValueError("threshold must be between 0 and 1")
    if not embed.enabled():
        return _lexical_fallback(
            text, k, data_dir, "E5 disabled by local configuration",
            category_id, allowed_locations,
        )

    try:
        from app.retrieval import index as index_mod

        built = index_mod.load_or_build(data_dir, force=force_rebuild)
        query_vector = embed.encode([text], "query")[0]
    except Exception as exc:
        return _lexical_fallback(
            text, k, data_dir, f"E5_OR_INDEX_UNAVAILABLE:{type(exc).__name__}",
            category_id, allowed_locations,
        )

    try:
        results, rank_stats = _rank_candidates(
            text,
            built,
            query_vector,
            k=k,
            threshold=min_cosine,
            category_id=category_id,
            allowed_locations=allowed_locations,
            min_bm25_score=MIN_BM25_SCORE,
        )
    except (ValueError, IndexError, TypeError, ArithmeticError) as exc:
        return _lexical_fallback(text, k, data_dir, f"INVALID_DENSE_RANKING:{type(exc).__name__}",
                                 category_id, allowed_locations)
    safe_stats = {key: value for key, value in built["stats"].items() if key != "cache_path"}
    stats = {**safe_stats, **rank_stats}
    return _base(
        mode="semantic",
        is_semantic_rag=True,
        model=embed.MODEL_NAME,
        retrieval_status="OK" if results else "NO_RELEVANT_RESULTS",
        threshold=round(min_cosine, 4),
        ranking_method="reciprocal_rank_fusion",
        results=results,
        stats=stats,
    )


def search(
    query: str,
    k: int = 5,
    *,
    threshold: float | None = None,
    data_dir=None,
    force_rebuild: bool = False,
    category_id: str | None = None,
    allowed_locations: Iterable[str] | None = None,
) -> dict:
    """Run shared retrieval and record only sanitized result metadata."""
    started = time.perf_counter()
    try:
        result = _search(
            query,
            k,
            threshold=threshold,
            data_dir=data_dir,
            force_rebuild=force_rebuild,
            category_id=category_id,
            allowed_locations=allowed_locations,
        )
    except (TypeError, ValueError) as exc:
        trace("retrieval_error", {
            "component": "retrieval",
            "scenario": "hybrid_search",
            "error_type": type(exc).__name__,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        })
        raise

    results = result.get("results") or []
    trace("retrieval_search", {
        "component": "retrieval",
        "scenario": "hybrid_search",
        "mode": result.get("mode"),
        "retrieval_status": result.get("retrieval_status"),
        "retrieval_mode": result.get("mode"),
        "ranking_method": result.get("ranking_method"),
        "retrieved_case_ids": [item.get("historical_grievance_id") for item in results],
        "result_count": len(results),
        "fallback_used": not bool(result.get("is_semantic_rag")),
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    })
    return result
