"""Read-only assessment of synthetic legacy cases needing protected review."""

from __future__ import annotations

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.intake.protection import analyze_protected_disclosure


def assess_database(path: str | Path) -> dict[str, object]:
    database_path = Path(path).expanduser().resolve()
    if not database_path.is_file():
        raise FileNotFoundError(f"Database not found: {database_path}")
    uri = database_path.as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as con:
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA query_only=ON")
        tables = {
            row["name"]
            for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        required_tables = {"categories", "grievances"}
        missing_tables = sorted(required_tables - tables)
        if missing_tables:
            raise ValueError(f"Database is missing required tables: {', '.join(missing_tables)}")

        grievance_columns = {
            row["name"] for row in con.execute("PRAGMA table_info(grievances)")
        }
        required_columns = {"grievance_id", "category_id", "description_private"}
        missing_columns = sorted(required_columns - grievance_columns)
        if missing_columns:
            raise ValueError(
                f"Grievances table is missing required columns: {', '.join(missing_columns)}"
            )
        categories = [
            dict(row)
            for row in con.execute(
                """SELECT category_id, category, subcategory, sensitive, identity_hiding,
                          auto_resolution_allowed
                   FROM categories"""
            )
        ]
        category_by_id = {str(row["category_id"]): row for row in categories}
        effective_expression = (
            "effective_category_id"
            if "effective_category_id" in grievance_columns
            else "NULL"
        )
        hold_expression = (
            "protected_disclosure_review"
            if "protected_disclosure_review" in grievance_columns
            else "0"
        )
        work_order_count = (
            "(SELECT count(*) FROM work_orders w WHERE w.grievance_id=g.grievance_id)"
            if "work_orders" in tables
            else "NULL"
        )
        cases = con.execute(
            f"""SELECT grievance_id, category_id, description_private,
                       {effective_expression} AS effective_category_id,
                       {hold_expression} AS protected_disclosure_review,
                       {work_order_count} AS work_order_count
                FROM grievances g"""
        ).fetchall()
        candidates = []
        for case in cases:
            signals = analyze_protected_disclosure(
                str(case["description_private"] or ""), categories
            )
            if not signals["requires_restricted_review"]:
                continue
            selected = category_by_id.get(str(case["category_id"]))
            selected_protected = bool(
                selected
                and (selected["sensitive"] or selected["identity_hiding"])
            )
            reasons = ["PROTECTED_DISCLOSURE_SIGNAL"]
            if not selected_protected:
                reasons.append("SELECTED_CATEGORY_NOT_PROTECTED")
            if not case["protected_disclosure_review"]:
                reasons.append("REVIEW_HOLD_NOT_PERSISTED")
            candidates.append(
                {
                    "grievance_id": case["grievance_id"],
                    "selected_category_id": case["category_id"],
                    "effective_category_id": case["effective_category_id"],
                    "candidate_category_ids": signals["category_ids"],
                    "uncertain": signals["uncertain"],
                    "review_hold_persisted": bool(case["protected_disclosure_review"]),
                    "work_order_count": case["work_order_count"],
                    "reason_codes": reasons,
                }
            )
        return {
            "assessment": "READ_ONLY_DETERMINISTIC_SIGNAL_SCAN",
            "cases_scanned": len(cases),
            "candidates": candidates,
            "candidate_count": len(candidates),
            "work_order_counts_available": "work_orders" in tables,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="Local SQLite database to inspect read-only")
    args = parser.parse_args()
    try:
        report = assess_database(args.database)
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(2, f"Assessment failed: {exc}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
