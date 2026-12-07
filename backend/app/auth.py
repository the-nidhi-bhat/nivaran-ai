"""Account authentication and profile APIs.

Operational grievance authorization remains on the existing routes until Task
2C. These endpoints authenticate accounts and expose only the current account's
own profile.
"""

from __future__ import annotations

from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from typing import Annotated, Literal
import uuid

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, Header, HTTPException, Path, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from .db import atomic_transaction, connect
from .geography import database as geography_database
from .authorization import (
    Actor,
    get_actor,
    resolve_geographic_scope,
    save_user_scope,
    scope_contains,
)


router = APIRouter(prefix="/api/auth", tags=["authentication"])

AUTH_SCHEMA_VERSION = 1
SESSION_TTL_SECONDS = 7 * 24 * 60 * 60
LOGIN_WINDOW_SECONDS = 15 * 60
LOGIN_ACCOUNT_LIMIT = 5
LOGIN_IP_LIMIT = 30
_USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$")
_EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s.]+(?:\.[^@\s.]+)+$")
_PASSWORD_HASHER = PasswordHasher(type=Type.ID)
_DUMMY_PASSWORD_HASH: str | None = None

_ROLE_METADATA = {
    "citizen": {
        "dashboard": "citizen",
        "permissions": [
            "dashboard.citizen",
            "grievance.create",
            "grievance.read.own",
            "grievance.confirm.own",
            "grievance.feedback.own",
        ],
    },
    "officer": {
        "dashboard": "officer",
        "permissions": [
            "dashboard.officer",
            "case.read.department_jurisdiction",
            "work_order.complete.department_jurisdiction",
            "incident.manage.department_jurisdiction",
        ],
    },
    "regional_admin": {
        "dashboard": "regional_admin",
        "permissions": [
            "dashboard.regional_admin",
            "case.read.assigned_jurisdiction",
            "case.manage.assigned_jurisdiction",
            "staff.provision.delegated",
            "audit.read.assigned_jurisdiction",
        ],
    },
    "auditor": {
        "dashboard": "auditor",
        "permissions": [
            "dashboard.auditor",
            "case.read.assigned_jurisdiction",
            "audit.read.assigned_jurisdiction",
        ],
    },
}


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_auth_schema(db_path: str) -> None:
    """Apply the additive authentication schema migration exactly once."""
    with closing(connect(db_path)) as con:
        with atomic_transaction(con):
            con.execute(
                """CREATE TABLE IF NOT EXISTS auth_schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )"""
            )
            applied = con.execute(
                "SELECT COALESCE(MAX(version), 0) FROM auth_schema_migrations"
            ).fetchone()[0]
            if applied > AUTH_SCHEMA_VERSION:
                raise RuntimeError(
                    f"Unsupported authentication schema version {applied}"
                )
            if applied == 0:
                migration = (
                    """CREATE TABLE IF NOT EXISTS users (
                        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                        email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                        password_hash TEXT NOT NULL,
                        role TEXT NOT NULL CHECK (
                            role IN ('citizen', 'officer', 'regional_admin', 'auditor')
                        ),
                        is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
                        department_assignment TEXT,
                        created_at TEXT NOT NULL,
                        last_login_at TEXT
                    )""",
                    """CREATE TABLE IF NOT EXISTS profiles (
                        user_id INTEGER PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
                        display_name TEXT,
                        preferred_language TEXT NOT NULL DEFAULT 'en'
                            CHECK (preferred_language IN ('en', 'hi', 'mr')),
                        district_code TEXT,
                        subdistrict_code TEXT,
                        locality_code TEXT,
                        updated_at TEXT NOT NULL
                    )""",
                    """CREATE TABLE IF NOT EXISTS sessions (
                        session_id TEXT PRIMARY KEY,
                        user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                        token_hash TEXT NOT NULL UNIQUE,
                        created_at INTEGER NOT NULL,
                        expires_at INTEGER NOT NULL,
                        revoked_at INTEGER
                    )""",
                    """CREATE INDEX IF NOT EXISTS idx_sessions_user_active
                        ON sessions(user_id, revoked_at, expires_at)""",
                    """CREATE TABLE IF NOT EXISTS auth_login_limits (
                        bucket_key TEXT PRIMARY KEY,
                        attempts INTEGER NOT NULL,
                        window_started_at INTEGER NOT NULL
                    )""",
                    """CREATE TABLE IF NOT EXISTS auth_audit_events (
                        event_id TEXT PRIMARY KEY,
                        actor_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
                        target_user_id INTEGER,
                        action TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )""",
                )
                for statement in migration:
                    con.execute(statement)
                con.execute(
                    "INSERT INTO auth_schema_migrations(version, applied_at) VALUES (?, ?)",
                    (AUTH_SCHEMA_VERSION, _utc_iso()),
                )

            con.execute(
                """CREATE TABLE IF NOT EXISTS auth_token_failure_attempts (
                    grievance_id TEXT NOT NULL,
                    failed_at REAL NOT NULL
                )"""
            )
            con.execute(
                """CREATE INDEX IF NOT EXISTS idx_auth_token_failures_case_time
                   ON auth_token_failure_attempts(grievance_id, failed_at)"""
            )

            required_columns = {
                "users": {
                    "user_id", "username", "email", "password_hash", "role",
                    "is_active", "department_assignment", "created_at", "last_login_at",
                },
                "profiles": {
                    "user_id", "display_name", "preferred_language", "district_code",
                    "subdistrict_code", "locality_code", "updated_at",
                },
                "sessions": {
                    "session_id", "user_id", "token_hash", "created_at", "expires_at",
                    "revoked_at",
                },
                "auth_login_limits": {"bucket_key", "attempts", "window_started_at"},
                "auth_audit_events": {
                    "event_id", "actor_user_id", "target_user_id", "action", "created_at",
                },
            }
            for table, expected in required_columns.items():
                actual = {
                    row["name"] for row in con.execute(f"PRAGMA table_info({table})")
                }
                if not expected.issubset(actual):
                    missing = ", ".join(sorted(expected - actual))
                    raise RuntimeError(
                        f"Incompatible authentication table {table}; missing: {missing}"
                    )


