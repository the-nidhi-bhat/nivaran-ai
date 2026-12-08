"""M5 — Rootcause Radar: explainable candidate incident grouping.

Nidhi-owned service built on the deterministic, pure ``insights`` helpers. It
NEVER merges, deletes or auto-closes a grievance: every candidate group keeps
all original IDs and is only a REVIEW_REQUIRED proposal for an officer.

Signals combined into an explicit rationale:
- M1 semantic similarity (multilingual-e5-small; labelled, best-effort),
- same canonical category,
- same broad locality,
- submission-date time-window overlap.

Every original grievance ID is preserved. Persistence/approval goes through the
documented Samruddhi contract ``POST /api/incident-groups/review`` (not invented
here) — see docs/M4_CONTRACT_GAPS.md.
"""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.insights import incident_candidates

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2].parent / "data"


def _load_history(data_dir: Optional[str] = None) -> List[Dict[str, Any]]:
    path = Path(data_dir or DEFAULT_DATA_DIR) / "mock_grievance_history.csv"
    rows: List[Dict[str, Any]] = []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            rows.append(r)
    return rows


def _to_case(row: Dict[str, Any]) -> Dict[str, Any]:
    """Map a history row to the case shape the pure insights helpers expect."""
    loc = (row.get("broad_location_taluka") or "").strip() or \
          (row.get("broad_location_locality") or "").strip()
    return {
        "grievance_id": row.get("grievance_id", ""),
        "complaint_text": row.get("complaint_text", ""),
        "description_redacted": row.get("complaint_text", ""),
        "category_id": row.get("category_id", ""),
        "broad_location": loc,
        "broad_location_taluka": row.get("broad_location_taluka", ""),
        "submission_date": row.get("submission_date", ""),
        "status": row.get("status", ""),
        "sensitive": str(row.get("sensitive", "")).strip().lower() == "true",
        "identity_hiding": str(row.get("identity_hiding", "")).strip().lower() == "true",
        "resolution_text": row.get("resolution_text", ""),
    }


def _parse_day(value: str) -> Optional[date]:
    try:
        return date.fromisoformat(value[:10])
    except (ValueError, TypeError):
        return None


def _semantic_scores(cases: List[Dict[str, Any]]) -> Dict[tuple, float]:
    """Best-effort E5 cosine between complaints; NEVER gates policy/merge."""
    scores: Dict[tuple, float] = {}
    try:
        from app.retrieval import embed
        texts = [embed.normalize_text(c["complaint_text"]) for c in cases]
        vecs = embed.encode(texts, "passage")
        for i in range(len(cases)):
            for j in range(i + 1, len(cases)):
                scores[(cases[i]["grievance_id"], cases[j]["grievance_id"])] = \
                    round(float(vecs[i] @ vecs[j]), 4)
    except Exception:
        # Model unavailable → semantic signal absent, never fabricated.
        pass
    return scores


def build_candidate_groups(
    cases: Optional[List[Dict[str, Any]]] = None,
    *,
    data_dir: Optional[str] = None,
    time_window_days: int = 14,
) -> List[Dict[str, Any]]:
    """Return explainable REVIEW_REQUIRED candidate groups (no merging)."""
    raw = cases if cases is not None else [_to_case(r) for r in _load_history(data_dir)]
    cases = [c if "broad_location" in c else _to_case(c) for c in raw]

    # Start from the deterministic category+locality baseline (skips DRAFT and
    # protected cases, never deletes/merges).
    base = incident_candidates(cases)
    member_ids = {gid for group in base for gid in group["grievance_ids"]}
    sem = _semantic_scores([c for c in cases if c["grievance_id"] in member_ids])
    by_id = {c["grievance_id"]: c for c in cases}

    enriched: List[Dict[str, Any]] = []
    for group in base:
        ids = group["grievance_ids"]
        signals: List[str] = []

        # Category + locality are already the baseline key.
        signals.append("same_category_and_broad_locality")

        # Time-window overlap: do any two cases fall within the window?
        days = [_parse_day(by_id[i].get("submission_date", "")) for i in ids]
        valid = [d for d in days if d is not None]
        time_overlap = any(
            abs((a - b).days) <= time_window_days
            for idx, a in enumerate(valid) for b in valid[idx + 1:]
        )
        if time_overlap:
            signals.append(f"submission_dates_within_{time_window_days}_days")

        # Semantic similarity (best-effort, advisory only).
        pair_scores = [
            score for idx, first in enumerate(ids) for second in ids[idx + 1:]
            if (score := sem.get((first, second), sem.get((second, first)))) is not None
        ]
        max_sem = max(pair_scores) if pair_scores else None
        semantic_note = "unavailable"
        if max_sem is not None:
            semantic_note = f"max_e5_cosine={max_sem} (advisory, uncalibrated)"
            if max_sem >= 0.80:
                signals.append("high_semantic_similarity_advisory")

        enriched.append({
            "candidate_key": group["candidate_key"],
            "category_id": group["category_id"],
            "broad_location": group["broad_location"],
            "grievance_ids": ids,  # every original ID preserved, never merged
            "count": group["count"],
            "status": "REVIEW_REQUIRED",
            "signals": signals,
            "rationale": (
                f"Candidate group: {group['count']} grievances in category "
                f"{group['category_id']} at {group['broad_location']}. "
                f"Signals: {', '.join(signals) or 'category+locality only'}. "
                f"Semantic: {semantic_note}. Officer review required; "
                "no grievances were merged or closed."
            ),
            "semantic_max_cosine": max_sem,
            "evidence_fields": ["grievance_ids", "category_id", "broad_location",
                                "signals", "semantic_max_cosine"],
        })
    return enriched
