"""Retrieval evaluation over the chronological holdout — honest metrics only.

Run (from repo root, project venv):

    set PYTHONPATH=backend
    python -m app.retrieval.evaluate --sample 120

What it reports
- category_hit@5 and MRR for semantic retrieval vs the existing lexical baseline
  (WEAK PROXIES: category agreement is not duplicate truth).
- top-1 cosine distribution for real holdout queries and for randomized unrelated pairs,
  which is what justifies (or corrects) `query.DEFAULT_MIN_COSINE`.
- wall-clock timings and peak memory.

What it deliberately does NOT report: duplicate-precision/recall, because
`evals/duplicate_gold_template.csv` has 0 labeled pairs (ground truth does not exist yet).
The query case itself is never in the evaluation corpus (corpus = train IDs only), so there
is no self-match leakage.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import time
from pathlib import Path

from app.db import DEFAULT_DATA_DIR, read_csv
from app.retrieval import embed, index, query
from app.retrieval.index import redact

EVAL_DIR = Path(__file__).resolve().parents[3] / "evals"


def _rss_mb() -> float | None:
    """Process working set in MB (Windows kernel32; None elsewhere)."""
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
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE  # pseudo-handle -1 as 64-bit
        handle = kernel32.GetCurrentProcess()
        psapi = ctypes.windll.psapi
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
            wintypes.DWORD,
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return None
        return round(counters.WorkingSetSize / (1024 * 1024), 1)
    except Exception:
        return None


def _read_ids(path: Path) -> list[str]:
    with path.open(encoding="utf-8-sig") as fp:
        return [row["grievance_id"] for row in csv.DictReader(fp)]


def _hit_at_5(results: list[dict], truth_category: str) -> int:
    return int(any(r["category_id"] == truth_category for r in results[:5]))


def _rr(results: list[dict], truth_category: str) -> float:
    for rank, r in enumerate(results[:5], start=1):
        if r["category_id"] == truth_category:
            return 1.0 / rank
    return 0.0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=int, default=120, help="holdout cases to evaluate")
    parser.add_argument("--seed", type=int, default=17)
    args = parser.parse_args(argv)

    data_dir = Path(DEFAULT_DATA_DIR)
    history = read_csv(data_dir / "mock_grievance_history.csv")
    by_id = {r["grievance_id"]: r for r in history}
    rows, _ = index.load_history(data_dir)  # canonical boolean flags for the baseline
    train_ids = set(_read_ids(EVAL_DIR / "train_ids.csv"))
    holdout_ids = [i for i in _read_ids(EVAL_DIR / "holdout_ids.csv") if i in by_id]
    gold_rows = read_csv(EVAL_DIR / "duplicate_gold_template.csv")

    corpus_rows = [r for r in rows if r["grievance_id"] in train_ids]
    holdout_sample = sorted(holdout_ids)
    random.Random(args.seed).shuffle(holdout_sample)
    holdout_sample = holdout_sample[: args.sample]

    report: dict = {
        "corpus_size": len(corpus_rows),
        "holdout_size_available": len(holdout_ids),
        "holdout_sample": len(holdout_sample),
        "duplicate_gold_labels": len(gold_rows),
        "metric_note": "category_hit@5 / MRR are weak proxies for relevance, NOT duplicate truth",
    }

    # ---- build the evaluation index over TRAIN records only (no self-match) ----
    started = time.perf_counter()
    rss_before = _rss_mb()
    corpus = index.build_corpus(data_dir)
    train_mask = [i in train_ids for i in corpus["ids"]]
    train_passages = [p for p, keep in zip(corpus["passages"], train_mask) if keep]
    train_records = [r for r, keep in zip(corpus["records"], train_mask) if keep]
    encode_started = time.perf_counter()
    matrix = embed.encode(train_passages, "passage") if train_passages else None
    encode_seconds = time.perf_counter() - encode_started
    rss_after = _rss_mb()

    report["corpus_excluded_protected"] = corpus["stats"]["excluded_protected"]
    report["encode_seconds"] = round(encode_seconds, 3)
    report["encode_rows_per_second"] = (
        round(len(train_passages) / encode_seconds, 1) if encode_seconds > 0 else None
    )
    report["matrix_mb"] = round(float(matrix.nbytes) / (1024 * 1024), 2) if matrix is not None else 0
    # Timing above is measured WITHOUT memory tracers running (tracemalloc inflates it ~8x).
    report["process_rss_delta_mb"] = (
        round(rss_after - rss_before, 1)
        if rss_before is not None and rss_after is not None
        else None
    )
    report["process_rss_peak_mb"] = rss_after if rss_after is not None else None

    semantic_hits, semantic_rr, lexical_hits, lexical_rr = [], [], [], []
    top1_scores, related_best, unrelated_max, query_seconds = [], [], [], []
    matched = 0
    from app import insights

    for gid in holdout_sample:
        case = by_id[gid]
        text = case["complaint_text"]
        if not text:
            continue
        matched += 1

        # semantic top-5 from the train matrix (threshold not applied here: metric uses raw ranks)
        q_start = time.perf_counter()
        qvec = embed.encode([text], "query")[0]
        query_seconds.append(time.perf_counter() - q_start)
        scores = matrix @ qvec
        order = list(scores.argsort())[::-1][:5]
        sem_results = [train_records[int(i)] for i in order]
        top1_scores.append(float(scores[order[0]]))
        # category-aware calibration: best score for a SAME-category record (related)
        # vs best score for a DIFFERENT-category record (strongest unrelated distractor)
        same_idx = [
            i for i, r in enumerate(train_records) if r["category_id"] == case["category_id"]
        ]
        diff_idx = [
            i for i, r in enumerate(train_records) if r["category_id"] != case["category_id"]
        ]
        if same_idx:
            related_best.append(float(scores[same_idx].max()))
        if diff_idx:
            unrelated_max.append(float(scores[diff_idx].max()))
        semantic_hits.append(_hit_at_5(sem_results, case["category_id"]))
        semantic_rr.append(_rr(sem_results, case["category_id"]))

        # lexical baseline on the same pairs, same corpus, via the existing baseline
        complaint = {
            "description_redacted": redact(text),
            "category_id": case["category_id"],
            "broad_location": case.get("broad_location_taluka", ""),
        }
        lex_results = insights.case_memory(complaint, corpus_rows, limit=5)
        lexical_hits.append(_hit_at_5(lex_results, case["category_id"]))
        lexical_rr.append(_rr(lex_results, case["category_id"]))

    def _avg(values):
        return round(sum(values) / len(values), 4) if values else None

    def _pct(values, p):
        if not values:
            return None
        ordered = sorted(values)
        idx = min(len(ordered) - 1, max(0, int(round((p / 100) * (len(ordered) - 1)))))
        return round(ordered[idx], 4)

    report.update(
        {
            "evaluated_cases": matched,
            "semantic_category_hit_at_5": _avg(semantic_hits),
            "semantic_mrr": _avg(semantic_rr),
            "lexical_category_hit_at_5": _avg(lexical_hits),
            "lexical_mrr": _avg(lexical_rr),
            "top1_cosine_p05": _pct(top1_scores, 5),
            "top1_cosine_p50": _pct(top1_scores, 50),
            "top1_cosine_p95": _pct(top1_scores, 95),
            "related_best_p05": _pct(related_best, 5),
            "related_best_p50": _pct(related_best, 50),
            "unrelated_max_p50": _pct(unrelated_max, 50),
            "unrelated_max_p95": _pct(unrelated_max, 95),
            "current_default_min_cosine": query.DEFAULT_MIN_COSINE,
            "mean_query_seconds": round(sum(query_seconds) / len(query_seconds), 4)
            if query_seconds
            else None,
            "wall_seconds": round(time.perf_counter() - started, 3),
            "limitations": [
                "No labeled duplicate pairs exist (gold template empty): duplicate precision/recall "
                "cannot be measured; category agreement is a weak proxy only.",
                "Synthetic Nanded data; results must not be presented as real-world performance.",
            ],
        }
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