class _ProfileFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=100)
    preferred_language: Literal["en", "hi", "mr"] = "en"
    district_code: str | None = Field(default=None, max_length=32)
    subdistrict_code: str | None = Field(default=None, max_length=32)
    locality_code: str | None = Field(default=None, max_length=32)


class _AccountBody(_ProfileFields):
    username: str = Field(min_length=3, max_length=64)
    email: str = Field(min_length=5, max_length=128)
    password: str = Field(min_length=12, max_length=128)


class RegisterBody(_AccountBody):
    pass


class LoginBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identifier: str = Field(min_length=3, max_length=128)
    password: str = Field(min_length=1, max_length=128)


class StaffProvisionBody(_AccountBody):
    role: Literal["officer", "regional_admin", "auditor"]
    department_assignment: str | None = Field(default=None, min_length=1, max_length=64)
    authorized_region_code: str | None = Field(default=None, max_length=32)
    authorized_district_code: str | None = Field(default=None, max_length=32)
    authorized_subdistrict_code: str | None = Field(default=None, max_length=32)
    authorized_locality_code: str | None = Field(default=None, max_length=32)
    delegated_roles: list[Literal["officer", "regional_admin", "auditor"]] = Field(
        default_factory=list, max_length=3
    )
    max_direct_staff: int = Field(default=0, ge=0, le=100)


class ProtectedReviewDelegationBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    region_code: str | None = Field(default=None, max_length=32)
    district_code: str | None = Field(default=None, max_length=32)
    subdistrict_code: str | None = Field(default=None, max_length=32)
    locality_code: str | None = Field(default=None, max_length=32)
    reason: str = Field(min_length=10, max_length=500)


class BootstrapAdminBody(RegisterBody):
    authorized_region_code: str | None = Field(default=None, max_length=32)
    authorized_district_code: str | None = Field(default=None, max_length=32)
    authorized_subdistrict_code: str | None = Field(default=None, max_length=32)
    authorized_locality_code: str | None = Field(default=None, max_length=32)
    delegated_roles: list[Literal["officer", "regional_admin", "auditor"]] = Field(
        default_factory=lambda: ["officer", "auditor"], max_length=3
    )
    max_direct_staff: int = Field(default=20, ge=0, le=100)


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=100)
    preferred_language: Literal["en", "hi", "mr"] | None = None
    district_code: str | None = Field(default=None, max_length=32)
    subdistrict_code: str | None = Field(default=None, max_length=32)
    locality_code: str | None = Field(default=None, max_length=32)


@contextmanager
def _geography_connection():
    dependency = geography_database()
    try:
        con = next(dependency)
    except StopIteration as exc:
        raise HTTPException(503, "Geographic reference database unavailable") from exc
    try:
        yield con
    finally:
        dependency.close()


