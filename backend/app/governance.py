"""Jurisdiction-scoped administration and read-only auditor APIs."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from .authorization import (
    Actor,
    case_scope_from_row,
    get_actor,
    require_group_access,
    require_roles,
    resolve_geographic_scope,
    scope_contains,
    visible_case_rows,
)
from .db import atomic_transaction, connect, get_schema_version


router = APIRouter()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_text(value: str) -> str:
    from .main import redact

    return redact(value.strip())


def _scope_from_row(row: sqlite3.Row | dict) -> dict[str, str]:
    return {
        key: str(row[key])
        for key in ("region_code", "district_code", "subdistrict_code", "locality_code")
        if row[key] is not None
    }


def _scope_key(scope: dict[str, str]) -> str:
    return json.dumps(scope, sort_keys=True, separators=(",", ":"))


def _specificity(scope: dict[str, str]) -> int:
    return max(
        (index for index, key in enumerate(
            ("region_code", "district_code", "subdistrict_code", "locality_code")
        ) if scope.get(key)),
        default=-1,
    )


def ensure_governance_schema(db_path: str) -> None:
    """Create additive governance tables; existing case and policy rows are never rebuilt."""
    with closing(connect(db_path)) as con:
        with atomic_transaction(con):
            con.execute(
                """CREATE TABLE IF NOT EXISTS governance_schema_migrations(
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )"""
            )
            applied = con.execute(
                "SELECT COALESCE(MAX(version), 0) FROM governance_schema_migrations"
            ).fetchone()[0]
            if applied > 1:
                raise RuntimeError(f"Unsupported governance schema version {applied}")
            if applied == 0:
                statements = (
                    """CREATE TABLE IF NOT EXISTS department_service_areas(
                        area_id TEXT PRIMARY KEY,
                        department_id TEXT NOT NULL REFERENCES departments(department_id),
                        region_code TEXT NOT NULL,
                        district_code TEXT,
                        subdistrict_code TEXT,
                        locality_code TEXT,
                        scope_key TEXT NOT NULL,
                        active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
                        reason TEXT NOT NULL,
                        created_by_user_id INTEGER NOT NULL REFERENCES users(user_id),
                        created_at TEXT NOT NULL,
                        revoked_by_user_id INTEGER REFERENCES users(user_id),
                        revoked_at TEXT
                    )""",
                    """CREATE INDEX IF NOT EXISTS idx_department_areas_active
                       ON department_service_areas(department_id, active, scope_key)""",
                    """CREATE TABLE IF NOT EXISTS category_policy_versions(
                        policy_version_id TEXT PRIMARY KEY,
                        category_id TEXT NOT NULL REFERENCES categories(category_id),
                        version INTEGER NOT NULL CHECK(version >= 1),
                        region_code TEXT NOT NULL,
                        district_code TEXT,
                        subdistrict_code TEXT,
                        locality_code TEXT,
                        scope_key TEXT NOT NULL,
                        sla_days INTEGER NOT NULL CHECK(sla_days BETWEEN 1 AND 365),
                        default_priority TEXT NOT NULL
                            CHECK(default_priority IN ('LOW','MEDIUM','HIGH','CRITICAL')),
                        policy_note TEXT NOT NULL,
                        responsible_department_id TEXT NOT NULL
                            REFERENCES departments(department_id),
                        sensitive INTEGER NOT NULL CHECK(sensitive IN (0,1)),
                        identity_hiding INTEGER NOT NULL CHECK(identity_hiding IN (0,1)),
                        auto_resolution_allowed INTEGER NOT NULL
                            CHECK(auto_resolution_allowed IN (0,1)),
                        is_current INTEGER NOT NULL CHECK(is_current IN (0,1)),
                        reason TEXT NOT NULL,
                        created_by_user_id INTEGER NOT NULL REFERENCES users(user_id),
                        created_at TEXT NOT NULL,
                        UNIQUE(category_id, scope_key, version)
                    )""",
                    """CREATE UNIQUE INDEX IF NOT EXISTS idx_category_policy_current
                       ON category_policy_versions(category_id, scope_key)
                       WHERE is_current=1""",
                    """CREATE INDEX IF NOT EXISTS idx_category_policy_scope
                       ON category_policy_versions(category_id, region_code, district_code,
                           subdistrict_code, locality_code, is_current)""",
                    """CREATE TABLE IF NOT EXISTS grievance_policy_snapshots(
                        grievance_id TEXT PRIMARY KEY REFERENCES grievances(grievance_id),
                        category_id TEXT NOT NULL REFERENCES categories(category_id),
                        policy_version_id TEXT REFERENCES category_policy_versions(policy_version_id),
                        sla_days INTEGER NOT NULL CHECK(sla_days BETWEEN 1 AND 365),
                        default_priority TEXT NOT NULL,
                        policy_note TEXT NOT NULL,
                        responsible_department_id TEXT NOT NULL,
                        sensitive INTEGER NOT NULL CHECK(sensitive IN (0,1)),
                        identity_hiding INTEGER NOT NULL CHECK(identity_hiding IN (0,1)),
                        auto_resolution_allowed INTEGER NOT NULL
                            CHECK(auto_resolution_allowed IN (0,1)),
                        captured_at TEXT NOT NULL
                    )""",
                    """CREATE TABLE IF NOT EXISTS governance_audit_events(
                        event_id TEXT PRIMARY KEY,
                        actor_user_id INTEGER NOT NULL REFERENCES users(user_id),
                        action TEXT NOT NULL,
                        resource_type TEXT NOT NULL,
                        resource_id TEXT NOT NULL,
                        reason TEXT NOT NULL,
                        details_json TEXT NOT NULL DEFAULT '{}',
                        created_at TEXT NOT NULL
                    )""",
                    """CREATE INDEX IF NOT EXISTS idx_governance_audit_resource
                       ON governance_audit_events(resource_type, resource_id, created_at)""",
                )
                for statement in statements:
                    con.execute(statement)
                con.execute(
                    """INSERT INTO governance_schema_migrations(version, applied_at)
                       VALUES (1, ?)""",
                    (_now(),),
                )


class ServiceAreaBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    region_code: str | None = Field(default=None, max_length=32)
    district_code: str | None = Field(default=None, max_length=32)
    subdistrict_code: str | None = Field(default=None, max_length=32)
    locality_code: str | None = Field(default=None, max_length=32)
    reason: str = Field(min_length=10, max_length=500)


class StaffManagementBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool | None = None
    delegated_roles: list[str] | None = Field(default=None, max_length=3)
    max_direct_staff: int | None = Field(default=None, ge=0, le=100)
    reason: str = Field(min_length=10, max_length=500)


class CategoryPolicyVersionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    region_code: str | None = Field(default=None, max_length=32)
    district_code: str | None = Field(default=None, max_length=32)
    subdistrict_code: str | None = Field(default=None, max_length=32)
    locality_code: str | None = Field(default=None, max_length=32)
    sla_days: int | None = Field(default=None, ge=1, le=365)
    default_priority: str | None = Field(default=None, pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    policy_note: str | None = Field(default=None, max_length=500)
    reason: str = Field(min_length=10, max_length=500)


def _authorized_cases(con: sqlite3.Connection, actor: Actor) -> list[dict]:
    rows = visible_case_rows(con, actor, "read")
    by_id = {row["grievance_id"]: row for row in rows}
    by_id.update(
        (row["grievance_id"], row)
        for row in visible_case_rows(con, actor, "review.read")
    )
    return list(by_id.values())


def _effective_policy(
    con: sqlite3.Connection,
    category_id: str,
    incident_scope: dict[str, str] | None,
    baseline: dict,
) -> dict:
    policy = {
        **baseline,
        "policy_version_id": None,
        "policy_version": None,
        "policy_scope": None,
    }
    if not incident_scope:
        return policy
    candidates = []
    for row in con.execute(
        """SELECT * FROM category_policy_versions
           WHERE category_id=? AND is_current=1""",
        (category_id,),
    ):
        policy_scope = _scope_from_row(row)
        if scope_contains(policy_scope, incident_scope):
            candidates.append(( _specificity(policy_scope), row ))
    if not candidates:
        return policy
    _, selected = max(candidates, key=lambda item: item[0])
    policy.update(
        {
            "sla_days": selected["sla_days"],
            "default_priority": selected["default_priority"],
            "policy_note": selected["policy_note"],
            "policy_version_id": selected["policy_version_id"],
            "policy_version": selected["version"],
            "policy_scope": _scope_from_row(selected),
        }
    )
    return policy


def snapshot_category_policy(
    con: sqlite3.Connection,
    grievance_id: str,
    category_id: str,
    incident_scope: dict[str, str] | None,
    baseline: dict,
) -> dict:
    policy = _effective_policy(con, category_id, incident_scope, baseline)
    con.execute(
        """INSERT INTO grievance_policy_snapshots(
            grievance_id, category_id, policy_version_id, sla_days,
            default_priority, policy_note, responsible_department_id,
            sensitive, identity_hiding, auto_resolution_allowed, captured_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(grievance_id) DO NOTHING""",
        (
            grievance_id,
            category_id,
            policy["policy_version_id"],
            policy["sla_days"],
            policy["default_priority"],
            policy["policy_note"],
            policy["responsible_department_id"],
            int(bool(policy["sensitive"])),
            int(bool(policy["identity_hiding"])),
            int(bool(policy["auto_resolution_allowed"])),
            _now(),
        ),
    )
    return policy


def _governance_audit(
    con: sqlite3.Connection,
    actor: Actor,
    action: str,
    resource_type: str,
    resource_id: str,
    reason: str,
    details: dict | None = None,
) -> None:
    con.execute(
        """INSERT INTO governance_audit_events(
            event_id, actor_user_id, action, resource_type, resource_id,
            reason, details_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            str(uuid.uuid4()),
            actor.user_id,
            action,
            resource_type,
            resource_id,
            _safe_text(reason),
            json.dumps(details or {}, sort_keys=True),
            _now(),
        ),
    )


