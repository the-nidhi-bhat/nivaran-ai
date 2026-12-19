import hashlib
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from app.auth import ensure_auth_schema
from app.db import connect, init_db
from app.main import create_app


PASSWORD = "correct horse battery staple 42"
BOOTSTRAP_TOKEN = "test-bootstrap-secret-" + ("x" * 40)


def _create_geography_snapshot(path):
    with sqlite3.connect(path) as con:
        con.executescript(
            """
            CREATE TABLE regions (
                geo_id INTEGER PRIMARY KEY,
                official_code TEXT NOT NULL,
                iso_code TEXT NOT NULL,
                active INTEGER NOT NULL,
                name_en TEXT NOT NULL,
                name_local TEXT NOT NULL,
                region_type TEXT NOT NULL
            );
            CREATE TABLE districts (
                geo_id INTEGER PRIMARY KEY,
                district_code TEXT NOT NULL,
                region_ref INTEGER NOT NULL,
                active INTEGER NOT NULL,
                name_en TEXT NOT NULL,
                name_local TEXT NOT NULL
            );
            CREATE TABLE subdistricts (
                geo_id INTEGER PRIMARY KEY,
                subdistrict_code TEXT NOT NULL,
                district_ref INTEGER NOT NULL,
                active INTEGER NOT NULL,
                name_en TEXT NOT NULL,
                name_local TEXT NOT NULL
            );
            CREATE TABLE localities (
                geo_id INTEGER PRIMARY KEY,
                locality_code TEXT NOT NULL,
                district_ref INTEGER NOT NULL,
                subdistrict_ref INTEGER,
                active INTEGER NOT NULL,
                name_en TEXT NOT NULL,
                name_local TEXT NOT NULL,
                area_type TEXT NOT NULL
            );
            CREATE TABLE ulb_wards (
                ward_code TEXT PRIMARY KEY, locality_geo_id INTEGER NOT NULL, active INTEGER NOT NULL
            );
            CREATE TABLE pri_local_bodies (
                pri_code TEXT PRIMARY KEY, district_code TEXT NOT NULL, parent_pri_code TEXT,
                active INTEGER NOT NULL
            );
            CREATE TABLE gp_village_mappings (village_code TEXT NOT NULL, pri_code TEXT NOT NULL);
            CREATE TABLE pincode_mappings (
                pincode TEXT NOT NULL, entity_type TEXT NOT NULL, entity_code TEXT NOT NULL,
                active INTEGER NOT NULL
            );
            CREATE TABLE locality_district_mappings (
                locality_geo_id INTEGER NOT NULL, district_geo_id INTEGER NOT NULL,
                quarantined INTEGER NOT NULL, active INTEGER NOT NULL
            );
            CREATE TABLE geo_quarantine_registry (
                entity_type TEXT NOT NULL, entity_key TEXT NOT NULL, quarantined INTEGER NOT NULL,
                routing_eligible INTEGER NOT NULL
            );
            INSERT INTO regions VALUES
                (1, 'R001', 'R001', 1, 'Region One', 'Region One', 'TEST'),
                (2, 'R002', 'R002', 1, 'Region Two', 'Region Two', 'TEST');
            INSERT INTO districts VALUES
                (10, 'D001', 1, 1, 'District One', 'District One'),
                (20, 'D002', 2, 1, 'District Two', 'District Two');
            INSERT INTO subdistricts VALUES
                (100, 'S001', 10, 1, 'Subdistrict One', 'Subdistrict One'),
                (200, 'S002', 20, 1, 'Subdistrict Two', 'Subdistrict Two');
            INSERT INTO localities VALUES
                (1000, 'L001', 10, 100, 1, 'Locality One', 'Locality One', 'RURAL'),
                (2000, 'L002', 20, 200, 1, 'Locality Two', 'Locality Two', 'RURAL');
            """
        )


@pytest.fixture
def auth_client(tmp_path, monkeypatch):
    geography_path = tmp_path / "geography.sqlite3"
    _create_geography_snapshot(geography_path)
    monkeypatch.setenv("NATIONAL_DB_PATH", str(geography_path))
    monkeypatch.delenv("NIVARAN_AUTH_BOOTSTRAP_TOKEN", raising=False)
    app = create_app(str(tmp_path / "nivaran.sqlite3"))
    with TestClient(app) as client:
        yield client, app


