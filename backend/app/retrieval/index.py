"""Local vector index over the 800 synthetic historical complaints.

Facts enforced here (never assumed elsewhere):
- Records come from `data/mock_grievance_history.csv` via the existing `app.db.read_csv`.
- Grievance IDs are preserved verbatim; nothing is renamed or merged.
- The Category Master (`data/grievance_category_master.csv`) is the canonical source of
  `sensitive` / `identity_hiding`; history columns are cross-checked and OR-ed as a guard.
- Protected records (sensitive OR identity_hiding) are EXCLUDED from the general index.
- Indexed text is redacted (phone/email) and free text is never returned to callers —
  only IDs, scores and non-sensitive metadata.
- The embedding matrix is cached outside the repository so cached vectors are never committed.
"""
from __future__ import annotations

import hashlib
import re
import os
import tempfile
import time
from pathlib import Path

from app.db import DEFAULT_DATA_DIR, read_csv
from app.retrieval import embed

INDEX_VERSION = "v2"

_PROTECTED_RESULT_FIELDS = (
    "grievance_id",
    "category_id",
    "broad_location_taluka",
    "broad_location_locality",
    "status",
    "submission_date",
    "sla_days",
)


def redact(text: str) -> str:
    """Mirror of app.main.redact (kept local so importing this package never boots FastAPI).

    Demonstration masking only — not a complete PII recognizer. Never store or index raw
    phone/email content from a real deployment.
    """
    import re

    text = re.sub(r"(?<!\d)(?:\+91[- ]?)?[6-9]\d{9}(?!\d)", "[PHONE]", str(text or ""))
    text = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[EMAIL]", text)
    return text


def _data_dir(data_dir=None) -> Path:
    return Path(data_dir or os.environ.get("NIVARAN_DATA_DIR") or DEFAULT_DATA_DIR)


def load_history(data_dir=None, include_ids: set[str] | None = None) -> tuple[list[dict], dict]:
    """Load history joined with canonical Category Master flags.

    Returns (rows, stats). `sensitive`/`identity_hiding` on each row are booleans derived
    from the Category Master (authoritative) OR-ed with the history column as a guard.
    """
    source = _data_dir(data_dir)
    categories = {c["category_id"]: c for c in read_csv(source / "grievance_category_master.csv")}
    raw = read_csv(source / "mock_grievance_history.csv")
    if not raw:
        raise ValueError("history CSV is empty")
    rows: list[dict] = []
    flag_mismatch = 0
    unknown_category = 0
    for rec in raw:
        if include_ids is not None and rec["grievance_id"] not in include_ids:
            continue
        cat = categories.get(rec["category_id"])
        if cat is None:
            unknown_category += 1
            continue
        # Fail closed on unknown flag encodings and independent disclosure holds.
        row_sensitive = any(str(value).strip().casefold() not in {"false", "0"} for value in (
            cat.get("sensitive"), rec.get("sensitive"), rec.get("protected_disclosure_review", False)))
        row_hidden = any(str(value).strip().casefold() not in {"false", "0"} for value in (
            cat.get("identity_hiding"), rec.get("identity_hiding")))
        if cat["sensitive"] != rec.get("sensitive") or cat["identity_hiding"] != rec.get(
            "identity_hiding"
        ):
            flag_mismatch += 1
        out = {
            "grievance_id": rec["grievance_id"],
            "category_id": rec["category_id"],
            "category": rec.get("category", cat.get("category", "")),
            "subcategory": rec.get("subcategory", cat.get("subcategory", "")),
            "broad_location_taluka": rec.get("broad_location_taluka", ""),
            "broad_location_locality": rec.get("broad_location_locality", ""),
            "status": rec.get("status", ""),
            "submission_date": rec.get("submission_date", ""),
            "sla_days": rec.get("sla_days", ""),
            "sensitive": row_sensitive,
            "identity_hiding": row_hidden,
            "complaint_text": rec.get("complaint_text", ""),
            # Internal only (needed by insights.case_memory); never leaves this package's
            # result payloads, which expose non-sensitive metadata exclusively.
            "resolution_text": rec.get("resolution_text", ""),
        }
        rows.append(out)
    stats = {
        "history_rows": len(raw),
        "loaded_rows": len(rows),
        "unknown_category_rows": unknown_category,
        "flag_mismatch_rows": flag_mismatch,
        "canonical_categories": len(categories),
    }
    return rows, stats


