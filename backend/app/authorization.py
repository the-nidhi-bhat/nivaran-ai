"""Deny-by-default authorization for operational NIVARAN resources."""

from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
import json
import sqlite3
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request

from .db import atomic_transaction, connect
from .geography import database as geography_database


AUTHORIZATION_SCHEMA_VERSION = 2
STAFF_ROLES = frozenset({"officer", "regional_admin", "auditor"})


def ensure_authorization_schema(db_path: str) -> None:
    """Apply additive authorization tables without rewriting existing records."""
    with closing(connect(db_path)) as con:
        with atomic_transaction(con):
            con.execute(
                """CREATE TABLE IF NOT EXISTS authorization_schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )"""
            )
            applied = con.execute(
                "SELECT COALESCE(MAX(version), 0) FROM authorization_schema_migrations"
            ).fetchone()[0]
            if applied > AUTHORIZATION_SCHEMA_VERSION:
                raise RuntimeError(
                    f"Unsupported authorization schema version {applied}"
                )
            if applied == 0:
                statements = (
                    """CREATE TABLE IF NOT EXISTS user_authorization_scopes (
                        user_id INTEGER PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
                        region_code TEXT,
                        district_code TEXT,
                        subdistrict_code TEXT,
                        locality_code TEXT,
                        provisioning_roles TEXT NOT NULL DEFAULT '[]',
                        max_direct_staff INTEGER NOT NULL DEFAULT 0
                            CHECK (max_direct_staff BETWEEN 0 AND 100),
                        CHECK (region_code IS NOT NULL OR district_code IS NOT NULL
                            OR subdistrict_code IS NOT NULL OR locality_code IS NOT NULL)
                    )""",
                    """CREATE TABLE IF NOT EXISTS grievance_authorization (
                        grievance_id TEXT PRIMARY KEY
                            REFERENCES grievances(grievance_id) ON DELETE CASCADE,
                        owner_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
                        region_code TEXT,
                        district_code TEXT,
                        subdistrict_code TEXT,
                        locality_code TEXT,
                        updated_at TEXT NOT NULL
                    )""",
                    """CREATE INDEX IF NOT EXISTS idx_grievance_authorization_owner
                        ON grievance_authorization(owner_user_id)""",
                    """CREATE INDEX IF NOT EXISTS idx_grievance_authorization_geo
                        ON grievance_authorization(region_code, district_code,
                            subdistrict_code, locality_code)""",
                    """CREATE TABLE IF NOT EXISTS staff_provisioning (
                        user_id INTEGER PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
                        provisioned_by_user_id INTEGER NOT NULL
                            REFERENCES users(user_id) ON DELETE RESTRICT,
                        role TEXT NOT NULL CHECK (
                            role IN ('officer', 'regional_admin', 'auditor')
                        ),
                        created_at TEXT NOT NULL
                    )""",
                    """CREATE INDEX IF NOT EXISTS idx_staff_provisioning_parent
                        ON staff_provisioning(provisioned_by_user_id)""",
                    """CREATE TABLE IF NOT EXISTS incident_group_authorization (
                        incident_id TEXT PRIMARY KEY
                            REFERENCES incident_groups(incident_id) ON DELETE CASCADE,
                        created_by_user_id INTEGER NOT NULL
                            REFERENCES users(user_id) ON DELETE RESTRICT
                    )""",
                )
                for statement in statements:
                    con.execute(statement)
                con.execute(
                    """INSERT INTO authorization_schema_migrations(version, applied_at)
                       VALUES (?, datetime('now'))""",
                    (1,),
                )
                applied = 1
            if applied == 1:
                con.execute(
                    """CREATE TABLE IF NOT EXISTS protected_review_delegations (
                        delegation_id TEXT PRIMARY KEY,
                        reviewer_user_id INTEGER NOT NULL
                            REFERENCES users(user_id) ON DELETE CASCADE,
                        granted_by_user_id INTEGER NOT NULL
                            REFERENCES users(user_id) ON DELETE RESTRICT,
                        region_code TEXT,
                        district_code TEXT,
                        subdistrict_code TEXT,
                        locality_code TEXT,
                        scope_key TEXT NOT NULL,
                        reason TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        revoked_at TEXT,
                        revoked_by_user_id INTEGER
                            REFERENCES users(user_id) ON DELETE RESTRICT,
                        CHECK (region_code IS NOT NULL OR district_code IS NOT NULL
                            OR subdistrict_code IS NOT NULL OR locality_code IS NOT NULL)
                    )"""
                )
                con.execute(
                    """CREATE UNIQUE INDEX IF NOT EXISTS
                       idx_protected_review_delegations_active
                       ON protected_review_delegations(reviewer_user_id, scope_key)
                       WHERE revoked_at IS NULL"""
                )
                con.execute(
                    """CREATE INDEX IF NOT EXISTS
                       idx_protected_review_delegations_grantor
                       ON protected_review_delegations(granted_by_user_id, revoked_at)"""
                )
                con.execute(
                    """INSERT INTO authorization_schema_migrations(version, applied_at)
                       VALUES (?, datetime('now'))""",
                    (AUTHORIZATION_SCHEMA_VERSION,),
                )


