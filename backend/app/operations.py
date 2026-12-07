"""Scoped officer operations for the local NIVARAN backend."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import hashlib
import sqlite3
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .authorization import (
    Actor,
    case_scope_from_row,
    get_actor,
    require_case_access,
    require_group_access,
    require_roles,
    scope_contains,
    visible_case_rows,
)
from .db import atomic_transaction, connect
from .observability.local import trace
from .policy import CategoryPolicy, requires_human_review


router = APIRouter()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_reason(value: str) -> str:
    from .main import redact

    return redact(value.strip())


def _audit(con: sqlite3.Connection, grievance_id: str, actor: Actor, action: str, reason: str) -> None:
    con.execute(
        """INSERT INTO audit_events(
            event_id, grievance_id, actor, action, rule_code, reason, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            str(uuid.uuid4()),
            grievance_id,
            f"USER:{actor.user_id}",
            action,
            action,
            _safe_reason(reason),
            _now(),
        ),
    )


def _case(con: sqlite3.Connection, grievance_id: str):
    return con.execute(
        """SELECT g.*, c.sensitive, c.identity_hiding, c.auto_resolution_allowed,
                  c.responsible_department_id, c.sla_days, c.default_priority,
                  c.policy_note, c.category, c.subcategory,
                  a.owner_user_id, a.region_code, a.district_code,
                  a.subdistrict_code, a.locality_code
           FROM grievances g JOIN categories c ON c.category_id=g.category_id
           LEFT JOIN grievance_authorization a ON a.grievance_id=g.grievance_id
           WHERE g.grievance_id=?""",
        (grievance_id,),
    ).fetchone()


def _case_action(con: sqlite3.Connection, actor: Actor, grievance_id: str, action: str):
    row = _case(con, grievance_id)
    if row is None:
        trace("authorization", {
            "component": "authorization",
            "tool_name": action,
            "actor": actor.role,
            "authorization_outcome": "not_found",
        })
        raise HTTPException(404, "Grievance not found")
    try:
        require_case_access(actor, row, action)
    except HTTPException as exc:
        trace("authorization", {
            "component": "authorization",
            "tool_name": action,
            "actor": actor.role,
            "authorization_outcome": "denied",
            "tool_status": f"HTTP_{exc.status_code}",
        })
        raise
    trace("authorization", {
        "component": "authorization",
        "tool_name": action,
        "actor": actor.role,
        "authorization_outcome": "allowed",
    })
    return row


def ensure_review_work_order_record(
    con: sqlite3.Connection,
    grievance_id: str,
    department_id: str | None,
    corrective_required: bool,
):
    latest = con.execute(
        """SELECT work_order_id, state, idempotency_key FROM work_orders
           WHERE grievance_id=? ORDER BY created_at DESC, rowid DESC LIMIT 1""",
        (grievance_id,),
    ).fetchone()
    if latest and not corrective_required:
        return latest, False
    if latest:
        count = con.execute(
            "SELECT COUNT(*) FROM work_orders WHERE grievance_id=?",
            (grievance_id,),
        ).fetchone()[0]
        if latest["idempotency_key"].startswith("corrective-route:"):
            return latest, False
        idempotency_key = f"corrective-route:{grievance_id}:{count}"
        corrective = True
    else:
        idempotency_key = f"review-approve:{grievance_id}"
        corrective = False
    con.execute(
        """INSERT INTO work_orders(
            work_order_id, grievance_id, department_id, state,
            idempotency_key, created_at
        ) VALUES (?, ?, ?, 'ASSIGNED', ?, ?)
        ON CONFLICT(idempotency_key) DO NOTHING""",
        (str(uuid.uuid4()), grievance_id, department_id, idempotency_key, _now()),
    )
    work = con.execute(
        "SELECT work_order_id, state FROM work_orders WHERE idempotency_key=?",
        (idempotency_key,),
    ).fetchone()
    return work, corrective