def build_corpus(data_dir=None, include_ids: set[str] | None = None) -> dict:
    """Build the non-protected corpus (records + redacted passages). No vectors here."""
    rows, stats = load_history(data_dir, include_ids=include_ids)
    protected = [r for r in rows if r["sensitive"] or r["identity_hiding"]]
    eligible = [r for r in rows if not (r["sensitive"] or r["identity_hiding"])]
    records = [{k: r[k] for k in _PROTECTED_RESULT_FIELDS} for r in eligible]
    for record, row in zip(records, eligible):
        # Report only a closed vocabulary of recorded historical actions.
        words = set(re.findall(r"[a-z]+", row["resolution_text"].casefold()))
        record["resolution_signals"] = sorted(words & {
            "inspection", "coordination", "review", "cleaning", "repair", "referred", "maintenance"
        }) if row["status"] in {"Resolved","Closed"} else []
    passages = [redact(r["complaint_text"]) for r in eligible]
    ids = [r["grievance_id"] for r in eligible]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate grievance IDs in eligible corpus")
    stats.update(
        {
            "eligible_records": len(records),
            "excluded_protected": len(protected),
            "dataset_digest": _digest(ids, passages),
        }
    )
    return {"records": records, "passages": passages, "ids": ids, "stats": stats}


def _digest(ids: list[str], passages: list[str]) -> str:
    h = hashlib.sha256()
    h.update(INDEX_VERSION.encode())
    h.update(embed.MODEL_NAME.encode())
    h.update(embed.model_cache_fingerprint().encode())
    for i, p in zip(ids, passages):
        h.update(i.encode("utf-8"))
        h.update(p.encode("utf-8"))
    return h.hexdigest()


def cache_dir() -> Path:
    """Cache lives outside the repo (temp dir or explicit env var) so vectors are never committed."""
    custom = os.environ.get("NIVARAN_RETRIEVAL_CACHE_DIR")
    path = Path(custom) if custom else Path(tempfile.gettempdir()) / "nivaran-retrieval-cache"
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_or_build(
    data_dir=None,
    force: bool = False,
    include_ids: set[str] | None = None,
) -> dict:
    """Return {'matrix','records','stats'} with exact normalized vectors, cached on disk.

    Raises app.retrieval.embed.ModelUnavailable when the embedding model cannot run.
    """
    import numpy as np

    corpus = build_corpus(data_dir, include_ids=include_ids)
    digest = corpus["stats"]["dataset_digest"]
    cache_path = cache_dir() / f"index-{digest[:24]}.npz"
    stats = dict(corpus["stats"])
    started = time.perf_counter()

    if cache_path.exists() and not force:
        try:
            with np.load(cache_path) as data:
                matrix = data["matrix"]
                cached_ids = [str(x) for x in data["ids"]]
        except Exception:
            matrix, cached_ids = None, []  # corrupt/incompatible cache -> rebuild below
        if (cached_ids == corpus["ids"] and matrix is not None and matrix.ndim == 2
                and matrix.shape[0] == len(corpus["ids"]) and matrix.shape[1] > 0
                and matrix.dtype.kind == "f" and np.isfinite(matrix).all()
                and np.all(np.linalg.norm(matrix, axis=1) > 0)):
            stats.update(
                {
                    "cache_hit": True,
                    "cache_path": str(cache_path),
                    "encode_seconds": 0.0,
                    "model": embed.MODEL_NAME,
                }
            )
            stats.update(_matrix_stats(matrix))
            stats["total_seconds"] = round(time.perf_counter() - started, 3)
            return {
                "matrix": matrix.astype("float32"),
                "records": corpus["records"],
                "passages": corpus["passages"],
                "stats": stats,
            }

    encode_started = time.perf_counter()
    matrix = embed.encode(corpus["passages"], "passage")
    encode_seconds = time.perf_counter() - encode_started
    if matrix.shape[0] != len(corpus["ids"]):
        raise ValueError("embedding count does not match corpus size")
    np.savez_compressed(cache_path, matrix=matrix, ids=np.array(corpus["ids"], dtype="U64"))
    stats.update(
        {
            "cache_hit": False,
            "cache_path": str(cache_path),
            "encode_seconds": round(encode_seconds, 3),
            "model": embed.MODEL_NAME,
        }
    )
    stats.update(_matrix_stats(matrix))
    stats["total_seconds"] = round(time.perf_counter() - started, 3)
    return {
        "matrix": matrix,
        "records": corpus["records"],
        "passages": corpus["passages"],
        "stats": stats,
    }


def _matrix_stats(matrix) -> dict:
    return {
        "vector_dim": int(matrix.shape[1]) if matrix.ndim == 2 and matrix.size else 0,
        "matrix_mb": round(float(matrix.nbytes) / (1024 * 1024), 2),
    }