def resolve_geographic_scope(
    *,
    region_code: str | None = None,
    district_code: str | None = None,
    subdistrict_code: str | None = None,
    locality_code: str | None = None,
    include_ancestors: bool = False,
) -> dict[str, str] | None:
    """Resolve active, routable identifiers and return their canonical ancestry."""
    if not any((region_code, district_code, subdistrict_code, locality_code)):
        return None
    if (subdistrict_code or locality_code) and not district_code:
        raise HTTPException(422, "district_code is required with lower-level geography")

    dependency = geography_database()
    try:
        con = next(dependency)
    except StopIteration as exc:
        raise HTTPException(503, "Geographic reference database unavailable") from exc
    try:
        region = None
        if region_code:
            region = con.execute(
                """SELECT geo_id, official_code, iso_code FROM regions
                   WHERE active=1 AND (official_code=? OR iso_code=? OR geo_id=?)""",
                (region_code, region_code, region_code),
            ).fetchone()
            if region is None:
                raise HTTPException(422, "Unknown region_code")
            _require_routable_geography(con, "region", region_code, region["geo_id"])

        district = None
        if district_code:
            district = con.execute(
                """SELECT d.geo_id, d.district_code, d.region_ref,
                          r.geo_id AS region_geo_id, r.official_code AS region_code,
                          r.iso_code AS region_iso_code
                   FROM districts d
                   JOIN regions r ON r.geo_id=d.region_ref AND r.active=1
                   WHERE d.district_code=? AND d.active=1""",
                (district_code,),
            ).fetchone()
            if district is None:
                raise HTTPException(422, "Unknown district_code")
            _require_routable_geography(
                con, "district", district["district_code"], district["geo_id"]
            )
            _require_routable_geography(
                con, "region",
                district["region_code"] or district["region_iso_code"] or
                str(district["region_geo_id"]),
                district["region_geo_id"],
            )

        subdistrict = None
        if subdistrict_code:
            subdistrict = con.execute(
                """SELECT s.geo_id, s.subdistrict_code, s.district_ref,
                          d.district_code, r.geo_id AS region_geo_id,
                          r.official_code AS region_code, r.iso_code AS region_iso_code
                   FROM subdistricts s
                   JOIN districts d ON d.geo_id=s.district_ref AND d.active=1
                   JOIN regions r ON r.geo_id=d.region_ref AND r.active=1
                   WHERE s.subdistrict_code=? AND s.active=1""",
                (subdistrict_code,),
            ).fetchone()
            if subdistrict is None:
                raise HTTPException(422, "Unknown subdistrict_code")
            _require_routable_geography(
                con, "subdistrict", subdistrict["subdistrict_code"], subdistrict["geo_id"]
            )
            _require_routable_geography(
                con, "district", subdistrict["district_code"], subdistrict["district_ref"]
            )
            _require_routable_geography(
                con, "region",
                subdistrict["region_code"] or subdistrict["region_iso_code"] or
                str(subdistrict["region_geo_id"]),
                subdistrict["region_geo_id"],
            )
            if district and subdistrict["district_ref"] != district["geo_id"]:
                raise HTTPException(
                    422, "subdistrict_code does not belong to district_code"
                )

        locality = None
        if locality_code:
            locality = con.execute(
                """SELECT l.geo_id, l.locality_code, l.district_ref, l.subdistrict_ref,
                          s.geo_id AS subdistrict_geo_id,
                          s.subdistrict_code, s.active AS subdistrict_active,
                          d.district_code, r.geo_id AS region_geo_id,
                          r.official_code AS region_code, r.iso_code AS region_iso_code
                   FROM localities l
                   JOIN districts d ON d.geo_id=l.district_ref AND d.active=1
                   JOIN regions r ON r.geo_id=d.region_ref AND r.active=1
                   LEFT JOIN subdistricts s ON s.geo_id=l.subdistrict_ref
                   WHERE l.locality_code=? AND l.active=1""",
                (locality_code,),
            ).fetchone()
            if locality is None:
                raise HTTPException(422, "Unknown locality_code")
            if locality["subdistrict_ref"] is not None:
                if locality["subdistrict_active"] != 1:
                    raise HTTPException(422, "Inactive subdistrict relationship")
                _require_routable_geography(
                    con, "subdistrict",
                    locality["subdistrict_code"] or str(locality["subdistrict_geo_id"]),
                    locality["subdistrict_geo_id"],
                )
            _require_routable_geography(
                con, "locality", locality["locality_code"], locality["geo_id"]
            )
            _require_routable_geography(
                con, "district", locality["district_code"], locality["district_ref"]
            )
            _require_routable_geography(
                con, "region",
                locality["region_code"] or locality["region_iso_code"] or
                str(locality["region_geo_id"]),
                locality["region_geo_id"],
            )
            if district:
                mapping = con.execute(
                    """SELECT active, quarantined FROM locality_district_mappings
                       WHERE locality_geo_id=? AND district_geo_id=?
                       ORDER BY quarantined DESC LIMIT 1""",
                    (locality["geo_id"], district["geo_id"]),
                ).fetchone()
                _require_routable_mapping(
                    con, locality["geo_id"], district["geo_id"]
                )
                if mapping and mapping["quarantined"]:
                    raise HTTPException(422, "QUARANTINED_GEOGRAPHY")
                if mapping and mapping["active"] != 1:
                    raise HTTPException(422, "INACTIVE_GEOGRAPHIC_MAPPING")
                if locality["district_ref"] != district["geo_id"] and not mapping:
                    raise HTTPException(
                        422, "locality_code does not belong to district_code"
                    )
            elif locality["district_ref"] is None:
                raise HTTPException(422, "locality_code has no active district relationship")
            if subdistrict and locality["subdistrict_ref"] != subdistrict["geo_id"]:
                raise HTTPException(
                    422, "locality_code does not belong to subdistrict_code"
                )

        district_geo_id = (
            district["geo_id"] if district else
            subdistrict["district_ref"] if subdistrict else
            locality["district_ref"] if locality else None
        )
        subdistrict_geo_id = (
            subdistrict["geo_id"] if subdistrict else
            locality["subdistrict_ref"] if locality else None
        )
        region_geo_id = (
            region["geo_id"] if region else
            district["region_ref"] if district else
            None
        )
        if district_geo_id is not None and region is None and (
            include_ancestors or region_geo_id is None
        ):
            parent = con.execute(
                """SELECT r.geo_id, r.official_code, r.iso_code
                   FROM regions r JOIN districts d ON d.region_ref=r.geo_id
                   WHERE d.geo_id=? AND r.active=1""",
                (district_geo_id,),
            ).fetchone()
            region = parent
            region_geo_id = parent["geo_id"] if parent else None
        if region and district_geo_id is not None and district:
            if district["region_ref"] != region["geo_id"]:
                raise HTTPException(422, "district_code does not belong to region_code")

        normalized: dict[str, str] = {}
        if region:
            normalized["region_code"] = str(
                region["official_code"] or region["iso_code"] or region["geo_id"]
            )
        if district_geo_id is not None:
            parent_district = district or con.execute(
                "SELECT geo_id, district_code FROM districts WHERE geo_id=? AND active=1",
                (district_geo_id,),
            ).fetchone()
            if parent_district:
                normalized["district_code"] = str(parent_district["district_code"])
        if subdistrict_geo_id is not None:
            parent_subdistrict = subdistrict or con.execute(
                "SELECT geo_id, subdistrict_code FROM subdistricts WHERE geo_id=? AND active=1",
                (subdistrict_geo_id,),
            ).fetchone()
            if parent_subdistrict:
                normalized["subdistrict_code"] = str(
                    parent_subdistrict["subdistrict_code"]
                )
        if locality:
            normalized["locality_code"] = str(locality["locality_code"])
        return normalized
    finally:
        dependency.close()