def _staff_record(row: sqlite3.Row | dict) -> dict:
    return {
        "user_id": row["user_id"],
        "username": row["username"],
        "role": row["role"],
        "is_active": bool(row["is_active"]),
        "department_assignment": row["department_assignment"],
        "jurisdiction": _scope_from_row(row),
        "delegated_roles": json.loads(row["provisioning_roles"] or "[]"),
        "max_direct_staff": int(row["max_direct_staff"] or 0),
        "provisioned_at": row["provisioned_at"],
    }


@router.get("/api/admin/dashboard")
def regional_admin_dashboard(request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        cases = _authorized_cases(con, actor)
        case_ids = {row["grievance_id"] for row in cases}
        status_counts: dict[str, int] = {}
        feedback_counts = {"partial": 0, "disputed": 0, "citizen_feedback_present": 0}
        for row in cases:
            status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
            if row["citizen_feedback"]:
                feedback_counts["citizen_feedback_present"] += 1
        staff_rows = con.execute(
            """SELECT u.user_id, u.role, u.department_assignment,
                      s.region_code, s.district_code, s.subdistrict_code, s.locality_code
               FROM users u JOIN staff_provisioning p ON p.user_id=u.user_id
               JOIN user_authorization_scopes s ON s.user_id=u.user_id
               WHERE p.provisioned_by_user_id=? AND u.is_active=1""",
            (actor.user_id,),
        ).fetchall()
        scoped_staff = [
            row for row in staff_rows
            if actor.scope and scope_contains(actor.scope, _scope_from_row(row))
        ]
        if case_ids:
            placeholders = ",".join("?" for _ in case_ids)
            feedback_counts["partial"] = con.execute(
                f"""SELECT COUNT(*) FROM grievances WHERE grievance_id IN ({placeholders})
                    AND status='PARTIALLY_RESOLVED'""",
                sorted(case_ids),
            ).fetchone()[0]
            feedback_counts["disputed"] = con.execute(
                f"""SELECT COUNT(DISTINCT grievance_id) FROM dispute_records
                    WHERE grievance_id IN ({placeholders}) AND action='DISPUTE'
                    AND grievance_id NOT IN (
                        SELECT d1.grievance_id FROM dispute_records d1
                        WHERE d1.action='CLEAR_DISPUTE' AND d1.created_at >
                            (SELECT MAX(d2.created_at) FROM dispute_records d2
                             WHERE d2.grievance_id=d1.grievance_id AND d2.action='DISPUTE')
                    )""",
                sorted(case_ids),
            ).fetchone()[0]
        else:
            feedback_counts["partial"] = 0
            feedback_counts["disputed"] = 0
        active_incidents = 0
        incident_groups = con.execute(
            """SELECT incident_id FROM incident_groups WHERE status='OPEN'"""
        ).fetchall()
        for group in incident_groups:
            member_ids = {
                row["grievance_id"]
                for row in con.execute(
                    "SELECT grievance_id FROM incident_members WHERE incident_id=?",
                    (group["incident_id"],),
                )
            }
            if member_ids and member_ids.issubset(case_ids):
                active_incidents += 1
    return {
        "jurisdiction": actor.scope,
        "case_count": len(cases),
        "status_counts": status_counts,
        "resolution_quality": feedback_counts,
        "direct_staff_count": len(scoped_staff),
        "open_incident_count": active_incidents,
        "analysis_mode": "JURISDICTION_SCOPED_OPERATIONAL_ANALYTICS",
    }


@router.get("/api/admin/grievances")
def regional_admin_grievances(
    request: Request,
    actor: Actor = Depends(get_actor),
    status: str | None = Query(default=None, max_length=32),
    category_id: str | None = Query(default=None, max_length=32),
    search: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
):
    require_roles(actor, "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        cases = _authorized_cases(con, actor)
    if status:
        cases = [row for row in cases if row["status"] == status]
    if category_id:
        cases = [row for row in cases if row["category_id"] == category_id]
    if search:
        needle = search.casefold().strip()
        cases = [
            row for row in cases
            if needle in str(row["grievance_id"]).casefold()
            or needle in str(row["category_id"]).casefold()
            or needle in str(row["status"]).casefold()
            or (
                not row["sensitive"] and not row["identity_hiding"]
                and not row["protected_disclosure_review"]
                and (needle in str(row["description_redacted"]).casefold()
                     or needle in str(row["broad_location"]).casefold())
            )
        ]
    cases.sort(key=lambda row: row["created_at"] or "", reverse=True)
    total = len(cases)
    page_rows = cases[(page - 1) * limit:page * limit]
    result = []
    for row in page_rows:
        protected = bool(
            row["sensitive"] or row["identity_hiding"]
            or row["protected_disclosure_review"]
        )
        result.append(
            {
                "grievance_id": row["grievance_id"],
                "category_id": row["category_id"],
                "department_id": row["department_id"],
                "status": row["status"],
                "broad_location": "[PROTECTED]" if protected else row["broad_location"],
                "description_redacted": (
                    "[IDENTITY-PROTECTED]" if row["identity_hiding"]
                    else "[PROTECTED]" if protected
                    else row["description_redacted"]
                ),
                "sensitive": bool(row["sensitive"]),
                "identity_hiding": bool(row["identity_hiding"]),
                "protected_disclosure_review": bool(row["protected_disclosure_review"]),
                "due_at": row["due_at"],
                "created_at": row["created_at"],
            }
        )
    return {"grievances": result, "pagination": {"page": page, "limit": limit, "total": total}}


@router.get("/api/admin/staff")
def list_managed_staff(request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        rows = con.execute(
            """SELECT u.user_id, u.username, u.role, u.is_active, u.department_assignment,
                      s.region_code, s.district_code, s.subdistrict_code, s.locality_code,
                      s.provisioning_roles, s.max_direct_staff, p.created_at AS provisioned_at
               FROM users u JOIN staff_provisioning p ON p.user_id=u.user_id
               JOIN user_authorization_scopes s ON s.user_id=u.user_id
               WHERE p.provisioned_by_user_id=? ORDER BY u.user_id""",
            (actor.user_id,),
        ).fetchall()
        return {
            "staff": [
                _staff_record(row)
                for row in rows
                if actor.scope and scope_contains(actor.scope, _scope_from_row(row))
            ]
        }


@router.patch("/api/admin/staff/{target_user_id}")
def manage_staff(
    target_user_id: int,
    body: StaffManagementBody,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "regional_admin")
    changed = body.model_fields_set & {"is_active", "delegated_roles", "max_direct_staff"}
    if not changed:
        raise HTTPException(422, "At least one staff-management field is required")
    if any(
        field in body.model_fields_set and getattr(body, field) is None
        for field in ("is_active", "delegated_roles", "max_direct_staff")
    ):
        raise HTTPException(422, "Managed staff fields cannot be null")
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            row = con.execute(
                """SELECT u.user_id, u.username, u.role, u.is_active,
                          u.department_assignment, s.region_code, s.district_code,
                          s.subdistrict_code, s.locality_code, s.provisioning_roles,
                          s.max_direct_staff
                   FROM users u JOIN user_authorization_scopes s ON s.user_id=u.user_id
                   JOIN staff_provisioning p ON p.user_id=u.user_id
                   WHERE u.user_id=? AND p.provisioned_by_user_id=?""",
                (target_user_id, actor.user_id),
            ).fetchone()
            if row is None or target_user_id == actor.user_id:
                raise HTTPException(404, "Directly managed staff member not found")
            if not actor.scope or not scope_contains(actor.scope, _scope_from_row(row)):
                raise HTTPException(403, "Staff member is outside the administrator's jurisdiction")
            current_roles = set(json.loads(row["provisioning_roles"] or "[]"))
            next_roles = current_roles
            next_limit = int(row["max_direct_staff"])
            if row["role"] == "regional_admin":
                if body.delegated_roles is not None:
                    next_roles = set(body.delegated_roles)
                if body.max_direct_staff is not None:
                    next_limit = body.max_direct_staff
                if not next_roles.issubset(actor.provisioning_roles):
                    raise HTTPException(403, "Delegated roles exceed the administrator's own authority")
                if next_limit > actor.max_direct_staff:
                    raise HTTPException(403, "Delegated staff limit exceeds the administrator's own limit")
                child_count = con.execute(
                    "SELECT COUNT(*) FROM staff_provisioning WHERE provisioned_by_user_id=?",
                    (target_user_id,),
                ).fetchone()[0]
                if next_limit < child_count:
                    raise HTTPException(409, "Delegated staff limit cannot be lower than existing direct reports")
            elif body.delegated_roles is not None or body.max_direct_staff is not None:
                raise HTTPException(422, "Only regional administrators may receive delegated provisioning limits")
            if body.delegated_roles is not None and not set(body.delegated_roles).issubset(
                {"officer", "regional_admin", "auditor"}
            ):
                raise HTTPException(422, "Unsupported delegated role")
            if body.is_active is not None:
                if not body.is_active:
                    affected_user_ids = [
                        row["user_id"]
                        for row in con.execute(
                            """WITH RECURSIVE staff_tree(user_id) AS (
                                   SELECT ?
                                   UNION ALL
                                   SELECT p.user_id FROM staff_provisioning p
                                   JOIN staff_tree parent
                                     ON p.provisioned_by_user_id=parent.user_id
                               )
                               SELECT user_id FROM staff_tree""",
                            (target_user_id,),
                        )
                    ]
                    placeholders = ",".join("?" for _ in affected_user_ids)
                    con.execute(
                        f"UPDATE users SET is_active=0 WHERE user_id IN ({placeholders})",
                        affected_user_ids,
                    )
                    con.execute(
                        f"""UPDATE sessions SET revoked_at=?
                            WHERE user_id IN ({placeholders}) AND revoked_at IS NULL""",
                        [int(datetime.now(timezone.utc).timestamp()), *affected_user_ids],
                    )
                else:
                    con.execute(
                        "UPDATE users SET is_active=1 WHERE user_id=?",
                        (target_user_id,),
                    )
            if row["role"] == "regional_admin":
                con.execute(
                    """UPDATE user_authorization_scopes
                       SET provisioning_roles=?, max_direct_staff=? WHERE user_id=?""",
                    (json.dumps(sorted(next_roles)), next_limit, target_user_id),
                )
            _governance_audit(
                con,
                actor,
                "STAFF_UPDATED",
                "staff",
                str(target_user_id),
                body.reason,
                {
                    "fields": sorted(changed),
                    "is_active": body.is_active,
                    "deactivated_user_count": (
                        len(affected_user_ids)
                        if body.is_active is False else 0
                    ),
                    "delegated_roles": sorted(next_roles),
                    "max_direct_staff": next_limit,
                },
            )
            updated = con.execute(
                """SELECT u.user_id, u.username, u.role, u.is_active,
                          u.department_assignment, s.region_code, s.district_code,
                          s.subdistrict_code, s.locality_code, s.provisioning_roles,
                          s.max_direct_staff, p.created_at AS provisioned_at
                   FROM users u JOIN user_authorization_scopes s ON s.user_id=u.user_id
                   JOIN staff_provisioning p ON p.user_id=u.user_id
                   WHERE u.user_id=?""",
                (target_user_id,),
            ).fetchone()
    return {"staff": _staff_record(updated)}


@router.get("/api/admin/departments")
def list_managed_departments(request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        areas = [
            dict(row)
            for row in con.execute(
                """SELECT area_id, department_id, region_code, district_code,
                          subdistrict_code, locality_code, active, reason, created_at
                   FROM department_service_areas WHERE active=1 ORDER BY department_id"""
            )
            if actor.scope and scope_contains(actor.scope, _scope_from_row(row))
        ]
        departments = [
            dict(row)
            for row in con.execute(
                """SELECT department_id, department_name, service_scope,
                          jurisdiction_type
                   FROM departments ORDER BY department_id"""
            )
        ]
    return {"departments": departments, "service_areas": areas}


@router.post("/api/admin/departments/{department_id}/service-areas", status_code=201)
def create_department_service_area(
    department_id: str,
    body: ServiceAreaBody,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "regional_admin")
    if not body.reason.strip() or len(body.reason.strip()) < 10:
        raise HTTPException(422, "A meaningful service-area reason is required")
    scope = resolve_geographic_scope(
        region_code=body.region_code,
        district_code=body.district_code,
        subdistrict_code=body.subdistrict_code,
        locality_code=body.locality_code,
        include_ancestors=True,
    )
    if scope is None:
        raise HTTPException(422, "An explicit validated service area is required")
    if actor.scope is None or not scope_contains(actor.scope, scope):
        raise HTTPException(403, "Service area exceeds the administrator's jurisdiction")
    area_id = str(uuid.uuid4())
    created_at = _now()
    key = _scope_key(scope)
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            if not con.execute(
                "SELECT 1 FROM departments WHERE department_id=?",
                (department_id,),
            ).fetchone():
                raise HTTPException(404, "Department not found")
            duplicate = con.execute(
                """SELECT area_id FROM department_service_areas
                   WHERE department_id=? AND scope_key=? AND active=1""",
                (department_id, key),
            ).fetchone()
            if duplicate:
                raise HTTPException(409, "This department service area is already active")
            con.execute(
                """INSERT INTO department_service_areas(
                    area_id, department_id, region_code, district_code,
                    subdistrict_code, locality_code, scope_key, active,
                    reason, created_by_user_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)""",
                (
                    area_id, department_id, scope.get("region_code"),
                    scope.get("district_code"), scope.get("subdistrict_code"),
                    scope.get("locality_code"), key, _safe_text(body.reason),
                    actor.user_id, created_at,
                ),
            )
            _governance_audit(
                con, actor, "DEPARTMENT_SERVICE_AREA_CREATED", "department",
                department_id, body.reason, {"area_id": area_id, "scope": scope},
            )
    return {
        "area_id": area_id,
        "department_id": department_id,
        "jurisdiction": scope,
        "active": True,
        "created_at": created_at,
    }


@router.delete("/api/admin/departments/{department_id}/service-areas/{area_id}")
def revoke_department_service_area(
    department_id: str,
    area_id: str,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            row = con.execute(
                """SELECT * FROM department_service_areas
                   WHERE area_id=? AND department_id=? AND active=1""",
                (area_id, department_id),
            ).fetchone()
            if row is None:
                raise HTTPException(404, "Active department service area not found")
            if row["created_by_user_id"] != actor.user_id:
                raise HTTPException(403, "Only the creating administrator may revoke this service area")
            area_scope = _scope_from_row(row)
            if not actor.scope or not scope_contains(actor.scope, area_scope):
                raise HTTPException(403, "Service area is outside the administrator's jurisdiction")
            con.execute(
                """UPDATE department_service_areas
                   SET active=0, revoked_by_user_id=?, revoked_at=?
                   WHERE area_id=?""",
                (actor.user_id, _now(), area_id),
            )
            _governance_audit(
                con, actor, "DEPARTMENT_SERVICE_AREA_REVOKED", "department",
                department_id, "Administrator revoked an assigned service area.",
                {"area_id": area_id, "scope": area_scope},
            )
    return {"area_id": area_id, "active": False}


@router.get("/api/admin/categories")
def list_category_policies(request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        categories = con.execute(
            """SELECT category_id, category, subcategory, responsible_department_id,
                      sla_days, sensitive, identity_hiding, auto_resolution_allowed,
                      default_priority, policy_note FROM categories ORDER BY category_id"""
        ).fetchall()
        versions = con.execute(
            """SELECT * FROM category_policy_versions
               WHERE is_current=1 ORDER BY category_id, scope_key"""
        ).fetchall()
    scoped_versions = [
        {
            "policy_version_id": row["policy_version_id"],
            "category_id": row["category_id"],
            "version": row["version"],
            "jurisdiction": _scope_from_row(row),
            "sla_days": row["sla_days"],
            "default_priority": row["default_priority"],
            "policy_note": row["policy_note"],
            "sensitive": bool(row["sensitive"]),
            "identity_hiding": bool(row["identity_hiding"]),
            "auto_resolution_allowed": bool(row["auto_resolution_allowed"]),
        }
        for row in versions
        if actor.scope and scope_contains(actor.scope, _scope_from_row(row))
    ]
    return {
        "category_master": [
            {
                "category_id": row["category_id"],
                "category": row["category"],
                "subcategory": row["subcategory"],
                "responsible_department_id": row["responsible_department_id"],
                "baseline_sla_days": row["sla_days"],
                "sensitive": bool(row["sensitive"]),
                "identity_hiding": bool(row["identity_hiding"]),
                "auto_resolution_allowed": bool(row["auto_resolution_allowed"]),
                "default_priority": row["default_priority"],
                "policy_note": row["policy_note"],
            }
            for row in categories
        ],
        "jurisdiction_overrides": scoped_versions,
    }


@router.post("/api/admin/categories/{category_id}/policy-versions", status_code=201)
def create_category_policy_version(
    category_id: str,
    body: CategoryPolicyVersionBody,
    request: Request,
    actor: Actor = Depends(get_actor),
):
    require_roles(actor, "regional_admin")
    if body.sla_days is None and body.default_priority is None and body.policy_note is None:
        raise HTTPException(422, "At least one configurable policy field is required")
    if len(body.reason.strip()) < 10:
        raise HTTPException(422, "A meaningful policy-change reason is required")
    scope = resolve_geographic_scope(
        region_code=body.region_code,
        district_code=body.district_code,
        subdistrict_code=body.subdistrict_code,
        locality_code=body.locality_code,
        include_ancestors=True,
    )
    if scope is None:
        raise HTTPException(422, "A jurisdiction-scoped policy version is required")
    if actor.scope is None or not scope_contains(actor.scope, scope):
        raise HTTPException(403, "Policy scope exceeds the administrator's jurisdiction")
    key = _scope_key(scope)
    policy_version_id = str(uuid.uuid4())
    created_at = _now()
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            category = con.execute(
                "SELECT * FROM categories WHERE category_id=?",
                (category_id,),
            ).fetchone()
            if category is None:
                raise HTTPException(404, "Category not found")
            previous = con.execute(
                """SELECT * FROM category_policy_versions
                   WHERE category_id=? AND scope_key=? AND is_current=1""",
                (category_id, key),
            ).fetchone()
            baseline = dict(previous) if previous else dict(category)
            version = con.execute(
                """SELECT COALESCE(MAX(version), 0) + 1
                   FROM category_policy_versions WHERE category_id=? AND scope_key=?""",
                (category_id, key),
            ).fetchone()[0]
            if previous:
                con.execute(
                    """UPDATE category_policy_versions SET is_current=0
                       WHERE category_id=? AND scope_key=? AND is_current=1""",
                    (category_id, key),
                )
            effective = {
                "sla_days": body.sla_days if body.sla_days is not None else baseline["sla_days"],
                "default_priority": body.default_priority or baseline["default_priority"],
                "policy_note": body.policy_note if body.policy_note is not None else baseline["policy_note"],
            }
            con.execute(
                """INSERT INTO category_policy_versions(
                    policy_version_id, category_id, version, region_code,
                    district_code, subdistrict_code, locality_code, scope_key,
                    sla_days, default_priority, policy_note,
                    responsible_department_id, sensitive, identity_hiding,
                    auto_resolution_allowed, is_current, reason,
                    created_by_user_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)""",
                (
                    policy_version_id, category_id, version, scope.get("region_code"),
                    scope.get("district_code"), scope.get("subdistrict_code"),
                    scope.get("locality_code"), key, effective["sla_days"],
                    effective["default_priority"], _safe_text(effective["policy_note"]),
                    category["responsible_department_id"], category["sensitive"],
                    category["identity_hiding"], category["auto_resolution_allowed"],
                    _safe_text(body.reason), actor.user_id, created_at,
                ),
            )
            _governance_audit(
                con,
                actor,
                "CATEGORY_POLICY_VERSION_CREATED",
                "category",
                category_id,
                body.reason,
                {
                    "policy_version_id": policy_version_id,
                    "version": version,
                    "jurisdiction": scope,
                    **effective,
                    "safety_flags_changed": False,
                },
            )
    return {
        "policy_version_id": policy_version_id,
        "category_id": category_id,
        "version": version,
        "jurisdiction": scope,
        **effective,
        "sensitive": bool(category["sensitive"]),
        "identity_hiding": bool(category["identity_hiding"]),
        "auto_resolution_allowed": bool(category["auto_resolution_allowed"]),
        "created_at": created_at,
        "historical_cases_unchanged": True,
    }


@router.get("/api/admin/incidents")
def regional_admin_incidents(request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        allowed_cases = {
            row["grievance_id"]: row for row in _authorized_cases(con, actor)
        }
        allowed_ids = set(allowed_cases)
        groups = con.execute(
            """SELECT incident_id, status, rationale, created_at
               FROM incident_groups ORDER BY created_at DESC"""
        ).fetchall()
        results = []
        for group in groups:
            members = con.execute(
                "SELECT grievance_id FROM incident_members WHERE incident_id=?",
                (group["incident_id"],),
            ).fetchall()
            member_ids = [row["grievance_id"] for row in members]
            if member_ids and set(member_ids).issubset(allowed_ids):
                protected_member = any(
                    allowed_cases[member_id]["sensitive"]
                    or allowed_cases[member_id]["identity_hiding"]
                    or allowed_cases[member_id]["protected_disclosure_review"]
                    for member_id in member_ids
                )
                results.append(
                    {
                        "incident_id": group["incident_id"],
                        "status": group["status"],
                        "rationale": (
                            "[PROTECTED_INCIDENT_RATIONALE_WITHHELD]"
                            if protected_member else group["rationale"]
                        ),
                        "created_at": group["created_at"],
                        "member_count": len(member_ids),
                        "grievance_ids": member_ids,
                    }
                )
    return {"incidents": results}


@router.get("/api/admin/sla-alerts")
def regional_admin_sla_alerts(request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "regional_admin")
    with closing(connect(request.app.state.db_path)) as con:
        allowed_ids = {row["grievance_id"] for row in _authorized_cases(con, actor)}
        if not allowed_ids:
            return {"alerts": []}
        placeholders = ",".join("?" for _ in allowed_ids)
        alerts = con.execute(
            f"""SELECT n.notification_id, n.grievance_id, n.channel, n.event_key,
                       n.state, n.created_at, g.category_id, g.due_at
                FROM notifications n JOIN grievances g ON g.grievance_id=n.grievance_id
                WHERE n.channel='sla_rescue'
                  AND n.grievance_id IN ({placeholders})
                ORDER BY n.created_at DESC LIMIT 200""",
            sorted(allowed_ids),
        ).fetchall()
    return {"alerts": [dict(row) for row in alerts]}


@router.get("/api/admin/health")
def sanitized_system_health(request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "regional_admin", "auditor")
    with closing(connect(request.app.state.db_path)) as con:
        integrity = con.execute("PRAGMA quick_check").fetchone()[0]
        schema_version = get_schema_version(con)
        category_count = con.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        geography_ready = con.execute(
            """SELECT COUNT(*) FROM sqlite_master
               WHERE type='table' AND name='grievance_authorization'"""
        ).fetchone()[0] == 1
    return {
        "status": "healthy" if integrity == "ok" else "degraded",
        "database_integrity": "ok" if integrity == "ok" else "degraded",
        "schema_version": schema_version,
        "category_count": category_count,
        "regional_authorization_ready": geography_ready,
        "external_delivery": "disabled_mock_only",
        "system_paths_or_credentials_exposed": False,
    }


@router.get("/api/auditor/dashboard")
def auditor_dashboard(request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "auditor")
    with closing(connect(request.app.state.db_path)) as con:
        cases = visible_case_rows(con, actor, "read")
        status_counts: dict[str, int] = {}
        for row in cases:
            status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
        allowed_ids = [row["grievance_id"] for row in cases]
        event_count = 0
        if allowed_ids:
            placeholders = ",".join("?" for _ in allowed_ids)
            event_count = con.execute(
                f"SELECT COUNT(*) FROM audit_events WHERE grievance_id IN ({placeholders})",
                allowed_ids,
            ).fetchone()[0]
    return {
        "jurisdiction": actor.scope,
        "case_count": len(cases),
        "status_counts": status_counts,
        "audit_event_count": event_count,
        "read_only": True,
    }


@router.get("/api/auditor/audit")
def auditor_audit(
    request: Request,
    actor: Actor = Depends(get_actor),
    grievance_id: str | None = Query(default=None, max_length=32),
    action: str | None = Query(default=None, max_length=64),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=100),
):
    require_roles(actor, "auditor")
    with closing(connect(request.app.state.db_path)) as con:
        cases = visible_case_rows(con, actor, "audit.read")
        case_map = {row["grievance_id"]: row for row in cases}
        if grievance_id and grievance_id not in case_map:
            raise HTTPException(404, "Authorized audit record not found")
        case_ids = [grievance_id] if grievance_id else list(case_map)
        if not case_ids:
            return {"events": [], "pagination": {"page": page, "limit": limit, "total": 0}}
        placeholders = ",".join("?" for _ in case_ids)
        where_sql = f" WHERE grievance_id IN ({placeholders})"
        params: list = list(case_ids)
        if action:
            where_sql += " AND action=?"
            params.append(action)
        total = con.execute(
            f"SELECT COUNT(*) FROM audit_events{where_sql}", params
        ).fetchone()[0]
        rows = [
            dict(row)
            for row in con.execute(
                f"""SELECT event_id, grievance_id, actor, action, rule_code, reason, created_at
                    FROM audit_events{where_sql}
                    ORDER BY created_at DESC, event_id DESC LIMIT ? OFFSET ?""",
                [*params, limit, (page - 1) * limit],
            )
        ]
    page_rows = rows
    events = []
    for row in page_rows:
        case = case_map[row["grievance_id"]]
        actor_value = row.pop("actor")
        if actor_value.startswith("USER:"):
            role = None
            try:
                staff_id = int(actor_value.split(":", 1)[1])
            except ValueError:
                staff_id = -1
            with closing(connect(request.app.state.db_path)) as con:
                user = con.execute(
                    "SELECT role FROM users WHERE user_id=?",
                    (staff_id,),
                ).fetchone()
                role = user["role"] if user else "staff"
            actor_label = "STAFF" if role != "citizen" else "CITIZEN"
        else:
            actor_label = actor_value
        protected = bool(
            case["sensitive"] or case["identity_hiding"]
            or case["protected_disclosure_review"]
        )
        events.append(
            {
                **row,
                "actor": actor_label,
                "reason": "[REDACTED_PROTECTED_AUDIT_REASON]"
                if protected else row["reason"],
            }
        )
    return {
        "events": events,
        "pagination": {"page": page, "limit": limit, "total": total},
        "read_only": True,
    }
