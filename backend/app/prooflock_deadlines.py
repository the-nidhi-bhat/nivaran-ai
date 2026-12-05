"""Local verification deadlines for officer completion assertions."""
from datetime import datetime, timedelta
import os
import json

from fastapi import HTTPException

from .db import connect


def configure(path):
    days = int(os.getenv("NIVARAN_VERIFICATION_DAYS", "7"))
    if not 1 <= days <= 365:
        raise ValueError("NIVARAN_VERIFICATION_DAYS must be between 1 and 365")
    with connect(path) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS prooflock_verification_v1 (
            work_order_id TEXT PRIMARY KEY REFERENCES work_orders(work_order_id),
            asserted_by TEXT NOT NULL,
            due_at TEXT NOT NULL,
            reminded_at TEXT
        )""")
        con.execute("""CREATE INDEX IF NOT EXISTS prooflock_pending_due_v1
                       ON prooflock_verification_v1(due_at) WHERE reminded_at IS NULL""")
    return days


def record_assertion(con, order_id, actor, completed_at, days):
    deadline = datetime.fromisoformat(completed_at) + timedelta(days=days)
    con.execute("""INSERT INTO prooflock_verification_v1(work_order_id, asserted_by, due_at)
                   VALUES (?, ?, ?)""", (order_id, actor, deadline.isoformat()))


def queue_due_reminders(con, as_of, notify):
    rows = con.execute("""SELECT v.work_order_id, w.grievance_id
        FROM prooflock_verification_v1 v JOIN work_orders w USING(work_order_id)
        JOIN grievances g USING(grievance_id)
        WHERE v.reminded_at IS NULL AND v.due_at <= ? AND g.status='AWAITING_CITIZEN'
          AND NOT EXISTS (SELECT 1 FROM work_orders newer
                          WHERE newer.grievance_id=w.grievance_id AND newer.rowid>w.rowid)
        ORDER BY v.due_at LIMIT 250""", (as_of,)).fetchall()
    for row in rows:
        notify(con, row["grievance_id"], "verification-due:" + row["work_order_id"])
        con.execute("UPDATE prooflock_verification_v1 SET reminded_at=? WHERE work_order_id=?",
                    (as_of, row["work_order_id"]))


def load_requirements(path):
    rules = json.loads(os.getenv("NIVARAN_RESOLUTION_EVIDENCE", "{}"))
    if not isinstance(rules, dict):
        raise ValueError("NIVARAN_RESOLUTION_EVIDENCE must map category IDs to evidence types")
    with connect(path) as con:
        categories = {row[0] for row in con.execute("SELECT category_id FROM categories")}
    for category, kinds in rules.items():
        if (category not in categories or not isinstance(kinds, list)
                or any(kind not in ("text", "document", "photo", "audio", "other") for kind in kinds)):
            raise ValueError("Invalid category or evidence type in NIVARAN_RESOLUTION_EVIDENCE")
    return rules


def validate_completion(con, order, note, requirements):
    if len(note.strip()) < 15:
        raise HTTPException(422, "Provide a substantive completion assertion")
    category = con.execute("SELECT category_id FROM grievances WHERE grievance_id=?",
                           (order["grievance_id"],)).fetchone()[0]
    available = con.execute("""SELECT DISTINCT e.evidence_type FROM work_order_evidence e
        WHERE e.work_order_id=? AND NOT EXISTS (
            SELECT 1 FROM work_order_evidence old JOIN work_orders w ON w.work_order_id=old.work_order_id
            WHERE old.grievance_id=e.grievance_id AND w.rowid <
                (SELECT rowid FROM work_orders WHERE work_order_id=e.work_order_id)
            AND old.content_sha256=e.content_sha256)""", (order["work_order_id"],))
    missing = set(requirements.get(category, [])) - {row[0] for row in available}
    if missing:
        raise HTTPException(409, {"reason": "missing_current_order_evidence", "types": sorted(missing)})