def _normalized_profile(payload: _ProfileFields | ProfileUpdate,
                        existing: dict | None = None) -> dict:
    values = {
        "display_name": None,
        "preferred_language": "en",
        "district_code": None,
        "subdistrict_code": None,
        "locality_code": None,
    }
    if existing:
        values.update(existing)
    fields_set = getattr(payload, "model_fields_set", set())
    for field in values:
        if field in fields_set or not existing:
            value = getattr(payload, field)
            if field == "preferred_language" and value is None:
                raise HTTPException(422, "preferred_language cannot be null")
            values[field] = value.strip() if isinstance(value, str) else value
    if values["display_name"] == "":
        values["display_name"] = None
    for field in ("district_code", "subdistrict_code", "locality_code"):
        if values[field] == "":
            values[field] = None
    return values


def _validate_geography(profile: dict) -> None:
    district_code = profile["district_code"]
    subdistrict_code = profile["subdistrict_code"]
    locality_code = profile["locality_code"]
    if not any((district_code, subdistrict_code, locality_code)):
        return
    if not district_code and (subdistrict_code or locality_code):
        raise HTTPException(422, "district_code is required with lower-level geography")

    with _geography_connection() as con:
        district = con.execute(
            "SELECT geo_id FROM districts WHERE district_code=? AND active=1",
            (district_code,),
        ).fetchone()
        if district is None:
            raise HTTPException(422, "Unknown district_code")
        district_geo_id = district["geo_id"]

        subdistrict_geo_id = None
        if subdistrict_code:
            subdistrict = con.execute(
                """SELECT geo_id FROM subdistricts
                   WHERE subdistrict_code=? AND district_ref=? AND active=1""",
                (subdistrict_code, district_geo_id),
            ).fetchone()
            if subdistrict is None:
                raise HTTPException(422, "subdistrict_code does not belong to district_code")
            subdistrict_geo_id = subdistrict["geo_id"]

        if locality_code:
            query = (
                "SELECT geo_id FROM localities "
                "WHERE locality_code=? AND district_ref=? AND active=1"
            )
            params: tuple = (locality_code, district_geo_id)
            if subdistrict_geo_id is not None:
                query += " AND subdistrict_ref=?"
                params += (subdistrict_geo_id,)
            if con.execute(query, params).fetchone() is None:
                raise HTTPException(
                    422, "locality_code does not belong to the supplied geography"
                )


def _rate_limit_keys(identifier: str, remote_addr: str) -> tuple[tuple[str, int], ...]:
    account_input = f"account:{identifier}\0{remote_addr}".encode()
    ip_input = f"ip:{remote_addr}".encode()
    return (
        (hashlib.sha256(account_input).hexdigest(), LOGIN_ACCOUNT_LIMIT),
        (hashlib.sha256(ip_input).hexdigest(), LOGIN_IP_LIMIT),
    )


def _consume_login_attempt(db_path: str, identifier: str, remote_addr: str) -> int | None:
    """Atomically consume account/IP login budgets; return retry seconds if limited."""
    now = int(time.time())
    keys = _rate_limit_keys(identifier, remote_addr)
    with closing(connect(db_path)) as con:
        with atomic_transaction(con):
            con.execute(
                "DELETE FROM auth_login_limits WHERE window_started_at < ?",
                (now - LOGIN_WINDOW_SECONDS,),
            )
            rows = {}
            for key, limit in keys:
                row = con.execute(
                    "SELECT attempts, window_started_at FROM auth_login_limits WHERE bucket_key=?",
                    (key,),
                ).fetchone()
                if row and now - row["window_started_at"] < LOGIN_WINDOW_SECONDS:
                    rows[key] = (row["attempts"], row["window_started_at"], limit)
                else:
                    rows[key] = (0, now, limit)

            retry_after = max(
                (
                    LOGIN_WINDOW_SECONDS - (now - started)
                    for attempts, started, limit in rows.values()
                    if attempts >= limit
                ),
                default=0,
            )
            if retry_after:
                return retry_after

            for key, (attempts, started, _) in rows.items():
                con.execute(
                    """INSERT INTO auth_login_limits(bucket_key, attempts, window_started_at)
                       VALUES (?, ?, ?)
                       ON CONFLICT(bucket_key) DO UPDATE SET
                           attempts=excluded.attempts,
                           window_started_at=excluded.window_started_at""",
                    (key, attempts + 1, started),
                )
    return None


