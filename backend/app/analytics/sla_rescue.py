"""M6 — SLA Rescue: deterministic pre-breach risk assessment.

Nidhi-owned. Built on the pure, deterministic ``app.insights.sla_watch`` and
Category Master SLAs. NO trained model is claimed: the project health flag
reports ``sla_model_trained: False``, so this is an explicitly labelled
DETERMINISTIC BASELINE, not predictive AI.

Historical synthetic resolution durations are summarized for transparency
only (median days per category) and never fabricated into a risk score.

Persistence (alerts / escalation / outbox) is NOT implemented here — the exact
contracts are documented in docs/M4_CONTRACT_GAPS.md for Samruddhi. This module
only computes transparent, auditable signals and never writes to the DB.
"""
from __future__ import annotations

import csv
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.insights import sla_watch

DATA_DIR = Path(__file__).resolve().parents[2].parent / "data"
PRE_BREACH_HOURS = 24.0


def _parse_day(value: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def _load_category_slas(data_dir: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    path = Path(data_dir) if data_dir else DATA_DIR / "grievance_category_master.csv"
    out: Dict[str, Dict[str, Any]] = {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            try:
                sla_days = int(row.get("sla_days") or 0)
            except ValueError:
                sla_days = 0
            out[row["category_id"]] = {
                "sla_days": sla_days,
                "sensitive": str(row.get("sensitive")) == "True",
                "identity_hiding": str(row.get("identity_hiding")) == "True",
            }
    return out


def historical_duration_baseline(data_dir: Optional[str] = None) -> Dict[str, Any]:
    """Median resolution days per category from synthetic history, labelled baseline.

    Pure descriptive statistics on demonstration data; NOT a trained predictor.
    """
    path = Path(data_dir) if data_dir else DATA_DIR / "mock_grievance_history.csv"
    buckets: Dict[str, List[float]] = {}
    total = 0
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            total += 1
            start = _parse_day(row.get("submission_date", ""))
            end = _parse_day(row.get("resolution_date", ""))
            if not start or not end or end < start:
                continue
            days = (end - start).total_seconds() / 86400.0
            buckets.setdefault(row.get("category_id", ""), []).append(round(days, 2))
    medians = {
        cat: round(statistics.median(vals), 2)
        for cat, vals in buckets.items() if vals
    }
    return {
        "analysis_mode": "DETERMINISTIC_DESCRIPTIVE_BASELINE_NOT_PREDICTIVE_AI",
        "model_trained": False,
        "history_rows": total,
        "median_resolution_days_by_category": medians,
    }


def assess_pre_breach(
    cases: List[Dict[str, Any]],
    *,
    as_of: Optional[datetime] = None,
    data_dir: Optional[str] = None,
    pre_breach_hours: float = PRE_BREACH_HOURS,
) -> Dict[str, Any]:
    """Determine which cases are overdue / due soon via deterministic rules.

    Never auto-closes, auto-escalates or auto-rejects. Sensitive/identity-hidden
    cases are flagged for human review; escalation requires officer authorization
    through the documented backend contract.
    """
    clock = as_of or datetime.now(timezone.utc)
    slas = _load_category_slas(data_dir)

    # Use the teammate's deterministic pure function for the core watch list.
    watch = sla_watch(cases, as_of=clock)

    alerts: List[Dict[str, Any]] = []
    for item in watch:
        gid = item.get("grievance_id", "")
        hours = float(item.get("hours_remaining", 0.0))
        if hours > pre_breach_hours:
            continue
        case = next((c for c in cases if c.get("grievance_id") == gid), {})
        cat = case.get("category_id", "")
        policy = slas.get(cat, {})
        # Parse both real bools and CSV-style strings ('True'/'False') safely:
        # bool('False') is truthy, which would mislabel non-protected cases.
        protected = any(
            str(v) == "True" for v in (
                policy.get("sensitive"), policy.get("identity_hiding"),
                case.get("sensitive"), case.get("identity_hiding"),
            )
        )
        severity = "OVERDUE" if hours < 0 else "DUE_SOON"
        alerts.append({
            "grievance_id": gid,
            "category_id": cat,
            "severity": severity,
            "hours_remaining": round(hours, 1),
            "configured_sla_days": policy.get("sla_days"),
            "protected": protected,
            "human_review_required": protected,
            "basis": "configured SLA due date (deterministic baseline)",
            "rule": "SLA_OVERDUE" if severity == "OVERDUE" else "SLA_PRE_BREACH",
            "action": "NOTIFY_OFFICER_REVIEW_REQUIRED" if not protected
                      else "HUMAN_REVIEW_ONLY_NO_AUTO_ACTION",
            "audit_fields": ["grievance_id", "category_id", "severity",
                             "hours_remaining", "configured_sla_days", "rule"],
        })

    return {
        "analysis_mode": "DETERMINISTIC_BASELINE_NOT_PREDICTIVE_AI",
        "model_trained": False,
        "as_of": clock.isoformat(),
        "pre_breach_hours": pre_breach_hours,
        "alert_count": len(alerts),
        "alerts": alerts,
        "automatic_actions_taken": 0,
        "persistence_contract": "POST /api/sla-alerts (documented, not implemented)",
    }
