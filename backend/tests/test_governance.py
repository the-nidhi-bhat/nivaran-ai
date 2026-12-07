from contextlib import closing
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.db import connect
from app.governance import ensure_governance_schema
from app.main import create_app
from backend.tests.auth_support import create_test_staff


BELAGAVI_DISTRICT = {"region_code": "29", "district_code": "527"}
BELAGAVI_CITY = {
    **BELAGAVI_DISTRICT,
    "locality_code": "ULB:251824",
}
GOKAK = {
    **BELAGAVI_DISTRICT,
    "subdistrict_code": "5436",
    "locality_code": "VILLAGE:597533",
}
NANDED = {"region_code": "27", "district_code": "485"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    monkeypatch.setenv("NIVARAN_LLM_PROVIDER", "none")
    with TestClient(create_app(str(tmp_path / "governance.sqlite3"))) as test_client:
        yield test_client


def register(client, username):
    response = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": f"{username}@example.test",
            "password": "correct horse battery staple 42",
        },
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_case(client, citizen, *, location, category="C003"):
    response = client.post(
        "/api/grievances",
        headers=citizen,
        json={
            "description": "Synthetic governance test report for service delivery.",
            "category_id": category,
            "broad_location": "Synthetic test location",
            **location,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def confirm_case(client, citizen, draft):
    response = client.post(
        f"/api/grievances/{draft['grievance_id']}/confirm",
        headers=citizen,
        json={"citizen_token": draft["citizen_token"]},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_admin_incident_metrics_and_auditor_audit_are_jurisdiction_scoped(client):
    citizen = register(client, "governance-scope-citizen")
    city_case = create_case(client, citizen, location=BELAGAVI_CITY)
    gokak_case = create_case(client, citizen, location=GOKAK)
    protected_case = create_case(
        client, citizen, location=BELAGAVI_CITY, category="C017"
    )
    confirm_case(client, citizen, city_case)
    confirm_case(client, citizen, gokak_case)
    confirm_case(client, citizen, protected_case)

    with closing(connect(client.app.state.db_path)) as con:
        with con:
            for grievance_id, incident_id in (
                (city_case["grievance_id"], "CITY-INCIDENT"),
                (gokak_case["grievance_id"], "GOKAK-INCIDENT"),
            ):
                con.execute(
                    "INSERT INTO incident_groups(incident_id,status,rationale,created_at) VALUES(?,?,?,?)",
                    (
                        incident_id,
                        "OPEN",
                        "Synthetic incident rationale.",
                        datetime.now().astimezone().isoformat(),
                    ),
                )
                con.execute(
                    "INSERT INTO incident_members(incident_id,grievance_id) VALUES(?,?)",
                    (incident_id, grievance_id),
                )

    city_admin = create_test_staff(
        client, role="regional_admin", scope=BELAGAVI_CITY
    )
    district_admin = create_test_staff(
        client, role="regional_admin", scope=BELAGAVI_DISTRICT
    )
    nanded_admin = create_test_staff(client, role="regional_admin", scope=NANDED)
    auditor = create_test_staff(client, role="auditor", scope=BELAGAVI_CITY)

    city_dashboard = client.get("/api/admin/dashboard", headers=city_admin)
    assert city_dashboard.status_code == 200
    assert city_dashboard.json()["open_incident_count"] == 1
    assert city_dashboard.json()["case_count"] == 1
    assert client.get(
        "/api/admin/dashboard", headers=district_admin
    ).json()["open_incident_count"] == 2
    assert client.get(
        "/api/admin/dashboard", headers=nanded_admin
    ).json()["open_incident_count"] == 0
    incidents = client.get("/api/admin/incidents", headers=city_admin)
    assert incidents.status_code == 200
    assert [row["incident_id"] for row in incidents.json()["incidents"]] == [
        "CITY-INCIDENT"
    ]
    assert client.get("/api/admin/sla-alerts", headers=city_admin).status_code == 200
    health = client.get("/api/admin/health", headers=city_admin)
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    assert health.json()["system_paths_or_credentials_exposed"] is False
    admin_cases = client.get("/api/admin/grievances", headers=city_admin)
    assert admin_cases.status_code == 200
    assert {
        row["grievance_id"] for row in admin_cases.json()["grievances"]
    } == {city_case["grievance_id"]}

    audit = client.get(
        "/api/auditor/audit",
        headers=auditor,
        params={"grievance_id": protected_case["grievance_id"]},
    )
    assert audit.status_code == 200, audit.text
    assert audit.json()["events"]
    auditor_dashboard = client.get("/api/auditor/dashboard", headers=auditor)
    assert auditor_dashboard.status_code == 200
    assert auditor_dashboard.json()["case_count"] == 2
    assert client.get("/api/admin/health", headers=auditor).status_code == 200
    first_page = client.get(
        "/api/auditor/audit",
        headers=auditor,
        params={"grievance_id": protected_case["grievance_id"], "limit": 1},
    )
    assert len(first_page.json()["events"]) == 1
    assert first_page.json()["pagination"]["total"] >= 1
    assert all(
        event["reason"] == "[REDACTED_PROTECTED_AUDIT_REASON]"
        for event in audit.json()["events"]
    )
    assert client.get("/api/admin/dashboard", headers=auditor).status_code == 403
    assert client.post(
        "/api/admin/categories/C003/policy-versions",
        headers=auditor,
        json={
            "district_code": "527",
            "sla_days": 3,
            "reason": "Auditor mutation must remain forbidden.",
        },
    ).status_code == 403


def test_officer_audit_redacts_protected_actor_and_reason_in_raw_response(client):
    citizen = register(client, "governance-raw-audit-citizen")
    ordinary_case = create_case(client, citizen, location=BELAGAVI_CITY)
    protected_case = create_case(
        client, citizen, location=BELAGAVI_CITY, category="C017"
    )
    confirm_case(client, citizen, ordinary_case)
    confirm_case(client, citizen, protected_case)

    with closing(connect(client.app.state.db_path)) as con:
        with con:
            for event_id, grievance_id, actor, reason in (
                (
                    "ordinary-audit-event",
                    ordinary_case["grievance_id"],
                    "USER:987654",
                    "Ordinary audit reason remains visible.",
                ),
                (
                    "protected-audit-event",
                    protected_case["grievance_id"],
                    "USER:987655",
                    "Protected caller-supplied reason must not leak.",
                ),
            ):
                con.execute(
                    """INSERT INTO audit_events
                       (event_id, grievance_id, actor, action, rule_code, reason, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        event_id,
                        grievance_id,
                        actor,
                        "review",
                        "TEST",
                        reason,
                        datetime.now().astimezone().isoformat(),
                    ),
                )

    auditor = create_test_staff(client, role="auditor", scope=BELAGAVI_CITY)
    response = client.get("/api/officer/audit", headers=auditor)
    assert response.status_code == 200, response.text
    events = {event["event_id"]: event for event in response.json()}

    assert events["ordinary-audit-event"]["actor"] == "USER:987654"
    assert (
        events["ordinary-audit-event"]["reason"]
        == "Ordinary audit reason remains visible."
    )
    assert (
        events["protected-audit-event"]["actor"]
        == "[REDACTED_PROTECTED_AUDIT_ACTOR]"
    )
    assert (
        events["protected-audit-event"]["reason"]
        == "[REDACTED_PROTECTED_AUDIT_REASON]"
    )
    assert "987655" not in response.text
    assert "Protected caller-supplied reason must not leak." not in response.text


def test_department_service_areas_bound_officer_access_and_deactivation(client):
    admin = create_test_staff(
        client,
        role="regional_admin",
        scope=BELAGAVI_DISTRICT,
        provisioning_roles=("officer", "regional_admin", "auditor"),
    )
    with closing(connect(client.app.state.db_path)) as con:
        department_id = con.execute(
            "SELECT responsible_department_id FROM categories WHERE category_id='C003'"
        ).fetchone()["responsible_department_id"]

    area = client.post(
        f"/api/admin/departments/{department_id}/service-areas",
        headers=admin,
        json={
            **BELAGAVI_CITY,
            "reason": "Set the validated city service boundary.",
        },
    )
    assert area.status_code == 201, area.text
    missing_department = client.post(
        "/api/auth/staff",
        headers=admin,
        json={
            "username": "governance-missing-department",
            "email": "governance-missing-department@example.test",
            "password": "correct horse battery staple 42",
            "role": "officer",
            "authorized_region_code": "29",
            "authorized_district_code": "527",
        },
    )
    assert missing_department.status_code == 422
    department_list = client.get("/api/admin/departments", headers=admin)
    assert department_list.status_code == 200
    assert department_id in {
        row["department_id"] for row in department_list.json()["departments"]
    }

    provisioned = client.post(
        "/api/auth/staff",
        headers=admin,
        json={
            "username": "governance-city-officer",
            "email": "governance-city-officer@example.test",
            "password": "correct horse battery staple 42",
            "role": "officer",
            "department_assignment": department_id,
            "authorized_region_code": "29",
            "authorized_district_code": "527",
        },
    )
    assert provisioned.status_code == 201, provisioned.text
    managed_staff = client.get("/api/admin/staff", headers=admin)
    assert managed_staff.status_code == 200
    assert any(
        row["username"] == "governance-city-officer"
        for row in managed_staff.json()["staff"]
    )
    outside_area = client.post(
        "/api/auth/staff",
        headers=admin,
        json={
            "username": "governance-gokak-officer",
            "email": "governance-gokak-officer@example.test",
            "password": "correct horse battery staple 42",
            "role": "officer",
            "department_assignment": department_id,
            "authorized_region_code": "29",
            "authorized_district_code": "527",
            "authorized_subdistrict_code": "5436",
        },
    )
    assert outside_area.status_code == 403

    citizen = register(client, "governance-officer-citizen")
    city_case = create_case(client, citizen, location=BELAGAVI_CITY)
    gokak_case = create_case(client, citizen, location=GOKAK)
    confirm_case(client, citizen, city_case)
    confirm_case(client, citizen, gokak_case)
    login = client.post(
        "/api/auth/login",
        json={
            "identifier": "governance-city-officer",
            "password": "correct horse battery staple 42",
        },
    )
    assert login.status_code == 200, login.text
    officer = {"Authorization": f"Bearer {login.json()['access_token']}"}
    queue = client.get("/api/officer/queue", headers=officer)
    assert queue.status_code == 200
    assert {row["grievance_id"] for row in queue.json()["cases"]} == {
        city_case["grievance_id"]
    }
    revoked_area = client.delete(
        f"/api/admin/departments/{department_id}/service-areas/{area.json()['area_id']}",
        headers=admin,
    )
    assert revoked_area.status_code == 200, revoked_area.text
    assert client.get(
        "/api/officer/queue", headers=officer
    ).json()["pagination"]["total"] == 0

    with closing(connect(client.app.state.db_path)) as con:
        officer_id = con.execute(
            "SELECT user_id FROM users WHERE username='governance-city-officer'"
        ).fetchone()["user_id"]
    deactivated = client.patch(
        f"/api/admin/staff/{officer_id}",
        headers=admin,
        json={
            "is_active": False,
            "reason": "Deactivate the test officer account.",
        },
    )
    assert deactivated.status_code == 200, deactivated.text
    assert client.get("/api/auth/me", headers=officer).status_code == 401
    assert client.get("/api/officer/queue", headers=officer).status_code == 401

    delegated_admin = client.post(
        "/api/auth/staff",
        headers=admin,
        json={
            "username": "governance-delegated-admin",
            "email": "governance-delegated-admin@example.test",
            "password": "correct horse battery staple 42",
            "role": "regional_admin",
            "authorized_region_code": "29",
            "authorized_district_code": "527",
            "authorized_subdistrict_code": "5436",
            "delegated_roles": ["officer"],
            "max_direct_staff": 1,
        },
    )
    assert delegated_admin.status_code == 201, delegated_admin.text
    child_login = client.post(
        "/api/auth/login",
        json={
            "identifier": "governance-delegated-admin",
            "password": "correct horse battery staple 42",
        },
    )
    assert child_login.status_code == 200, child_login.text
    child_headers = {"Authorization": f"Bearer {child_login.json()['access_token']}"}
    with closing(connect(client.app.state.db_path)) as con:
        second_department = con.execute(
            "SELECT department_id FROM departments WHERE department_id != ? LIMIT 1",
            (department_id,),
        ).fetchone()["department_id"]
    delegated_officer = client.post(
        "/api/auth/staff",
        headers=child_headers,
        json={
            "username": "governance-descendant-officer",
            "email": "governance-descendant-officer@example.test",
            "password": "correct horse battery staple 42",
            "role": "officer",
            "department_assignment": second_department,
            "authorized_region_code": "29",
            "authorized_district_code": "527",
            "authorized_subdistrict_code": "5436",
        },
    )
    assert delegated_officer.status_code == 201, delegated_officer.text
    descendant_login = client.post(
        "/api/auth/login",
        json={
            "identifier": "governance-descendant-officer",
            "password": "correct horse battery staple 42",
        },
    )
    assert descendant_login.status_code == 200, descendant_login.text
    descendant_headers = {
        "Authorization": f"Bearer {descendant_login.json()['access_token']}"
    }
    with closing(connect(client.app.state.db_path)) as con:
        delegated_admin_id = con.execute(
            "SELECT user_id FROM users WHERE username='governance-delegated-admin'"
        ).fetchone()["user_id"]
        descendant_id = con.execute(
            "SELECT user_id FROM users WHERE username='governance-descendant-officer'"
        ).fetchone()["user_id"]
    deactivated_admin = client.patch(
        f"/api/admin/staff/{delegated_admin_id}",
        headers=admin,
        json={
            "is_active": False,
            "reason": "Revoke the delegated administrator subtree.",
        },
    )
    assert deactivated_admin.status_code == 200, deactivated_admin.text
    assert deactivated_admin.json()["staff"]["is_active"] is False
    assert client.get("/api/auth/me", headers=child_headers).status_code == 401
    assert client.get("/api/auth/me", headers=descendant_headers).status_code == 401
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            "SELECT is_active FROM users WHERE user_id=?", (descendant_id,)
        ).fetchone()["is_active"] == 0


def test_governance_schema_migration_is_repeatable_and_additive(client):
    citizen = register(client, "governance-migration-citizen")
    draft = create_case(client, citizen, location=BELAGAVI_CITY)
    path = client.app.state.db_path
    ensure_governance_schema(path)
    ensure_governance_schema(path)
    with closing(connect(path)) as con:
        assert con.execute(
            "SELECT COUNT(*) FROM grievances WHERE grievance_id=?",
            (draft["grievance_id"],),
        ).fetchone()[0] == 1
        assert con.execute(
            "SELECT COUNT(*) FROM governance_schema_migrations WHERE version=1"
        ).fetchone()[0] == 1


def test_scoped_policy_versions_apply_to_future_citizen_and_agent_confirmations(client):
    admin = create_test_staff(
        client, role="regional_admin", scope=BELAGAVI_DISTRICT
    )
    citizen = register(client, "governance-policy-citizen")
    first_draft = create_case(client, citizen, location=BELAGAVI_CITY)
    policy_one = client.post(
        "/api/admin/categories/C003/policy-versions",
        headers=admin,
        json={
            "district_code": "527",
            "sla_days": 2,
            "default_priority": "LOW",
            "policy_note": "District policy version one.",
            "reason": "Apply the initial scoped service-level policy.",
        },
    )
    assert policy_one.status_code == 201, policy_one.text
    category_policies = client.get("/api/admin/categories", headers=admin)
    assert category_policies.status_code == 200
    assert any(
        row["policy_version_id"] == policy_one.json()["policy_version_id"]
        for row in category_policies.json()["jurisdiction_overrides"]
    )
    first_confirmation = confirm_case(client, citizen, first_draft)
    assert first_confirmation["policy_version_id"] == policy_one.json()["policy_version_id"]
    assert first_confirmation["sla_days"] == 2
    first_due_at = first_confirmation["due_at"]

    policy_two = client.post(
        "/api/admin/categories/C003/policy-versions",
        headers=admin,
        json={
            "district_code": "527",
            "sla_days": 4,
            "reason": "Increase the future case response time.",
        },
    )
    assert policy_two.status_code == 201, policy_two.text
    second_draft = create_case(client, citizen, location=BELAGAVI_CITY)
    agent_confirmation = client.post(
        "/api/agent/run",
        headers=citizen,
        json={
            "action": "confirm_complaint",
            "payload": {
                "grievance_id": second_draft["grievance_id"],
                "citizen_token": second_draft["citizen_token"],
            },
        },
    )
    assert agent_confirmation.status_code == 200, agent_confirmation.text
    assert agent_confirmation.json()["policy_version_id"] == policy_two.json()["policy_version_id"]
    assert agent_confirmation.json()["sla_days"] == 4

    with closing(connect(client.app.state.db_path)) as con:
        first_snapshot = con.execute(
            "SELECT * FROM grievance_policy_snapshots WHERE grievance_id=?",
            (first_draft["grievance_id"],),
        ).fetchone()
        second_snapshot = con.execute(
            "SELECT * FROM grievance_policy_snapshots WHERE grievance_id=?",
            (second_draft["grievance_id"],),
        ).fetchone()
        baseline = con.execute(
            """SELECT sensitive, identity_hiding, auto_resolution_allowed
               FROM categories WHERE category_id='C003'"""
        ).fetchone()
        governance_events = con.execute(
            "SELECT COUNT(*) FROM governance_audit_events"
        ).fetchone()[0]
    assert first_snapshot["policy_version_id"] == policy_one.json()["policy_version_id"]
    assert first_snapshot["sla_days"] == 2
    assert second_snapshot["policy_version_id"] == policy_two.json()["policy_version_id"]
    assert second_snapshot["sla_days"] == 4
    assert first_confirmation["due_at"] == first_due_at
    assert tuple(baseline) == (
        policy_one.json()["sensitive"],
        policy_one.json()["identity_hiding"],
        policy_one.json()["auto_resolution_allowed"],
    )
    assert governance_events == 2
