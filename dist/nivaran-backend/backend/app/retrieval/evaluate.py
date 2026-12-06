"""Development-only hybrid retrieval evaluation over permitted training records.

Run from the repository root with ``PYTHONPATH=backend``. This evaluator never reads
the sealed holdout IDs or labels; its multilingual queries and category labels are
hand-authored development fixtures, not duplicate ground truth.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from app.db import DEFAULT_DATA_DIR
from app.retrieval import embed, index, query
from app.retrieval.index import redact

DEV_FIXTURES = (
    ("en-road", "Long stretch of road has deep potholes and broken asphalt.", "C001"),
    ("hi-road", "सड़क पर बड़े गड्ढे हैं और गाड़ी चलाना मुश्किल है।", "C001"),
    ("en-water", "Drinking water pipeline is leaking continuously outside homes.", "C003"),
    ("mr-water", "पाण्याच्या पाइपलाइनमधून सतत गळती होत आहे.", "C003"),
    ("hi-drain", "नाली बंद है और बारिश का पानी सड़क पर जमा हो रहा है।", "C008"),
    ("en-light", "Street light is not working on the road after dark.", "C009"),
    ("mr-school", "शाळेच्या इमारतीच्या छताची दुरुस्ती हवी आहे.", "C020"),
    ("en-ration", "Ration shop did not provide the monthly food supplies.", "C025"),
)
NEGATIVE_FIXTURES = (
    "A distant exoplanet has unusual orbital resonance around a binary star.",
    "मंगल ग्रह से प्राप्त नमूनों में प्राचीन सूक्ष्मजीव खोजे गए।",
)


def _read_training_ids(path: Path) -> set[str]:
    import csv

    with path.open(encoding="utf-8-sig", newline="") as stream:
        return {row["grievance_id"] for row in csv.DictReader(stream)}


def _rss_mb() -> float | None:
    """Return process working set in MB on Windows, otherwise None."""
    try:
        import ctypes
        from ctypes import wintypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi = ctypes.windll.psapi
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
            wintypes.DWORD,
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        if not psapi.GetProcessMemoryInfo(
            kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
        ):
            return None
        return round(counters.WorkingSetSize / (1024 * 1024), 1)
    except Exception:
        return None


def _reciprocal_rank(results: list[dict], expected: str) -> float:
    for rank, row in enumerate(results[:5], start=1):
        if row["category_id"] == expected:
            return 1.0 / rank
    return 0.0


def _category_recall_at_5(results: list[dict], expected: str, eligible_count: int) -> float:
    if not eligible_count:
        return 0.0
    retrieved = sum(row["category_id"] == expected for row in results[:5])
    return retrieved / eligible_count


def _evaluate_strategy(corpus: dict, vectors, *, strategy: str) -> tuple[dict, list[list[dict]]]:
    per_query, results_by_query, misses = [], [], []
    for query_index, (fixture_id, query_text, expected_category) in enumerate(DEV_FIXTURES):
        started = time.perf_counter()
        results, _ = query._rank_candidates(
            redact(query_text),
            corpus,
            vectors[query_index],
            k=5,
            threshold=query.DEFAULT_MIN_COSINE,
            strategy=strategy,
            min_bm25_score=(
                query.MIN_BM25_SCORE if strategy == "hybrid" else 0.0
            ),
        )
        elapsed = time.perf_counter() - started
        eligible_count = sum(
            record["category_id"] == expected_category for record in corpus["records"]
        )
        per_query.append({
            "top1_category_accuracy": int(bool(results) and results[0]["category_id"] == expected_category),
            "category_hit_at_5": int(any(
                row["category_id"] == expected_category for row in results
            )),
            "category_recall_at_5": _category_recall_at_5(
                results, expected_category, eligible_count
            ),
            "mrr_at_5": _reciprocal_rank(results, expected_category),
            "query_seconds": elapsed,
        })
        if not results or results[0]["category_id"] != expected_category:
            misses.append(fixture_id)
        results_by_query.append(results)

    count = len(per_query) or 1
    return ({
        "category_accuracy_at_1": round(sum(row["top1_category_accuracy"] for row in per_query) / count, 4),
        "category_hit_at_5": round(sum(row["category_hit_at_5"] for row in per_query) / count, 4),
        "category_recall_at_5": round(sum(row["category_recall_at_5"] for row in per_query) / count, 6),
        "mrr_at_5": round(sum(row["mrr_at_5"] for row in per_query) / count, 4),
        "mean_query_ranking_seconds": round(sum(row["query_seconds"] for row in per_query) / count, 6),
        "fixtures": len(per_query),
        "category_miss_fixture_ids": misses,
    }, results_by_query)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path(DEFAULT_DATA_DIR))
    args = parser.parse_args(argv)

    train_ids_path = Path(__file__).resolve().parents[3] / "evals" / "train_ids.csv"
    train_ids = _read_training_ids(train_ids_path)
    rss_before = _rss_mb()
    model_load_started = time.perf_counter()
    embed.get_encoder()
    model_load_seconds = time.perf_counter() - model_load_started
    build_started = time.perf_counter()
    corpus = index.load_or_build(args.data_dir, include_ids=train_ids)
    build_seconds = time.perf_counter() - build_started

    query_texts = [redact(fixture[1]) for fixture in DEV_FIXTURES]
    query_started = time.perf_counter()
    vectors = embed.encode(query_texts, "query")
    query_encode_seconds = time.perf_counter() - query_started

    strategies = {}
    strategy_results = {}
    for name in ("dense", "bm25", "hybrid"):
        strategies[name], strategy_results[name] = _evaluate_strategy(
            corpus, vectors, strategy=name
        )

    negative_started = time.perf_counter()
    negative_vectors = embed.encode(list(NEGATIVE_FIXTURES), "query")
    negative_results = {"dense": [], "bm25_raw": [], "bm25_thresholded": [], "hybrid": []}
    for text, vector in zip(NEGATIVE_FIXTURES, negative_vectors):
        for strategy, key, min_bm25_score in (
            ("dense", "dense", 0.0),
            ("bm25", "bm25_raw", 0.0),
            ("bm25", "bm25_thresholded", query.MIN_BM25_SCORE),
            ("hybrid", "hybrid", query.MIN_BM25_SCORE),
        ):
            results, _ = query._rank_candidates(
                redact(text),
                corpus,
                vector,
                k=5,
                threshold=query.DEFAULT_MIN_COSINE,
                strategy=strategy,
                min_bm25_score=min_bm25_score,
            )
            negative_results[key].append(results)
    negative_seconds = time.perf_counter() - negative_started
    rss_after = _rss_mb()

    privacy_safe = all(
        not ({"complaint_text", "resolution_text", "description_private"} & result.keys())
        for result_set in (*strategy_results.values(), *negative_results.values())
        for results in result_set
        for result in results
    )
    report = {
        "evaluation_type": "hand-authored development fixtures; not duplicate ground truth",
        "holdout_accessed": False,
        "corpus_train_ids": len(train_ids),
        "eligible_records": len(corpus["records"]),
        "protected_records_excluded": corpus["stats"]["excluded_protected"],
        "model": embed.MODEL_NAME,
        "embedding_mode": "genuine local E5 inference",
        "model_load_seconds": round(model_load_seconds, 3),
        "embedding_cache_hit": corpus["stats"]["cache_hit"],
        "index_build_seconds": round(build_seconds, 3),
        "query_embedding_seconds": round(query_encode_seconds, 3),
        "query_embedding_seconds_per_fixture": round(
            query_encode_seconds / len(DEV_FIXTURES), 6
        ),
        "negative_query_embedding_and_ranking_seconds": round(negative_seconds, 3),
        "matrix_mb": corpus["stats"]["matrix_mb"],
        "process_rss_delta_mb": (
            round(rss_after - rss_before, 1)
            if rss_before is not None and rss_after is not None else None
        ),
        "default_min_cosine": query.DEFAULT_MIN_COSINE,
        "minimum_bm25_score": query.MIN_BM25_SCORE,
        "strategies": strategies,
        "negative_query_results": {
            strategy: {
                "count": len(results),
                "false_positive_rate": round(
                    sum(bool(items) for items in results) / len(results), 4
                ),
                "returned_any": [bool(items) for items in results],
            }
            for strategy, results in negative_results.items()
        },
        "privacy_metadata_only": privacy_safe,
        "limitations": [
            "Category accuracy, category hit/recall and MRR use hand-authored category fixtures; they are weak relevance proxies, not duplicate precision or recall.",
            "Only synthetic Nanded demonstration records are indexed; results are not official or generalizable.",
            "Two negative queries are a smoke check, not a calibrated rejection benchmark.",
        ],
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if privacy_safe else 1


if __name__ == "__main__":
    raise SystemExit(main())