def _create_session(con: sqlite3.Connection, user_id: int) -> tuple[str, int]:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    expires_at = now + SESSION_TTL_SECONDS
    con.execute(
        """INSERT INTO sessions(session_id, user_id, token_hash, created_at, expires_at)
           VALUES (?, ?, ?, ?, ?)""",
        (
            str(uuid.uuid4()),
            user_id,
            hashlib.sha256(token.encode("utf-8")).hexdigest(),
            now,
            expires_at,
        ),
    )
    return token, expires_at


def _role_metadata(role: str) -> dict:
    return {
        **_ROLE_METADATA[role],
        "permissions": list(_ROLE_METADATA[role]["permissions"]),
        "permission_scope": "server_enforced_role_and_resource_authorization",
        "operational_authorization_enforced": True,
    }


def _public_user(row: dict, profile: dict | None = None) -> dict:
    return {
        "user_id": row["user_id"],
        "username": row["username"],
        "email": row["email"],
        "role": row["role"],
        "is_active": bool(row["is_active"]),
        "department_assignment": row.get("department_assignment"),
        "profile": profile or {
            "display_name": None,
            "preferred_language": "en",
            "district_code": None,
            "subdistrict_code": None,
            "locality_code": None,
        },
        "role_metadata": _role_metadata(row["role"]),
    }