def _require_routable_geography(
    con: sqlite3.Connection,
    entity_type: str,
    entity_code: str,
    geo_id: int,
) -> None:
    record = con.execute(
        """SELECT quarantined, routing_eligible
           FROM geo_quarantine_registry
           WHERE entity_type=? AND entity_key IN (?, ?)
             AND (quarantined=1 OR routing_eligible=0)
           LIMIT 1""",
        (entity_type, str(entity_code), str(geo_id)),
    ).fetchone()
    if record:
        raise HTTPException(422, "QUARANTINED_GEOGRAPHY")


def _require_routable_mapping(
    con: sqlite3.Connection,
    locality_geo_id: int,
    district_geo_id: int,
) -> None:
    record = con.execute(
        """SELECT 1 FROM geo_quarantine_registry
           WHERE entity_type='locality_district_mapping'
             AND entity_key LIKE ?
             AND (quarantined=1 OR routing_eligible=0)
           LIMIT 1""",
        (f"{locality_geo_id}:{district_geo_id}:%",),
    ).fetchone()
    if record:
        raise HTTPException(422, "QUARANTINED_GEOGRAPHY")


@dataclass(frozen=True)
class Actor:
    user_id: int
    username: str
    role: str
    department_assignment: str | None
    scope: dict[str, str] | None
    provisioning_roles: frozenset[str]
    max_direct_staff: int
    protected_review_scopes: tuple[dict[str, str], ...] = ()
    department_service_scopes: tuple[dict[str, str], ...] = ()
    department_service_area_managed: bool = False


