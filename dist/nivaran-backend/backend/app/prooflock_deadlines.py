"""Local verification deadlines for officer completion assertions."""
from datetime import datetime, timedelta
import os
import json

from fastapi import HTTPException

from .db import connect, atomic_transaction
from contextlib import closing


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
        con.execute("""CREATE TABLE IF NOT EXISTS prooflock_verdict_v1(
            work_order_id TEXT PRIMARY KEY REFERENCES work_orders(work_order_id),
            verified_at TEXT NOT NULL)""")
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
                or any(kind not in ("text", "document", "photo", "audio", "other", "private_audio") for kind in kinds)):
            raise ValueError("Invalid category or evidence type in NIVARAN_RESOLUTION_EVIDENCE")
    with closing(connect(path, isolation_level=None)) as con, atomic_transaction(con):
        con.execute("""CREATE TABLE IF NOT EXISTS prooflock_category_rules_v1(
            category_id TEXT PRIMARY KEY REFERENCES categories(category_id), required_types TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS prooflock_case_rules_v1(
            gid TEXT PRIMARY KEY REFERENCES grievances(grievance_id), required_types TEXT NOT NULL)""")
        con.execute("DELETE FROM prooflock_category_rules_v1")
        con.executemany("INSERT INTO prooflock_category_rules_v1 VALUES(?,?)",
                        [(category, json.dumps(sorted(set(types)))) for category, types in rules.items()])
        con.execute("""CREATE TRIGGER IF NOT EXISTS prooflock_policy_snapshot_v1
            AFTER INSERT ON grievance_policy_snapshots BEGIN
            INSERT INTO prooflock_case_rules_v1 VALUES(NEW.grievance_id,coalesce((
                SELECT required_types FROM prooflock_category_rules_v1 WHERE category_id=NEW.category_id),'[]'));
            END""")
    return rules


def effective_types(con, gid, category, requirements):
    row = con.execute("SELECT required_types FROM prooflock_case_rules_v1 WHERE gid=?", (gid,)).fetchone()
    return json.loads(row[0]) if row else requirements.get(category, [])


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
    kinds = {row[0] for row in available}
    fresh_audio = con.execute("""SELECT 1 FROM private_evidence_refs_v1 e JOIN users u ON u.user_id=e.owner
        WHERE e.work_order_id=? AND u.role IN ('officer','regional_admin') AND NOT EXISTS (
            SELECT 1 FROM private_evidence_refs_v1 prior JOIN work_orders w ON w.work_order_id=prior.work_order_id
            WHERE prior.grievance_id=e.grievance_id AND prior.sha256=e.sha256 AND w.rowid <
                  (SELECT rowid FROM work_orders WHERE work_order_id=e.work_order_id)) LIMIT 1""", (order["work_order_id"],)).fetchone()
    if fresh_audio:
        kinds.add("private_audio")
    missing = set(effective_types(con, order["grievance_id"], category, requirements)) - kinds
    if missing:
        raise HTTPException(409, {"reason": "missing_current_order_evidence", "types": sorted(missing)})