def _create_user(con: sqlite3.Connection, payload: _AccountBody,
                 role: str, department_assignment: str | None = None) -> dict:
    profile = _normalized_profile(payload)
    _validate_geography(profile)
    if role == "officer" and department_assignment is None:
        raise HTTPException(422, "department_assignment is required for officers")
    if department_assignment is not None:
        if con.execute(
            "SELECT 1 FROM departments WHERE department_id=?",
            (department_assignment,),
        ).fetchone() is None:
            raise HTTPException(422, "Unknown department_assignment")

    username = payload.username.strip().lower()
    email = payload.email.strip().lower()
    if not _USERNAME_RE.fullmatch(username):
        raise HTTPException(422, "Invalid username")
    if not _EMAIL_RE.fullmatch(email):
        raise HTTPException(422, "Invalid email address")
    if con.execute(
        "SELECT 1 FROM users WHERE username=? OR email=? LIMIT 1",
        (username, email),
    ).fetchone():
        raise HTTPException(409, "Username or email already registered")

    password_hash = _PASSWORD_HASHER.hash(payload.password)
    created_at = _utc_iso()
    try:
        cursor = con.execute(
            """INSERT INTO users(
                username, email, password_hash, role, department_assignment, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)""",
            (username, email, password_hash, role, department_assignment, created_at),
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "Username or email already registered") from exc

    user_id = cursor.lastrowid
    if user_id is None:
        raise RuntimeError("Account insert did not return a user ID")
    con.execute(
        """INSERT INTO profiles(
            user_id, display_name, preferred_language, district_code,
            subdistrict_code, locality_code, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            user_id,
            profile["display_name"],
            profile["preferred_language"],
            profile["district_code"],
            profile["subdistrict_code"],
            profile["locality_code"],
            created_at,
        ),
    )
    row = {
        "user_id": user_id,
        "username": username,
        "email": email,
        "role": role,
        "is_active": 1,
        "department_assignment": department_assignment,
    }
    return _public_user(row, profile)


def _set_no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


def _auth_response(user: dict, token: str, expires_at: int) -> dict:
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": datetime.fromtimestamp(expires_at, timezone.utc).isoformat(),
        "user": user,
    }


def get_current_user(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> dict:
    if not authorization:
        raise HTTPException(401, "Authentication required")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token or " " in token:
        raise HTTPException(401, "Invalid bearer credentials")
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = int(time.time())
    with closing(connect(request.app.state.db_path)) as con:
        row = con.execute(
            """SELECT u.user_id, u.username, u.email, u.role, u.is_active,
                      u.department_assignment, s.session_id
               FROM sessions s JOIN users u ON u.user_id=s.user_id
               WHERE s.token_hash=? AND s.revoked_at IS NULL
                 AND s.expires_at>? AND u.is_active=1""",
            (token_hash, now),
        ).fetchone()
    if row is None:
        raise HTTPException(401, "Invalid or expired session")
    return dict(row)


CurrentUser = Annotated[dict, Depends(get_current_user)]


@router.post("/register", status_code=201)
def register(payload: RegisterBody, request: Request, response: Response) -> dict:
    """Create a citizen account only; caller-supplied roles are rejected."""
    profile = _normalized_profile(payload)
    _validate_geography(profile)
    path = request.app.state.db_path
    with closing(connect(path)) as con:
        with atomic_transaction(con):
            user = _create_user(con, payload, "citizen")
            token, expires_at = _create_session(con, user["user_id"])
    _set_no_store(response)
    return _auth_response(user, token, expires_at)


@router.post("/login")
def login(payload: LoginBody, request: Request, response: Response) -> dict:
    global _DUMMY_PASSWORD_HASH

    identifier = payload.identifier.strip().lower()
    retry_after = _consume_login_attempt(
        request.app.state.db_path,
        identifier,
        request.client.host if request.client else "unknown",
    )
    if retry_after is not None:
        raise HTTPException(
            429,
            "Too many login attempts; try again later",
            headers={"Retry-After": str(retry_after)},
        )

    with closing(connect(request.app.state.db_path)) as con:
        row = con.execute(
            """SELECT user_id, username, email, password_hash, role,
                      is_active, department_assignment
               FROM users WHERE username=? OR email=?""",
            (identifier, identifier),
        ).fetchone()

    if row is None:
        if _DUMMY_PASSWORD_HASH is None:
            _DUMMY_PASSWORD_HASH = _PASSWORD_HASHER.hash(secrets.token_urlsafe(32))
        try:
            _PASSWORD_HASHER.verify(_DUMMY_PASSWORD_HASH, payload.password)
        except (InvalidHashError, VerificationError):
            pass
        raise HTTPException(401, "Invalid credentials")

    try:
        password_valid = _PASSWORD_HASHER.verify(row["password_hash"], payload.password)
    except (InvalidHashError, VerificationError):
        password_valid = False
    if not password_valid or not row["is_active"]:
        raise HTTPException(401, "Invalid credentials")

    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            current = con.execute(
                "SELECT is_active,password_hash FROM users WHERE user_id=?",
                (row["user_id"],),
            ).fetchone()
            if current is None or not current["is_active"] or current["password_hash"] != row["password_hash"]:
                raise HTTPException(401, "Invalid credentials")
            token, expires_at = _create_session(con, row["user_id"])
            con.execute(
                "UPDATE users SET last_login_at=? WHERE user_id=?",
                (_utc_iso(), row["user_id"]),
            )
            profile_row = con.execute(
                """SELECT display_name, preferred_language, district_code,
                          subdistrict_code, locality_code
                   FROM profiles WHERE user_id=?""",
                (row["user_id"],),
            ).fetchone()
    user_row = dict(row)
    profile = dict(profile_row) if profile_row else None
    _set_no_store(response)
    return _auth_response(_public_user(user_row, profile), token, expires_at)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, user: CurrentUser) -> Response:
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            con.execute(
                "UPDATE sessions SET revoked_at=? WHERE session_id=? AND revoked_at IS NULL",
                (int(time.time()), user["session_id"]),
            )
    _set_no_store(response)
    response.status_code = 204
    return response


@router.get("/me")
def profile(
    request: Request,
    response: Response,
    user: CurrentUser,
    actor: Actor = Depends(get_actor),
) -> dict:
    with closing(connect(request.app.state.db_path)) as con:
        profile_row = con.execute(
            """SELECT display_name, preferred_language, district_code,
                      subdistrict_code, locality_code
               FROM profiles WHERE user_id=?""",
            (user["user_id"],),
        ).fetchone()
    _set_no_store(response)
    public_user = _public_user(user, dict(profile_row) if profile_row else None)
    if actor.protected_review_scopes:
        metadata = public_user["role_metadata"]
        metadata["permissions"].append("case.review.protected_jurisdiction")
        metadata["protected_review_jurisdictions"] = list(actor.protected_review_scopes)
    return {"user": public_user}


@router.patch("/me")
def update_profile(
    payload: ProfileUpdate,
    request: Request,
    response: Response,
    user: CurrentUser,
) -> dict:
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            current = con.execute(
                """SELECT display_name, preferred_language, district_code,
                          subdistrict_code, locality_code
                   FROM profiles WHERE user_id=?""",
                (user["user_id"],),
            ).fetchone()
            if current is None:
                raise HTTPException(404, "Profile not found")
            updated = _normalized_profile(payload, dict(current))
            _validate_geography(updated)
            con.execute(
                """UPDATE profiles SET display_name=?, preferred_language=?,
                   district_code=?, subdistrict_code=?, locality_code=?, updated_at=?
                   WHERE user_id=?""",
                (
                    updated["display_name"],
                    updated["preferred_language"],
                    updated["district_code"],
                    updated["subdistrict_code"],
                    updated["locality_code"],
                    _utc_iso(),
                    user["user_id"],
                ),
            )
    _set_no_store(response)
    return {"user": _public_user(user, updated)}


@router.post("/bootstrap-admin", status_code=201)
def bootstrap_admin(
    payload: BootstrapAdminBody,
    request: Request,
    response: Response,
) -> dict:
    """Provision the first regional administrator using an explicit one-time secret."""
    configured_token = os.environ.get("NIVARAN_AUTH_BOOTSTRAP_TOKEN", "")
    if len(configured_token) < 32:
        raise HTTPException(503, "Secure administrator bootstrap is not configured")
    peer = request.client.host if request.client else "unknown"
    retry_after = _consume_login_attempt(request.app.state.db_path, "bootstrap", f"bootstrap:{peer}")
    if retry_after is not None:
        raise HTTPException(429, "Too many bootstrap attempts", headers={"Retry-After": str(retry_after)})
    bootstrap_token = request.headers.get("x-auth-bootstrap-token")
    if not bootstrap_token or not hmac.compare_digest(bootstrap_token.encode(), configured_token.encode()):
        raise HTTPException(403, "Administrator bootstrap authorization required")

    profile_values = _normalized_profile(payload)
    _validate_geography(profile_values)
    assignment = resolve_geographic_scope(
        region_code=payload.authorized_region_code,
        district_code=payload.authorized_district_code,
        subdistrict_code=payload.authorized_subdistrict_code,
        locality_code=payload.authorized_locality_code,
    )
    if assignment is None:
        raise HTTPException(422, "An explicit administrator jurisdiction is required")
    if "regional_admin" in payload.delegated_roles and payload.max_direct_staff == 0:
        raise HTTPException(422, "Delegated administrators require a positive staff limit")
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            existing = con.execute(
                "SELECT 1 FROM users WHERE role='regional_admin' LIMIT 1"
            ).fetchone()
            if existing:
                raise HTTPException(409, "Initial administrator has already been provisioned")
            user = _create_user(con, payload, "regional_admin")
            save_user_scope(
                con,
                user["user_id"],
                assignment,
                set(payload.delegated_roles),
                payload.max_direct_staff,
            )
            token, expires_at = _create_session(con, user["user_id"])
            con.execute(
                """INSERT INTO auth_audit_events(
                    event_id, actor_user_id, target_user_id, action, created_at
                ) VALUES (?, NULL, ?, 'INITIAL_ADMIN_PROVISIONED', ?)""",
                (str(uuid.uuid4()), user["user_id"], _utc_iso()),
            )
    _set_no_store(response)
    return _auth_response(user, token, expires_at)


@router.post("/staff", status_code=201)
def provision_staff(
    payload: StaffProvisionBody,
    request: Request,
    response: Response,
    actor: Actor = Depends(get_actor),
) -> dict:
    """Provision staff accounts only when authorized by a regional administrator."""
    if actor.role != "regional_admin":
        raise HTTPException(403, "Regional administrator authorization required")

    assignment = resolve_geographic_scope(
        region_code=payload.authorized_region_code,
        district_code=payload.authorized_district_code,
        subdistrict_code=payload.authorized_subdistrict_code,
        locality_code=payload.authorized_locality_code,
    )
    if assignment is None or actor.scope is None:
        raise HTTPException(403, "Explicit staff and administrator jurisdictions are required")
    if payload.role not in actor.provisioning_roles:
        raise HTTPException(403, "Requested staff role exceeds delegated provisioning limits")
    if not scope_contains(
        actor.scope, assignment, strict=payload.role == "regional_admin"
    ):
        raise HTTPException(403, "Staff jurisdiction exceeds the administrator's assignment")
    if payload.role == "regional_admin":
        if not set(payload.delegated_roles).issubset(actor.provisioning_roles):
            raise HTTPException(403, "Delegated roles exceed the administrator's limits")
        if payload.max_direct_staff > actor.max_direct_staff:
            raise HTTPException(403, "Delegated staff limit exceeds the administrator's limit")
    elif payload.delegated_roles or payload.max_direct_staff:
        raise HTTPException(422, "Only regional administrators may receive delegated limits")
    if payload.role == "officer":
        if not payload.department_assignment:
            raise HTTPException(422, "Officer department assignment is required")
        if actor.department_assignment and payload.department_assignment != actor.department_assignment:
            raise HTTPException(403, "Officer department exceeds the administrator's assignment")

    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            if payload.role == "officer":
                if not con.execute(
                    "SELECT 1 FROM departments WHERE department_id=?",
                    (payload.department_assignment,),
                ).fetchone():
                    raise HTTPException(422, "Unknown officer department assignment")
                configured_areas = con.execute(
                    """SELECT region_code, district_code, subdistrict_code, locality_code
                       FROM department_service_areas
                       WHERE department_id=? AND active=1""",
                    (payload.department_assignment,),
                ).fetchall()
                area_management_started = con.execute(
                    """SELECT 1 FROM department_service_areas
                       WHERE department_id=? LIMIT 1""",
                    (payload.department_assignment,),
                ).fetchone() is not None
                if area_management_started and not any(
                    scope_contains(assignment, {
                        key: str(area[key])
                        for key in ("region_code", "district_code", "subdistrict_code", "locality_code")
                        if area[key] is not None
                    })
                    or scope_contains({
                        key: str(area[key])
                        for key in ("region_code", "district_code", "subdistrict_code", "locality_code")
                        if area[key] is not None
                    }, assignment)
                    for area in configured_areas
                ):
                    raise HTTPException(
                        403,
                        "Officer jurisdiction does not overlap an active department service area",
                    )
            provisioned_count = con.execute(
                """SELECT COUNT(*) FROM staff_provisioning
                   WHERE provisioned_by_user_id=?""",
                (actor.user_id,),
            ).fetchone()[0]
            if provisioned_count >= actor.max_direct_staff:
                raise HTTPException(403, "Delegated staff provisioning limit reached")
            user = _create_user(
                con,
                payload,
                payload.role,
                payload.department_assignment,
            )
            save_user_scope(
                con,
                user["user_id"],
                assignment,
                set(payload.delegated_roles),
                payload.max_direct_staff,
            )
            con.execute(
                """INSERT INTO staff_provisioning(
                    user_id, provisioned_by_user_id, role, created_at
                ) VALUES (?, ?, ?, ?)""",
                (user["user_id"], actor.user_id, payload.role, _utc_iso()),
            )
            con.execute(
                """INSERT INTO auth_audit_events(
                    event_id, actor_user_id, target_user_id, action, created_at
                ) VALUES (?, ?, ?, 'STAFF_PROVISIONED', ?)""",
                (str(uuid.uuid4()), actor.user_id, user["user_id"], _utc_iso()),
            )
    _set_no_store(response)
    return {"user": user, "message": "Staff account created; the staff member must log in."}


@router.post("/staff/{target_user_id}/review-delegations", status_code=201)
def delegate_protected_review(
    payload: ProtectedReviewDelegationBody,
    request: Request,
    response: Response,
    target_user_id: int = Path(ge=1),
    actor: Actor = Depends(get_actor),
) -> dict:
    """Grant a staff reviewer bounded, explicit protected-case authority."""
    if actor.role != "regional_admin":
        raise HTTPException(403, "Regional administrator authorization required")
    if actor.user_id == target_user_id:
        raise HTTPException(403, "A regional administrator cannot grant permission to themself")
    reason = payload.reason.strip()
    if len(reason) < 10:
        raise HTTPException(422, "A meaningful delegation reason is required")

    delegated_scope = resolve_geographic_scope(
        region_code=payload.region_code,
        district_code=payload.district_code,
        subdistrict_code=payload.subdistrict_code,
        locality_code=payload.locality_code,
    )
    if delegated_scope is None or actor.scope is None:
        raise HTTPException(422, "An explicit delegated jurisdiction is required")
    if not scope_contains(actor.scope, delegated_scope):
        raise HTTPException(403, "Delegated jurisdiction exceeds the administrator's assignment")

    scope_key = json.dumps(delegated_scope, sort_keys=True, separators=(",", ":"))
    delegation_id = str(uuid.uuid4())
    created_at = _utc_iso()
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            target = con.execute(
                """SELECT u.user_id, u.role, u.is_active, s.region_code,
                          s.district_code, s.subdistrict_code, s.locality_code
                   FROM users u LEFT JOIN user_authorization_scopes s
                     ON s.user_id=u.user_id
                   WHERE u.user_id=?""",
                (target_user_id,),
            ).fetchone()
            if target is None or not target["is_active"]:
                raise HTTPException(404, "Active staff account not found")
            if target["role"] not in {"officer", "regional_admin"}:
                raise HTTPException(403, "Protected review cannot be delegated to this role")
            if target["role"] not in actor.provisioning_roles:
                raise HTTPException(403, "Reviewer role exceeds the administrator's delegated limits")
            target_scope = {
                key: str(target[key])
                for key in ("region_code", "district_code", "subdistrict_code", "locality_code")
                if target[key] is not None
            }
            if not scope_contains(target_scope, delegated_scope):
                raise HTTPException(403, "Delegated jurisdiction exceeds the reviewer's assignment")
            existing = con.execute(
                """SELECT delegation_id FROM protected_review_delegations
                   WHERE reviewer_user_id=? AND scope_key=? AND revoked_at IS NULL""",
                (target_user_id, scope_key),
            ).fetchone()
            if existing:
                raise HTTPException(409, "An active delegation already covers this jurisdiction")
            con.execute(
                """INSERT INTO protected_review_delegations(
                    delegation_id, reviewer_user_id, granted_by_user_id,
                    region_code, district_code, subdistrict_code, locality_code,
                    scope_key, reason, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    delegation_id,
                    target_user_id,
                    actor.user_id,
                    delegated_scope.get("region_code"),
                    delegated_scope.get("district_code"),
                    delegated_scope.get("subdistrict_code"),
                    delegated_scope.get("locality_code"),
                    scope_key,
                    reason,
                    created_at,
                ),
            )
            con.execute(
                """INSERT INTO auth_audit_events(
                    event_id, actor_user_id, target_user_id, action, created_at
                ) VALUES (?, ?, ?, 'PROTECTED_REVIEW_DELEGATED', ?)""",
                (str(uuid.uuid4()), actor.user_id, target_user_id, created_at),
            )
    _set_no_store(response)
    return {
        "delegation_id": delegation_id,
        "reviewer_user_id": target_user_id,
        "jurisdiction": delegated_scope,
        "granted_at": created_at,
    }


