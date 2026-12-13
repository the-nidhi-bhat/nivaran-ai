"""Helpers for seeding explicit authenticated principals in backend tests."""

from __future__ import annotations

from datetime import datetime, timezone
from contextlib import closing
import hashlib
import json
import secrets
import uuid

from app.db import connect


TEST_SCOPE = {
    "region_code": "NANDED-DEMO-REGION",
    "district_code": "NANDED-DEMO",
}


def create_test_staff(
    client,
    *,
    role: str = "regional_admin",
    department: str | None = None,
    scope: dict[str, str] | None = None,
    provisioning_roles: tuple[str, ...] = ("officer", "auditor"),
    max_direct_staff: int = 20,
) -> dict[str, str]:
    """Create a test-only staff account and return its real bearer header."""
    user_id = None
    username = f"test-{role}-{uuid.uuid4().hex[:12]}"
    email = f"{username}@example.test"
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc).isoformat()
    scope_values = scope or TEST_SCOPE
    with closing(connect(client.app.state.db_path)) as con:
        with con:
            cursor = con.execute(
                """INSERT INTO users(
                    username, email, password_hash, role, is_active,
                    department_assignment, created_at
                ) VALUES (?, ?, ?, ?, 1, ?, ?)""",
                (username, email, "test-only-unusable-password-hash", role, department, now),
            )
            user_id = cursor.lastrowid
            con.execute(
                """INSERT INTO profiles(user_id, preferred_language, updated_at)
                   VALUES (?, 'en', ?)""",
                (user_id, now),
            )
            con.execute(
                """INSERT INTO sessions(
                    session_id, user_id, token_hash, created_at, expires_at
                ) VALUES (?, ?, ?, ?, ?)""",
                (
                    str(uuid.uuid4()),
                    user_id,
                    hashlib.sha256(token.encode()).hexdigest(),
                    int(datetime.now(timezone.utc).timestamp()),
                    int(datetime.now(timezone.utc).timestamp()) + 3600,
                ),
            )
            con.execute(
                """INSERT INTO user_authorization_scopes(
                    user_id, region_code, district_code, subdistrict_code,
                    locality_code, provisioning_roles, max_direct_staff
                ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    user_id,
                    scope_values.get("region_code"),
                    scope_values.get("district_code"),
                    scope_values.get("subdistrict_code"),
                    scope_values.get("locality_code"),
                    json.dumps(sorted(provisioning_roles)),
                    max_direct_staff,
                ),
            )
    return {"Authorization": f"Bearer {token}"}


def attach_test_case_scope(
    client,
    grievance_id: str,
    *,
    owner_user_id: int | None = None,
    scope: dict[str, str] | None = None,
) -> None:
    """Attach validated fixture scope without bypassing the HTTP checks under test."""
    values = scope or TEST_SCOPE
    now = datetime.now(timezone.utc).isoformat()
    with closing(connect(client.app.state.db_path)) as con:
        with con:
            con.execute(
                """INSERT INTO grievance_authorization(
                    grievance_id, owner_user_id, region_code, district_code,
                    subdistrict_code, locality_code, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(grievance_id) DO UPDATE SET
                    owner_user_id=excluded.owner_user_id,
                    region_code=excluded.region_code,
                    district_code=excluded.district_code,
                    subdistrict_code=excluded.subdistrict_code,
                    locality_code=excluded.locality_code,
                    updated_at=excluded.updated_at""",
                (
                    grievance_id,
                    owner_user_id,
                    values.get("region_code"),
                    values.get("district_code"),
                    values.get("subdistrict_code"),
                    values.get("locality_code"),
                    now,
                ),
            )