def get_actor(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> Actor:
    from .auth import get_current_user

    user = get_current_user(request, authorization)
    with closing(connect(request.app.state.db_path)) as con:
        scope_row = con.execute(
            """SELECT region_code, district_code, subdistrict_code, locality_code,
                      provisioning_roles, max_direct_staff
               FROM user_authorization_scopes WHERE user_id=?""",
            (user["user_id"],),
        ).fetchone()
        delegation_rows = con.execute(
            """SELECT d.region_code, d.district_code, d.subdistrict_code,
                      d.locality_code, gs.region_code AS grantor_region_code,
                      gs.district_code AS grantor_district_code,
                      gs.subdistrict_code AS grantor_subdistrict_code,
                      gs.locality_code AS grantor_locality_code
               FROM protected_review_delegations d
               JOIN users grantor ON grantor.user_id=d.granted_by_user_id
               JOIN user_authorization_scopes gs ON gs.user_id=grantor.user_id
               WHERE d.reviewer_user_id=? AND d.revoked_at IS NULL
                 AND grantor.role='regional_admin' AND grantor.is_active=1""",
            (user["user_id"],),
        ).fetchall()
        department_rows = []
        department_area_managed = False
        if user.get("department_assignment"):
            department_rows = con.execute(
                """SELECT region_code, district_code, subdistrict_code, locality_code
                   FROM department_service_areas
                   WHERE department_id=? AND active=1""",
                (user["department_assignment"],),
            ).fetchall()
            department_area_managed = con.execute(
                """SELECT 1 FROM department_service_areas
                   WHERE department_id=? LIMIT 1""",
                (user["department_assignment"],),
            ).fetchone() is not None
    scope = None
    roles: frozenset[str] = frozenset()
    max_staff = 0
    if scope_row:
        scope = {
            key: str(scope_row[key])
            for key in ("region_code", "district_code", "subdistrict_code", "locality_code")
            if scope_row[key] is not None
        }
        roles = frozenset(json.loads(scope_row["provisioning_roles"]))
        max_staff = int(scope_row["max_direct_staff"])
    protected_review_scopes = []
    for row in delegation_rows:
        delegated_scope = {
            key: str(row[key])
            for key in ("region_code", "district_code", "subdistrict_code", "locality_code")
            if row[key] is not None
        }
        grantor_scope = {
            f"{key}_code": str(row[f"grantor_{key}_code"])
            for key in ("region", "district", "subdistrict", "locality")
            if row[f"grantor_{key}_code"] is not None
        }
        if delegated_scope and scope_contains(grantor_scope, delegated_scope):
            protected_review_scopes.append(delegated_scope)
    department_service_scopes = tuple(
        {
            key: str(row[key])
            for key in ("region_code", "district_code", "subdistrict_code", "locality_code")
            if row[key] is not None
        }
        for row in department_rows
    )
    return Actor(
        user_id=user["user_id"],
        username=user["username"],
        role=user["role"],
        department_assignment=user.get("department_assignment"),
        scope=scope,
        provisioning_roles=roles,
        max_direct_staff=max_staff,
        protected_review_scopes=tuple(protected_review_scopes),
        department_service_scopes=department_service_scopes,
        department_service_area_managed=department_area_managed,
    )


def get_optional_actor(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> Actor | None:
    if not authorization:
        return None
    return get_actor(request, authorization)


def require_roles(actor: Actor, *roles: str) -> None:
    if actor.role not in roles:
        raise HTTPException(403, "Role is not authorized for this operation")


def save_user_scope(
    con: sqlite3.Connection,
    user_id: int,
    scope: dict[str, str],
    provisioning_roles: set[str] | frozenset[str],
    max_direct_staff: int,
) -> None:
    con.execute(
        """INSERT INTO user_authorization_scopes(
            user_id, region_code, district_code, subdistrict_code, locality_code,
            provisioning_roles, max_direct_staff
        ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            user_id,
            scope.get("region_code"),
            scope.get("district_code"),
            scope.get("subdistrict_code"),
            scope.get("locality_code"),
            json.dumps(sorted(provisioning_roles)),
            max_direct_staff,
        ),
    )


def scope_contains(parent: dict[str, str], child: dict[str, str], *, strict: bool = False) -> bool:
    levels = ("region_code", "district_code", "subdistrict_code", "locality_code")
    parent_level = next(
        (index for index in range(len(levels) - 1, -1, -1) if parent.get(levels[index])),
        None,
    )
    child_level = next(
        (index for index in range(len(levels) - 1, -1, -1) if child.get(levels[index])),
        None,
    )
    if parent_level is None or child_level is None:
        return False
    if strict and child_level <= parent_level:
        return False
    if child_level < parent_level:
        return False
    return child.get(levels[parent_level]) == parent.get(levels[parent_level])


def save_grievance_authorization(
    con: sqlite3.Connection,
    grievance_id: str,
    owner_user_id: int | None,
    scope: dict[str, str] | None,
    updated_at: str,
) -> None:
    values = scope or {}
    con.execute(
        """INSERT INTO grievance_authorization(
            grievance_id, owner_user_id, region_code, district_code,
            subdistrict_code, locality_code, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            grievance_id,
            owner_user_id,
            values.get("region_code"),
            values.get("district_code"),
            values.get("subdistrict_code"),
            values.get("locality_code"),
            updated_at,
        ),
    )


def case_scope_from_row(row: sqlite3.Row | dict) -> dict[str, str] | None:
    scope = {
        key: str(row[key])
        for key in ("region_code", "district_code", "subdistrict_code", "locality_code")
        if row[key] is not None
    }
    return scope or None


def _row_flag(row: sqlite3.Row | dict, key: str) -> bool:
    try:
        return bool(row[key])
    except (IndexError, KeyError, TypeError):
        return False


def case_is_masked(row: sqlite3.Row | dict) -> bool:
    """Canonical FR-3 masking predicate for staff-facing serializers.

    A case is masked for non-owner staff rendering when its effective
    category is sensitive or identity-hiding, or when the persisted
    protected-disclosure-review (safety-hold) flag is set.
    """
    return (
        _row_flag(row, "sensitive")
        or _row_flag(row, "identity_hiding")
        or _row_flag(row, "protected_disclosure_review")
    )


def masked_case_marker(row: sqlite3.Row | dict) -> str:
    return (
        "[IDENTITY-PROTECTED]"
        if _row_flag(row, "identity_hiding")
        else "[PROTECTED]"
    )


def masked_description(row: sqlite3.Row | dict, text):
    """Description rendering for masked cases (identity marker wins)."""
    return masked_case_marker(row) if case_is_masked(row) else text


def masked_broad_location(row: sqlite3.Row | dict, value):
    """Broad-location rendering for masked cases, using marker convention."""
    return masked_case_marker(row) if case_is_masked(row) else value


def review_context_description(row: sqlite3.Row | dict, text):
    """Sole FR-3 exception: the delegated protected-review context.

    Identity-hiding text is withheld, a safety hold (pdr) alone yields
    ``[PROTECTED]``, and a sensitive-only case (no identity hiding, no
    safety hold) may show its already-redacted description.
    """
    if _row_flag(row, "identity_hiding"):
        return "[IDENTITY-PROTECTED]"
    if _row_flag(row, "protected_disclosure_review"):
        return "[PROTECTED]"
    return text


def can_access_case(actor: Actor, row: sqlite3.Row | dict, action: str) -> bool:
    owner_user_id = row["owner_user_id"]
    if actor.role == "citizen":
        return action in {"read", "citizen_mutation"} and owner_user_id == actor.user_id

    if actor.role not in {"officer", "regional_admin", "auditor"}:
        return False
    if row["status"] == "DRAFT" and action in {
        "read", "audit.read", "insights.read", "case_memory.read",
    }:
        return False
    scope = case_scope_from_row(row)
    if not actor.scope or not scope or not scope_contains(actor.scope, scope):
        return False
    protected = case_is_masked(row)
    if action == "review.read" and not protected:
        return False
    if protected:
        if actor.role == "auditor":
            return action in {"read", "audit.read", "insights.read"}
        if action not in {
            "review.read", "review", "dispute.clear", "work_order.complete",
        }:
            return False
        if not any(
            scope_contains(delegated_scope, scope)
            for delegated_scope in actor.protected_review_scopes
        ):
            return False
    if actor.role == "officer":
        if not actor.department_assignment or row["department_id"] != actor.department_assignment:
            return False
        if actor.department_service_area_managed and not any(
            scope_contains(service_scope, scope)
            for service_scope in actor.department_service_scopes
        ):
            return False
    if actor.role == "auditor":
        return action in {"read", "audit.read", "insights.read"}
    allowed = {
        "officer": {
            "read", "audit.read", "insights.read", "case_memory.read",
            "work_order.complete", "review", "review.read", "incident.manage",
        },
        "regional_admin": {
            "read", "audit.read", "insights.read", "case_memory.read",
            "work_order.complete", "review", "review.read", "incident.manage",
            "notification.create", "sla.scan", "dispute.clear",
        },
    }
    return action in allowed.get(actor.role, set())


def require_case_access(actor: Actor, row: sqlite3.Row | dict, action: str) -> None:
    if not can_access_case(actor, row, action):
        raise HTTPException(403, "Case is outside the actor's authorized scope")


def require_citizen_case(
    actor: Actor | None,
    row: sqlite3.Row | dict,
    has_tracking_token: bool,
) -> bool:
    """Return whether the caller must present a legacy tracking token."""
    owner_user_id = row["owner_user_id"]
    if actor is not None and actor.role != "citizen":
        raise HTTPException(403, "Citizen credentials required")
    if owner_user_id is not None:
        if actor is None or actor.user_id != owner_user_id:
            raise HTTPException(403, "Case belongs to another citizen account")
        return False
    if not has_tracking_token:
        raise HTTPException(403, "Tracking credentials required")
    return True


def visible_case_rows(
    con: sqlite3.Connection,
    actor: Actor,
    action: str = "read",
) -> list[dict]:
    rows = con.execute(
        """SELECT g.*, c.sensitive, c.identity_hiding, c.auto_resolution_allowed,
                  c.responsible_department_id, a.owner_user_id, a.region_code,
                  a.district_code, a.subdistrict_code, a.locality_code
           FROM grievances g JOIN categories c
             ON c.category_id=COALESCE(g.effective_category_id,g.category_id)
           LEFT JOIN grievance_authorization a ON a.grievance_id=g.grievance_id"""
    ).fetchall()
    return [dict(row) for row in rows if can_access_case(actor, row, action)]


def require_group_access(
    con: sqlite3.Connection,
    actor: Actor,
    incident_id: str,
    *,
    mutate: bool,
) -> list[dict]:
    members = con.execute(
        """SELECT g.*, c.sensitive, c.identity_hiding,
                  a.owner_user_id, a.region_code, a.district_code,
                  a.subdistrict_code, a.locality_code
           FROM incident_members m
           JOIN grievances g ON g.grievance_id=m.grievance_id
           JOIN categories c ON c.category_id=COALESCE(g.effective_category_id,g.category_id)
           LEFT JOIN grievance_authorization a ON a.grievance_id=g.grievance_id
           WHERE m.incident_id=?""",
        (incident_id,),
    ).fetchall()
    if members:
        action = "incident.manage" if mutate else "read"
        # Read access may also come from an explicit protected-review
        # delegation (review.read): delegated reviewers may view the
        # group, with identity/broad/rationale withheld by serializers.
        # Mutations still require incident.manage only.
        if not all(
            can_access_case(actor, row, action)
            or (not mutate and can_access_case(actor, row, "review.read"))
            for row in members
        ):
            raise HTTPException(404, "Incident group not found")
        return [dict(row) for row in members]

    creator = con.execute(
        """SELECT created_by_user_id FROM incident_group_authorization
           WHERE incident_id=?""",
        (incident_id,),
    ).fetchone()
    if creator is None or creator["created_by_user_id"] != actor.user_id:
        raise HTTPException(404, "Incident group not found")
    if mutate:
        require_roles(actor, "officer", "regional_admin")
    return []