@router.delete("/staff/{target_user_id}/review-delegations/{delegation_id}", status_code=204)
def revoke_protected_review(
    request: Request,
    response: Response,
    target_user_id: int = Path(ge=1),
    delegation_id: str = Path(min_length=1, max_length=64),
    actor: Actor = Depends(get_actor),
) -> Response:
    if actor.role != "regional_admin":
        raise HTTPException(403, "Regional administrator authorization required")
    revoked_at = _utc_iso()
    with closing(connect(request.app.state.db_path)) as con:
        with atomic_transaction(con):
            delegation = con.execute(
                """SELECT delegation_id, reviewer_user_id, granted_by_user_id,
                          region_code, district_code, subdistrict_code, locality_code,
                          revoked_at
                   FROM protected_review_delegations
                   WHERE delegation_id=? AND reviewer_user_id=?""",
                (delegation_id, target_user_id),
            ).fetchone()
            if delegation is None:
                raise HTTPException(404, "Review delegation not found")
            if delegation["granted_by_user_id"] != actor.user_id:
                raise HTTPException(403, "Only the granting administrator may revoke this delegation")
            if delegation["revoked_at"] is not None:
                raise HTTPException(409, "Review delegation is already revoked")
            delegated_scope = {
                key: str(delegation[key])
                for key in ("region_code", "district_code", "subdistrict_code", "locality_code")
                if delegation[key] is not None
            }
            if not actor.scope or not scope_contains(actor.scope, delegated_scope):
                raise HTTPException(403, "Delegation is outside the administrator's current jurisdiction")
            con.execute(
                """UPDATE protected_review_delegations
                   SET revoked_at=?, revoked_by_user_id=?
                   WHERE delegation_id=? AND revoked_at IS NULL""",
                (revoked_at, actor.user_id, delegation_id),
            )
            con.execute(
                """INSERT INTO auth_audit_events(
                    event_id, actor_user_id, target_user_id, action, created_at
                ) VALUES (?, ?, ?, 'PROTECTED_REVIEW_REVOKED', ?)""",
                (str(uuid.uuid4()), actor.user_id, target_user_id, revoked_at),
            )
    _set_no_store(response)
    return Response(status_code=204)