def _scope_covers_staff(con: sqlite3.Connection, user_id: int, case_scope: dict[str, str]) -> bool:
    row = con.execute(
        """SELECT s.region_code, s.district_code, s.subdistrict_code, s.locality_code,
                  u.department_assignment
           FROM user_authorization_scopes s JOIN users u ON u.user_id=s.user_id
           WHERE s.user_id=?""",
        (user_id,),
    ).fetchone()
    if row is None:
        return False
    staff_scope = {
        key: str(row[key])
        for key in ("region_code", "district_code", "subdistrict_code", "locality_code")
        if row[key] is not None
    }
    if not scope_contains(staff_scope, case_scope):
        return False
    department_id = row["department_assignment"]
    if not department_id:
        return False
    areas = con.execute(
        """SELECT region_code, district_code, subdistrict_code, locality_code
           FROM department_service_areas WHERE department_id=? AND active=1""",
        (department_id,),
    ).fetchall()
    managed = con.execute(
        """SELECT 1 FROM department_service_areas WHERE department_id=? LIMIT 1""",
        (department_id,),
    ).fetchone() is not None
    return not managed or any(
        scope_contains(
            {
                key: str(area[key])
                for key in ("region_code", "district_code", "subdistrict_code", "locality_code")
                if area[key] is not None
            },
            case_scope,
        )
        for area in areas
    )


def ensure_operations_schema(db_path: str) -> None:
    """Apply retry-safe operational extensions without rebuilding existing tables."""
    with closing(connect(db_path)) as con:
        with atomic_transaction(con):
            con.execute(
                """CREATE TABLE IF NOT EXISTS operations_schema_migrations(
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )"""
            )
            applied = con.execute(
                "SELECT COALESCE(MAX(version), 0) FROM operations_schema_migrations"
            ).fetchone()[0]
            if applied > 1:
                raise RuntimeError(f"Unsupported operations schema version {applied}")
            if applied == 0:
                columns = {
                    row["name"] for row in con.execute("PRAGMA table_info(work_orders)")
                }
                if "assigned_to_user_id" not in columns:
                    con.execute(
                        """ALTER TABLE work_orders ADD COLUMN assigned_to_user_id INTEGER
                           REFERENCES users(user_id) ON DELETE SET NULL"""
                    )
                statements = (
                    """CREATE INDEX IF NOT EXISTS idx_work_orders_assignee
                       ON work_orders(assigned_to_user_id, state)""",
                    """CREATE TABLE IF NOT EXISTS work_order_assignment_history(
                        assignment_id TEXT PRIMARY KEY,
                        work_order_id TEXT NOT NULL REFERENCES work_orders(work_order_id),
                        grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
                        previous_assignee_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
                        assignee_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
                        previous_department_id TEXT REFERENCES departments(department_id),
                        department_id TEXT NOT NULL REFERENCES departments(department_id),
                        changed_by_user_id INTEGER NOT NULL REFERENCES users(user_id),
                        reason TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )""",
                    """CREATE INDEX IF NOT EXISTS idx_assignment_history_case
                       ON work_order_assignment_history(grievance_id, created_at)""",
                    """CREATE TABLE IF NOT EXISTS work_order_evidence(
                        evidence_id TEXT PRIMARY KEY,
                        work_order_id TEXT NOT NULL REFERENCES work_orders(work_order_id) ON DELETE CASCADE,
                        grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id) ON DELETE CASCADE,
                        idempotency_key TEXT NOT NULL,
                        evidence_type TEXT NOT NULL CHECK(
                            evidence_type IN ('text','photo','document','audio','other')
                        ),
                        caption TEXT NOT NULL,
                        content_sha256 TEXT NOT NULL,
                        created_by_user_id INTEGER NOT NULL REFERENCES users(user_id),
                        created_at TEXT NOT NULL,
                        UNIQUE(work_order_id, idempotency_key)
                    )""",
                    """CREATE INDEX IF NOT EXISTS idx_work_order_evidence_case
                       ON work_order_evidence(grievance_id, created_at)""",
                    """CREATE TABLE IF NOT EXISTS corrective_actions(
                        corrective_action_id TEXT PRIMARY KEY,
                        grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
                        work_order_id TEXT NOT NULL REFERENCES work_orders(work_order_id),
                        idempotency_key TEXT NOT NULL,
                        action TEXT NOT NULL,
                        status TEXT NOT NULL CHECK(status IN ('OPEN','COMPLETED')),
                        created_by_user_id INTEGER NOT NULL REFERENCES users(user_id),
                        created_at TEXT NOT NULL,
                        UNIQUE(grievance_id, idempotency_key)
                    )""",
                    """CREATE TABLE IF NOT EXISTS notification_acknowledgements(
                        acknowledgement_id TEXT PRIMARY KEY,
                        notification_id TEXT NOT NULL UNIQUE REFERENCES notifications(notification_id),
                        acknowledged_by_user_id INTEGER NOT NULL REFERENCES users(user_id),
                        note TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )""",
                )
                for statement in statements:
                    con.execute(statement)
                con.execute(
                    """INSERT INTO operations_schema_migrations(version, applied_at)
                       VALUES (1, ?)""",
                    (_now(),),
                )


class AssignmentBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assignee_user_id: int | None = Field(default=None, ge=1)
    approve_return: bool = False
    department_id: str | None = Field(default=None, min_length=1, max_length=64)
    reason: str = Field(min_length=10, max_length=500)


class WorkOrderEvidenceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str = Field(min_length=8, max_length=128)
    evidence_type: str = Field(pattern="^(text|photo|document|audio|other)$")
    caption: str = Field(min_length=1, max_length=1000)


class CorrectiveActionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str = Field(min_length=8, max_length=128)
    action: str = Field(min_length=10, max_length=1000)


class NotificationAcknowledgementBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = Field(default="", max_length=500)


class IncidentStatusBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = Field(pattern="^(OPEN|RESOLVED|DISMISSED)$")
    reason: str = Field(min_length=10, max_length=500)


@router.get("/api/officer/dashboard")
def officer_dashboard(request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "officer", "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        visible = visible_case_rows(con, actor, "read")
        protected = visible_case_rows(con, actor, "review.read")
        by_id = {row["grievance_id"]: row for row in [*visible, *protected]}
        cases = list(by_id.values())
        ids = list(by_id)
        if ids:
            placeholders = ",".join("?" for _ in ids)
            orders = con.execute(
                f"""SELECT work_order_id, grievance_id, state, assigned_to_user_id
                    FROM work_orders WHERE grievance_id IN ({placeholders})""",
                ids,
            ).fetchall()
            notification_count = con.execute(
                f"""SELECT COUNT(*) FROM notifications
                    WHERE grievance_id IN ({placeholders}) AND state='PENDING'""",
                ids,
            ).fetchone()[0]
        else:
            orders = []
            notification_count = 0
    now = datetime.now(timezone.utc)
    status_counts: dict[str, int] = {}
    overdue = 0
    for row in cases:
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
        due = _parse_datetime(row["due_at"])
        if due is not None and due < now and row["status"] not in {"CLOSED", "DRAFT"}:
            overdue += 1
    return {
        "scope": actor.scope,
        "case_count": len(cases),
        "status_counts": status_counts,
        "overdue_count": overdue,
        "pending_notification_count": notification_count,
        "workload": {
            "assigned_to_me": sum(
                order["assigned_to_user_id"] == actor.user_id and order["state"] != "COMPLETED"
                for order in orders
            ),
            "unassigned": sum(
                order["assigned_to_user_id"] is None and order["state"] != "COMPLETED"
                for order in orders
            ),
        },
        "analysis_mode": "SCOPED_OPERATIONAL_COUNTS",
    }

def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


@router.get("/api/officer/grievances/{grievance_id}/workbench")
def officer_workbench(
    grievance_id: str,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "officer", "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        row = _case(con, grievance_id)
        if row is None:
            raise HTTPException(404, "Grievance not found")
        protected = bool(row["sensitive"] or row["identity_hiding"])
        require_case_access(actor, row, "review.read" if protected else "read")
        work_orders = [
            dict(item)
            for item in con.execute(
                """SELECT work_order_id, department_id, state, assigned_to_user_id,
                          officer_verified, completed_at, created_at
                   FROM work_orders WHERE grievance_id=? ORDER BY created_at, rowid""",
                (grievance_id,),
            )
        ]
        evidence = [
            dict(item)
            for item in con.execute(
                """SELECT evidence_id, work_order_id, evidence_type, caption, created_at
                   FROM work_order_evidence WHERE grievance_id=? ORDER BY created_at""",
                (grievance_id,),
            )
        ]
        assignment_history = [
            dict(item)
            for item in con.execute(
                """SELECT previous_assignee_user_id, assignee_user_id,
                          previous_department_id, department_id, reason, created_at
                   FROM work_order_assignment_history WHERE grievance_id=?
                   ORDER BY created_at DESC LIMIT 50""",
                (grievance_id,),
            )
        ]
        trust_trail = [
            dict(item)
            for item in con.execute(
                """SELECT actor, action, rule_code, reason, created_at
                   FROM audit_events WHERE grievance_id=?
                   ORDER BY created_at DESC LIMIT 100""",
                (grievance_id,),
            )
        ]
        category_flags = {
            str(item["category_id"]): {
                "sensitive": bool(item["sensitive"]),
                "identity_hiding": bool(item["identity_hiding"]),
                "auto_resolution_allowed": bool(item["auto_resolution_allowed"]),
            }
            for item in con.execute(
                """SELECT category_id, sensitive, identity_hiding, auto_resolution_allowed
                   FROM categories"""
            )
        }
        dispute = con.execute(
            """SELECT action, note, created_at FROM dispute_records
               WHERE grievance_id=? ORDER BY created_at DESC LIMIT 1""",
            (grievance_id,),
        ).fetchone()
    policy = CategoryPolicy(
        row["category_id"],
        bool(row["sensitive"]),
        bool(row["identity_hiding"]),
        bool(row["auto_resolution_allowed"]),
    )
    decision = requires_human_review(policy, row["category_confidence"])
    reasons = []
    if row["sensitive"]:
        reasons.append("CATEGORY_REQUIRES_SENSITIVE_HUMAN_REVIEW")
    if row["identity_hiding"]:
        reasons.append("CATEGORY_REQUIRES_IDENTITY_PROTECTION")
    if not row["auto_resolution_allowed"]:
        reasons.append("CATEGORY_AUTO_RESOLUTION_DISABLED")
    if decision.human_review and not reasons:
        reasons.append(decision.rule)
    for item in trust_trail:
        if protected:
            item["actor"] = "AUTHORIZED_STAFF" if str(item["actor"]).startswith("USER:") else "SYSTEM"
            item["reason"] = "[WITHHELD_PROTECTED_REVIEW]"
    if protected:
        for item in evidence:
            item["caption"] = "[WITHHELD_PROTECTED_REVIEW]"
        for item in assignment_history:
            item["assignee_user_id"] = None
            item["previous_assignee_user_id"] = None
            item["reason"] = "[WITHHELD_PROTECTED_REVIEW]"
    if protected:
        memory = {"available": False, "reason": "PROTECTED_CASE"}
    else:
        from .retrieval.query import search

        retrieval = search(
            row["description_redacted"],
            k=5,
            data_dir=request.app.state.data_dir,
            category_id=row["category_id"],
            allowed_locations=[row["broad_location"]] if row["broad_location"] else [],
        )
        memory = {
            "available": True,
            "retrieval_mode": (
                "SEMANTIC_RAG" if retrieval["is_semantic_rag"]
                else "LEXICAL_BASELINE_NOT_VECTOR_RAG"
            ),
            "retrieval_status": retrieval["retrieval_status"],
            "ranking_method": retrieval["ranking_method"],
            "fallback_reason": retrieval["fallback_reason"],
            "supporting_cases": [
                {
                    key: item.get(key)
                    for key in (
                        "historical_grievance_id", "category_id", "score", "rrf_score",
                        "dense_score", "bm25_score", "past_status", "basis",
                        "retrieval_explanation",
                    )
                }
                for item in retrieval["results"]
            ],
        }
    if protected:
        advisory = {
            "available": False,
            "abstention_reason": "PROTECTED_HUMAN_REVIEW",
            "workflow_authority": "NONE",
        }
    else:
        from .intake.classify import resolve_category, retrieve_context

        context = retrieve_context(
            row["description_redacted"],
            k=3,
            data_dir=str(request.app.state.data_dir),
        )
        advisory = {
            **resolve_category(context, protected_categories=category_flags),
            "source": "RETRIEVAL_ADVISORY_ONLY",
            "workflow_authority": "NONE",
        }
    _ = dispute
    return {
        "grievance_id": grievance_id,
        "status": row["status"],
        "category_id": row["category_id"],
        "category_name": row["category"],
        "department_id": row["department_id"],
        "broad_location": row["broad_location"],
        "description_redacted": (
            "[IDENTITY-PROTECTED]" if row["identity_hiding"]
            else row["description_redacted"]
        ),
        "protected": protected,
        "policy": {
            "sensitive": bool(row["sensitive"]),
            "identity_hiding": bool(row["identity_hiding"]),
            "auto_resolution_allowed": bool(row["auto_resolution_allowed"]),
            "human_review_required": decision.human_review,
            "reasons": reasons,
            "policy_note": row["policy_note"],
        },
        "ai_advisory": advisory,
        "case_memory": memory,
        "review_status": {
            "latest_decision": next(
                (item["action"] for item in trust_trail
                 if item["action"].startswith("REVIEW_")),
                None,
            ),
            "open_dispute": bool(dispute and dispute["action"] == "DISPUTE"),
        },
        "work_orders": work_orders,
        "completion_evidence": evidence,
        "assignment_history": assignment_history,
        "trust_trail": trust_trail,
    }


@router.post("/api/officer/work-orders/{order_id}/claim")
def claim_work_order(
    order_id: str,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "officer")
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            order = con.execute(
                "SELECT * FROM work_orders WHERE work_order_id=?",
                (order_id,),
            ).fetchone()
            if order is None:
                raise HTTPException(404, "Work order not found")
            row = _case_action(con, actor, order["grievance_id"], "work_order.complete")
            if order["state"] == "COMPLETED" or row["status"] == "CLOSED":
                raise HTTPException(409, "Completed work cannot be claimed")
            if order["assigned_to_user_id"] not in (None, actor.user_id):
                raise HTTPException(409, "Work order is assigned to another officer")
            if order["assigned_to_user_id"] == actor.user_id:
                return {"work_order_id": order_id, "claimed": True, "idempotent": True}
            con.execute(
                "UPDATE work_orders SET assigned_to_user_id=? WHERE work_order_id=? AND assigned_to_user_id IS NULL",
                (actor.user_id, order_id),
            )
            con.execute(
                """INSERT INTO work_order_assignment_history(
                    assignment_id, work_order_id, grievance_id,
                    previous_assignee_user_id, assignee_user_id,
                    previous_department_id, department_id, changed_by_user_id,
                    reason, created_at
                ) VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?, ?)""",
                (
                    str(uuid.uuid4()), order_id, order["grievance_id"], actor.user_id,
                    order["department_id"], order["department_id"], actor.user_id,
                    "Officer claimed unassigned work order.", _now(),
                ),
            )
            _audit(con, order["grievance_id"], actor, "WORK_ORDER_CLAIMED", "Officer claimed unassigned work order.")
    return {"work_order_id": order_id, "claimed": True, "idempotent": False}


@router.post("/api/admin/grievances/{grievance_id}/assignment")
def assign_work(
    grievance_id: str,
    body: AssignmentBody,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "regional_admin")
    if not body.reason.strip() or len(body.reason.strip()) < 10:
        raise HTTPException(422, "A meaningful assignment reason is required")
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            row = _case_action(con, actor, grievance_id, "incident.manage")
            if row["status"] in {"DRAFT", "CLOSED"}:
                raise HTTPException(409, "Only confirmed open grievances can be assigned")
            case_scope = case_scope_from_row(row)
            if not case_scope:
                raise HTTPException(403, "Unresolved grievance jurisdiction cannot be assigned")
            order = con.execute(
                """SELECT * FROM work_orders WHERE grievance_id=?
                   ORDER BY created_at DESC LIMIT 1""",
                (grievance_id,),
            ).fetchone()
            if order is None:
                raise HTTPException(409, "No work order exists for this grievance")
            if order["state"] == "COMPLETED":
                raise HTTPException(409, "Completed work orders cannot be reassigned")
            new_department = body.department_id or order["department_id"]
            if not con.execute(
                "SELECT 1 FROM departments WHERE department_id=?",
                (new_department,),
            ).fetchone():
                raise HTTPException(422, "Unknown department")
            if body.assignee_user_id is None and "assignee_user_id" not in body.model_fields_set:
                new_assignee = order["assigned_to_user_id"]
            else:
                new_assignee = body.assignee_user_id
            previous_assignee = order["assigned_to_user_id"]
            previous_department = order["department_id"]
            if new_department != previous_department and con.execute(
                """SELECT 1 FROM work_order_assignment_history WHERE work_order_id=?
                   AND previous_department_id=? AND previous_department_id<>department_id""",
                (order["work_order_id"], new_department),
            ).fetchone():
                if not body.approve_return:
                    return JSONResponse(status_code=409, content={"reason": "department_return_requires_review",
                                                                 "grievance_id": grievance_id})
                _audit(con, grievance_id, actor, "DEPARTMENT_RETURN_APPROVED", _safe_reason(body.reason))
            if new_assignee is not None:
                target = con.execute(
                    """SELECT user_id, role, is_active, department_assignment
                       FROM users WHERE user_id=?""",
                    (new_assignee,),
                ).fetchone()
                if (
                    target is None
                    or not target["is_active"]
                    or target["role"] != "officer"
                    or target["department_assignment"] != new_department
                    or not _scope_covers_staff(con, new_assignee, case_scope)
                ):
                    raise HTTPException(403, "Assignee must be an active officer authorized for the department and jurisdiction")
            con.execute(
                "UPDATE work_orders SET assigned_to_user_id=?, department_id=? WHERE work_order_id=?",
                (new_assignee, new_department, order["work_order_id"]),
            )
            con.execute(
                "UPDATE grievances SET department_id=? WHERE grievance_id=?",
                (new_department, grievance_id),
            )
            con.execute(
                """INSERT INTO work_order_assignment_history(
                    assignment_id, work_order_id, grievance_id,
                    previous_assignee_user_id, assignee_user_id,
                    previous_department_id, department_id, changed_by_user_id,
                    reason, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    str(uuid.uuid4()), order["work_order_id"], grievance_id,
                    previous_assignee, new_assignee, previous_department,
                    new_department, actor.user_id, _safe_reason(body.reason), _now(),
                ),
            )
            if previous_department != new_department:
                transfers = con.execute("""SELECT count(*) FROM work_order_assignment_history WHERE work_order_id=?
                    AND previous_department_id<>department_id""", (order["work_order_id"],)).fetchone()[0]
                if transfers >= request.app.state.handoff_review_threshold:
                    con.execute("""INSERT INTO notifications(notification_id,grievance_id,channel,event_key,state,created_at)
                        VALUES(?,?,'sla_rescue',?,'PENDING',?) ON CONFLICT(grievance_id,channel,event_key) DO NOTHING""",
                        (str(uuid.uuid4()), grievance_id, "department-handoff-review:" + order["work_order_id"], _now()))
            _audit(con, grievance_id, actor, "WORK_ORDER_REASSIGNED", body.reason)
    return {
        "grievance_id": grievance_id,
        "work_order_id": order["work_order_id"],
        "assignee_user_id": new_assignee,
        "department_id": new_department,
    }


@router.post("/api/officer/work-orders/{order_id}/evidence", status_code=201)
def add_work_order_evidence(
    order_id: str,
    body: WorkOrderEvidenceBody,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "officer", "regional_admin")
    caption = _safe_reason(body.caption)
    if not caption:
        raise HTTPException(422, "Evidence caption must not be empty")
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            order = con.execute(
                "SELECT * FROM work_orders WHERE work_order_id=?",
                (order_id,),
            ).fetchone()
            if order is None:
                raise HTTPException(404, "Work order not found")
            _case_action(con, actor, order["grievance_id"], "work_order.complete")
            digest = hashlib.sha256(caption.encode("utf-8")).hexdigest()
            evidence_id = str(uuid.uuid4())
            created_at = _now()
            try:
                con.execute(
                    """INSERT INTO work_order_evidence(
                        evidence_id, work_order_id, grievance_id, idempotency_key,
                        evidence_type, caption, content_sha256,
                        created_by_user_id, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        evidence_id, order_id, order["grievance_id"],
                        body.idempotency_key, body.evidence_type, caption,
                        digest, actor.user_id, created_at,
                    ),
                )
            except sqlite3.IntegrityError:
                existing = con.execute(
                    """SELECT evidence_id, evidence_type, caption, content_sha256, created_at
                       FROM work_order_evidence WHERE work_order_id=? AND idempotency_key=?""",
                    (order_id, body.idempotency_key),
                ).fetchone()
                if existing is None or existing["content_sha256"] != digest or existing["evidence_type"] != body.evidence_type:
                    raise HTTPException(409, "Evidence idempotency key was reused with different content")
                return JSONResponse(
                    status_code=200,
                    content={"evidence": dict(existing), "idempotent": True},
                )
    return {
        "evidence": {
            "evidence_id": evidence_id,
            "work_order_id": order_id,
            "evidence_type": body.evidence_type,
            "caption": caption,
            "created_at": created_at,
            "storage": "METADATA_ONLY",
        },
        "idempotent": False,
    }


@router.post("/api/officer/grievances/{grievance_id}/corrective-actions", status_code=201)
def create_corrective_action(
    grievance_id: str,
    body: CorrectiveActionBody,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "officer", "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            row = _case_action(con, actor, grievance_id, "review")
            if row["status"] not in {"REOPENED", "PARTIALLY_RESOLVED"}:
                raise HTTPException(409, "Corrective actions require a reopened or partially resolved case")
            existing = con.execute(
                """SELECT corrective_action_id, work_order_id, action, status, created_at
                   FROM corrective_actions WHERE grievance_id=? AND idempotency_key=?""",
                (grievance_id, body.idempotency_key),
            ).fetchone()
            if existing:
                if existing["action"] != _safe_reason(body.action):
                    raise HTTPException(409, "Corrective-action idempotency key was reused")
                return JSONResponse(
                    status_code=200,
                    content={"corrective_action": dict(existing), "idempotent": True},
                )
            order, corrective = ensure_review_work_order_record(
                con,
                grievance_id,
                row["department_id"] or row["responsible_department_id"],
                corrective_required=True,
            )
            if order is None:
                raise HTTPException(409, "No corrective work order could be created")
            action_id = str(uuid.uuid4())
            created_at = _now()
            action_text = _safe_reason(body.action)
            con.execute(
                """INSERT INTO corrective_actions(
                    corrective_action_id, grievance_id, work_order_id,
                    idempotency_key, action, status, created_by_user_id, created_at
                ) VALUES (?, ?, ?, ?, ?, 'OPEN', ?, ?)""",
                (
                    action_id, grievance_id, order["work_order_id"],
                    body.idempotency_key, action_text, actor.user_id, created_at,
                ),
            )
            con.execute(
                "UPDATE grievances SET status='ASSIGNED' WHERE grievance_id=?",
                (grievance_id,),
            )
            _audit(con, grievance_id, actor, "CORRECTIVE_ACTION_CREATED", action_text)
    return {
        "corrective_action": {
            "corrective_action_id": action_id,
            "grievance_id": grievance_id,
            "work_order_id": order["work_order_id"],
            "action": action_text,
            "status": "OPEN",
            "created_at": created_at,
        },
        "idempotent": False,
    }


@router.post("/api/officer/notifications/{notification_id}/acknowledge")
def acknowledge_notification(
    notification_id: str,
    body: NotificationAcknowledgementBody,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "officer", "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            notification = con.execute(
                "SELECT * FROM notifications WHERE notification_id=?",
                (notification_id,),
            ).fetchone()
            if notification is None:
                raise HTTPException(404, "Notification not found")
            _case_action(con, actor, notification["grievance_id"], "read")
            existing = con.execute(
                """SELECT acknowledged_by_user_id, note, created_at
                   FROM notification_acknowledgements WHERE notification_id=?""",
                (notification_id,),
            ).fetchone()
            if existing:
                if existing["acknowledged_by_user_id"] != actor.user_id:
                    raise HTTPException(409, "Notification was acknowledged by another officer")
                return {"notification_id": notification_id, "acknowledged": True, "idempotent": True}
            con.execute(
                """INSERT INTO notification_acknowledgements(
                    acknowledgement_id, notification_id, acknowledged_by_user_id,
                    note, created_at
                ) VALUES (?, ?, ?, ?, ?)""",
                (
                    str(uuid.uuid4()), notification_id, actor.user_id,
                    _safe_reason(body.note) if body.note.strip() else "",
                    _now(),
                ),
            )
            con.execute(
                "UPDATE notifications SET state='ACKNOWLEDGED' WHERE notification_id=?",
                (notification_id,),
            )
            _audit(
                con,
                notification["grievance_id"],
                actor,
                "NOTIFICATION_ACKNOWLEDGED",
                body.note or "Officer acknowledged operational notification.",
            )
    return {"notification_id": notification_id, "acknowledged": True, "idempotent": False}


@router.post("/api/notifications/{notification_id}/acknowledge")
def acknowledge_notification_for_all_portals(
    notification_id: str,
    body: NotificationAcknowledgementBody,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "citizen", "officer", "regional_admin", "auditor")
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            notification = con.execute(
                "SELECT * FROM notifications WHERE notification_id=?",
                (notification_id,),
            ).fetchone()
            if notification is None:
                raise HTTPException(404, "Notification not found")
            _case_action(con, actor, notification["grievance_id"], "read")
            existing = con.execute(
                """SELECT acknowledged_by_user_id, note, created_at
                   FROM notification_acknowledgements WHERE notification_id=?""",
                (notification_id,),
            ).fetchone()
            if existing:
                if existing["acknowledged_by_user_id"] != actor.user_id:
                    raise HTTPException(409, "Notification was acknowledged by another user")
                return {"notification_id": notification_id, "acknowledged": True, "idempotent": True}
            con.execute(
                """INSERT INTO notification_acknowledgements(
                    acknowledgement_id, notification_id, acknowledged_by_user_id,
                    note, created_at
                ) VALUES (?, ?, ?, ?, ?)""",
                (
                    str(uuid.uuid4()), notification_id, actor.user_id,
                    _safe_reason(body.note) if body.note.strip() else "",
                    _now(),
                ),
            )
            con.execute(
                "UPDATE notifications SET state='ACKNOWLEDGED' WHERE notification_id=?",
                (notification_id,),
            )
            _audit(
                con,
                notification["grievance_id"],
                actor,
                "NOTIFICATION_ACKNOWLEDGED",
                body.note or "User acknowledged notification.",
            )
    return {"notification_id": notification_id, "acknowledged": True, "idempotent": False}


@router.post("/api/incident-groups/{incident_id}/status")
def update_incident_status(
    incident_id: str,
    body: IncidentStatusBody,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "officer", "regional_admin")
    if len(body.reason.strip()) < 10:
        raise HTTPException(422, "A meaningful incident status reason is required")
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            members = require_group_access(con, actor, incident_id, mutate=True)
            group = con.execute(
                "SELECT status FROM incident_groups WHERE incident_id=?",
                (incident_id,),
            ).fetchone()
            if group is None:
                raise HTTPException(404, "Incident group not found")
            if group["status"] != "OPEN":
                raise HTTPException(409, "Only open incident groups may change status")
            if body.status == "RESOLVED" and (
                not members or any(member["status"] != "CLOSED" for member in members)
            ):
                raise HTTPException(409, "Incident resolution requires all member grievances to be closed")
            con.execute(
                "UPDATE incident_groups SET status=? WHERE incident_id=?",
                (body.status, incident_id),
            )
            for member in members:
                _audit(
                    con,
                    member["grievance_id"],
                    actor,
                    f"INCIDENT_{body.status}",
                    body.reason,
                )
    return {
        "incident_id": incident_id,
        "status": body.status,
        "grievance_ids_preserved": [member["grievance_id"] for member in members],
        "grievances_changed": False,
    }