def _register(client, username="citizen01", email="citizen@example.test", **extra):
    return client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "password": PASSWORD,
            **extra,
        },
    )


def _authorization(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_registration_login_profile_hash_and_duplicate_rejection(auth_client):
    client, app = auth_client
    registration = _register(
        client,
        preferred_language="mr",
        district_code="D001",
        subdistrict_code="S001",
        locality_code="L001",
    )
    assert registration.status_code == 201, registration.text
    assert registration.headers["cache-control"] == "no-store"
    assert "set-cookie" not in registration.headers
    body = registration.json()
    assert body["user"]["role"] == "citizen"
    assert body["user"]["role_metadata"]["dashboard"] == "citizen"
    assert body["user"]["role_metadata"]["operational_authorization_enforced"] is True
    assert body["user"]["profile"]["preferred_language"] == "mr"
    assert body["user"]["profile"]["district_code"] == "D001"

    with connect(app.state.db_path) as con:
        stored = con.execute(
            "SELECT password_hash FROM users WHERE username='citizen01'"
        ).fetchone()["password_hash"]
        session_hash = con.execute(
            "SELECT token_hash FROM sessions WHERE user_id=?",
            (body["user"]["user_id"],),
        ).fetchone()["token_hash"]
    assert stored.startswith("$argon2id$")
    assert stored != PASSWORD
    assert session_hash == hashlib.sha256(body["access_token"].encode()).hexdigest()
    assert session_hash != body["access_token"]

    duplicate = _register(client, username="CITIZEN01", email="other@example.test")
    assert duplicate.status_code == 409
    duplicate_email = _register(
        client,
        username="citizen02",
        email="CITIZEN@example.test",
    )
    assert duplicate_email.status_code == 409

    login = client.post(
        "/api/auth/login",
        json={"identifier": "CITIZEN01", "password": PASSWORD},
    )
    assert login.status_code == 200
    profile = client.get("/api/auth/me", headers=_authorization(login))
    assert profile.status_code == 200
    assert profile.json()["user"]["email"] == "citizen@example.test"
    assert profile.json()["user"]["profile"]["locality_code"] == "L001"
    cookie_only = client.get(
        "/api/auth/me",
        headers={"Cookie": f"access_token={login.json()['access_token']}"},
    )
    assert cookie_only.status_code == 401


def test_registration_rejects_role_escalation_and_bad_geography(auth_client):
    client, _ = auth_client
    role_escalation = _register(client, role="auditor")
    assert role_escalation.status_code == 422

    invalid_parent = _register(
        client,
        username="citizen02",
        email="citizen2@example.test",
        district_code="D001",
        subdistrict_code="S002",
    )
    assert invalid_parent.status_code == 422

    unknown_district = _register(
        client,
        username="citizen03",
        email="citizen3@example.test",
        district_code="D999",
    )
    assert unknown_district.status_code == 422


def test_invalid_login_rate_limit_and_expired_session(auth_client):
    client, app = auth_client
    registration = _register(client)
    assert registration.status_code == 201

    invalid = client.post(
        "/api/auth/login",
        json={"identifier": "citizen01", "password": "not-the-right-password"},
    )
    assert invalid.status_code == 401
    for _ in range(4):
        response = client.post(
            "/api/auth/login",
            json={"identifier": "citizen01", "password": "wrong password"},
        )
        assert response.status_code == 401
    limited = client.post(
        "/api/auth/login",
        json={"identifier": "citizen01", "password": PASSWORD},
    )
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0

    token = registration.json()["access_token"]
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    with sqlite3.connect(app.state.db_path) as con:
        con.execute(
            "UPDATE sessions SET expires_at=? WHERE token_hash=?",
            (int(time.time()) - 1, token_hash),
        )
    expired = client.get("/api/auth/me", headers=_authorization(registration))
    assert expired.status_code == 401


def test_logout_revokes_bearer_session_and_profile_can_be_updated(auth_client):
    client, _ = auth_client
    registration = _register(client)
    assert registration.status_code == 201
    headers = _authorization(registration)

    updated = client.patch(
        "/api/auth/me",
        headers=headers,
        json={
            "preferred_language": "hi",
            "district_code": "D001",
            "subdistrict_code": "S001",
            "locality_code": "L001",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["user"]["profile"]["preferred_language"] == "hi"

    logout = client.post("/api/auth/logout", headers=headers)
    assert logout.status_code == 204
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_bootstrap_and_staff_provisioning_require_explicit_authorization(auth_client, monkeypatch):
    client, app = auth_client
    payload = {
        "username": "firstadmin",
        "email": "admin@example.test",
        "password": PASSWORD,
        "district_code": "D001",
        "authorized_district_code": "D001",
        "delegated_roles": ["officer", "auditor"],
        "max_direct_staff": 3,
    }
    unavailable = client.post("/api/auth/bootstrap-admin", json=payload)
    assert unavailable.status_code == 503

    monkeypatch.setenv("NIVARAN_AUTH_BOOTSTRAP_TOKEN", BOOTSTRAP_TOKEN)
    missing = client.post("/api/auth/bootstrap-admin", json=payload)
    assert missing.status_code == 403
    body_secret = dict(payload, bootstrap_token=BOOTSTRAP_TOKEN)
    body_only = client.post("/api/auth/bootstrap-admin", json=body_secret)
    assert body_only.status_code == 422
    denied = client.post(
        "/api/auth/bootstrap-admin",
        json=payload,
        headers={"X-Auth-Bootstrap-Token": "wrong"},
    )
    assert denied.status_code == 403
    provisioned = client.post(
        "/api/auth/bootstrap-admin",
        json=payload,
        headers={"X-Auth-Bootstrap-Token": BOOTSTRAP_TOKEN},
    )
    assert provisioned.status_code == 201
    admin_headers = _authorization(provisioned)
    assert provisioned.json()["user"]["role"] == "regional_admin"
    assert provisioned.json()["user"]["role_metadata"]["permissions"] == [
        "dashboard.regional_admin",
        "case.read.assigned_jurisdiction",
        "case.manage.assigned_jurisdiction",
        "staff.provision.delegated",
        "audit.read.assigned_jurisdiction",
    ]

    duplicate_bootstrap = client.post(
        "/api/auth/bootstrap-admin",
        json=payload,
        headers={"X-Auth-Bootstrap-Token": BOOTSTRAP_TOKEN},
    )
    assert duplicate_bootstrap.status_code == 409

    citizen = _register(client)
    assert citizen.status_code == 201
    unauthorized = client.post(
        "/api/auth/staff",
        headers=_authorization(citizen),
        json={
            "username": "staff01",
            "email": "staff@example.test",
            "password": PASSWORD,
            "role": "auditor",
        },
    )
    assert unauthorized.status_code == 403

    with connect(app.state.db_path) as con:
        department_id = con.execute(
            "SELECT department_id FROM departments ORDER BY department_id LIMIT 1"
        ).fetchone()["department_id"]
    unresolved_assignment = client.post(
        "/api/auth/staff",
        headers=admin_headers,
        json={
            "username": "unresolvedstaff",
            "email": "unresolved@example.test",
            "password": PASSWORD,
            "role": "officer",
            "department_assignment": department_id,
            "district_code": "D001",
            "authorized_district_code": "D999",
        },
    )
    assert unresolved_assignment.status_code == 422

    staff = client.post(
        "/api/auth/staff",
        headers=admin_headers,
        json={
            "username": "officer01",
            "email": "officer@example.test",
            "password": PASSWORD,
            "role": "officer",
            "department_assignment": department_id,
            "district_code": "D001",
            "authorized_district_code": "D001",
        },
    )
    assert staff.status_code == 201, staff.text
    assert staff.json()["user"]["role"] == "officer"
    assert staff.json()["user"]["role_metadata"]["dashboard"] == "officer"
    assert "access_token" not in staff.json()
    staff_login = client.post(
        "/api/auth/login",
        json={"identifier": "officer01", "password": PASSWORD},
    )
    assert staff_login.status_code == 200
    assert client.get(
        "/api/auth/me", headers=_authorization(staff_login)
    ).json()["user"]["department_assignment"] == department_id

    auditor = client.post(
        "/api/auth/staff",
        headers=admin_headers,
        json={
            "username": "auditor01",
            "email": "auditor@example.test",
            "password": PASSWORD,
            "role": "auditor",
            "authorized_district_code": "D001",
        },
    )
    assert auditor.status_code == 201
    assert auditor.json()["user"]["role_metadata"]["dashboard"] == "auditor"
    assert "access_token" not in auditor.json()

    cross_jurisdiction = client.post(
        "/api/auth/staff",
        headers=admin_headers,
        json={
            "username": "outsideofficer",
            "email": "outside@example.test",
            "password": PASSWORD,
            "role": "officer",
            "department_assignment": department_id,
            "district_code": "D002",
            "authorized_district_code": "D002",
        },
    )
    assert cross_jurisdiction.status_code == 403

    overdelegated_admin = client.post(
        "/api/auth/staff",
        headers=admin_headers,
        json={
            "username": "overdelegated",
            "email": "overdelegated@example.test",
            "password": PASSWORD,
            "role": "regional_admin",
            "district_code": "D001",
            "authorized_district_code": "D001",
            "delegated_roles": ["officer", "regional_admin"],
            "max_direct_staff": 3,
        },
    )
    assert overdelegated_admin.status_code == 403

    final_allowed_staff = client.post(
        "/api/auth/staff",
        headers=admin_headers,
        json={
            "username": "auditor02",
            "email": "auditor2@example.test",
            "password": PASSWORD,
            "role": "auditor",
            "authorized_district_code": "D001",
        },
    )
    assert final_allowed_staff.status_code == 201, final_allowed_staff.text
    quota_exceeded = client.post(
        "/api/auth/staff",
        headers=admin_headers,
        json={
            "username": "auditor03",
            "email": "auditor3@example.test",
            "password": PASSWORD,
            "role": "auditor",
            "authorized_district_code": "D001",
        },
    )
    assert quota_exceeded.status_code == 403


def test_auth_migration_is_repeatable_and_preserves_existing_grievances(tmp_path):
    path = str(tmp_path / "existing.sqlite3")
    init_db(path)
    with connect(path, isolation_level=None) as con:
        con.execute(
            """INSERT INTO grievances(
                grievance_id, token_sha256, description_private, description_redacted,
                category_id, category_source, broad_location, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                "NIV-1234567890",
                "legacy-tracking-token-hash",
                "synthetic existing grievance",
                "synthetic existing grievance",
                "C028",
                "CITIZEN_SELECTED",
                "Bhokar",
                "DRAFT",
                "2026-01-01T00:00:00Z",
            ),
        )

    ensure_auth_schema(path)
    ensure_auth_schema(path)
    init_db(path)
    ensure_auth_schema(path)

    with connect(path) as con:
        assert con.execute(
            "SELECT COUNT(*) FROM auth_schema_migrations"
        ).fetchone()[0] == 1
        assert con.execute(
            "SELECT COUNT(*) FROM grievances WHERE grievance_id='NIV-1234567890'"
        ).fetchone()[0] == 1
        assert con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


def test_bootstrap_attempt_budget_applies_before_provisioning(auth_client, monkeypatch):
    client, _ = auth_client
    monkeypatch.setenv("NIVARAN_AUTH_BOOTSTRAP_TOKEN", BOOTSTRAP_TOKEN)
    payload = {"username": "firstadmin", "email": "admin@example.test", "password": PASSWORD,
               "district_code": "D001", "authorized_district_code": "D001"}
    for _ in range(5):
        assert client.post("/api/auth/bootstrap-admin", json=payload).status_code == 403
    limited = client.post("/api/auth/bootstrap-admin", json=payload,
                          headers={"X-Auth-Bootstrap-Token": BOOTSTRAP_TOKEN})
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0


def test_first_admin_provision_is_atomic(auth_client, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    client, app = auth_client
    monkeypatch.setenv("NIVARAN_AUTH_BOOTSTRAP_TOKEN", BOOTSTRAP_TOKEN)
    ready = Barrier(2)
    def provision(index):
        payload = {"username": f"demo-admin-{index}", "email": f"admin{index}@example.test",
                   "password": PASSWORD, "authorized_district_code": "D001"}
        ready.wait(timeout=5)
        return client.post("/api/auth/bootstrap-admin", json=payload,
                           headers={"X-Auth-Bootstrap-Token": BOOTSTRAP_TOKEN}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(provision, (1, 2))) == [201, 409]
    with sqlite3.connect(app.state.db_path) as db:
        assert db.execute("SELECT count(*) FROM users WHERE role='regional_admin'").fetchone()[0] == 1
