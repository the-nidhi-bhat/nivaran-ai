from contextlib import closing
import hashlib

import pytest
from fastapi.testclient import TestClient

from app.authorization import ensure_authorization_schema
from app.db import connect
from app.main import create_app
from backend.tests.auth_support import create_test_staff


BELAGAVI = {"region_code": "29", "district_code": "527"}
NANDED = {"region_code": "27", "district_code": "485"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("NIVARAN_LLM_PROVIDER", "none")
    with TestClient(create_app(str(tmp_path / "protected-review.sqlite3"))) as test_client:
        yield test_client


def register(client):
    response = client.post(
        "/api/auth/register",
        json={
            "username": "protected-review-citizen",
            "email": "protected-review-citizen@example.test",
            "password": "correct horse battery staple 42",
        },
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def staff_user_id(client, headers):
    token = headers["Authorization"].split(" ", 1)[1]
    with closing(connect(client.app.state.db_path)) as con:
        row = con.execute(
            """SELECT u.user_id FROM users u JOIN sessions s
               ON s.user_id=u.user_id WHERE s.token_hash=?""",
            (hashlib.sha256(token.encode()).hexdigest(),),
        ).fetchone()
    return row["user_id"]


def create_protected_case(client, citizen):
    with closing(connect(client.app.state.db_path)) as con:
        category = con.execute(
            """SELECT category_id, responsible_department_id, sensitive, identity_hiding
               FROM categories WHERE sensitive=1 OR identity_hiding=1
               ORDER BY category_id LIMIT 1"""
        ).fetchone()
    response = client.post(
        "/api/grievances",
        headers=citizen,
        json={
            "description": (
                "A protected report from secret.person@example.test; "
                "call 9876543210 for details."
            ),
            "category_id": category["category_id"],
            "broad_location": "Belagavi",
            "district_code": "527",
        },
    )
    assert response.status_code == 201, response.text
    case = response.json()
    confirmed = client.post(
        f"/api/grievances/{case['grievance_id']}/confirm",
        headers=citizen,
        json={},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "HUMAN_REVIEW"
    return case, dict(category)


def test_incident_endpoints_redact_protected_locality_in_raw_json(client):
    citizen = register(client)
    case, category = create_protected_case(client, citizen)
    admin = create_test_staff(
        client,
        role="regional_admin",
        scope=BELAGAVI,
        provisioning_roles=("officer", "auditor"),
    )
    auditor = create_test_staff(client, role="auditor", scope=BELAGAVI)
    incident_id = "INC-PROTECTED-LOCALITY"
    created = client.post(
        "/api/incident-groups",
        headers=admin,
        json={"incident_id": incident_id, "rationale": "Protected locality test"},
    )
    assert created.status_code == 201, created.text
    with closing(connect(client.app.state.db_path)) as con:
        with con:
            con.execute(
                "INSERT INTO incident_members(incident_id, grievance_id) VALUES (?, ?)",
                (incident_id, case["grievance_id"]),
            )

    for path in (
        f"/api/incident-groups/{incident_id}",
        f"/api/incident-members/{incident_id}",
    ):
        response = client.get(path, headers=auditor)
        assert response.status_code == 200, response.text
        member = response.json()["members"][0]
        expected_marker = (
            "[IDENTITY-PROTECTED]"
            if category["identity_hiding"]
            else "[PROTECTED]"
        )
        assert member["broad_location"] == expected_marker
        assert member["broad_location"] != "Belagavi"
        assert "Belagavi" not in response.text


def test_protected_search_result_and_filters_hide_location(client):
    citizen = register(client)
    case, _ = create_protected_case(client, citizen)
    auditor = create_test_staff(client, role="auditor", scope=BELAGAVI)
    endpoint = "/api/grievances/search"
    params = {"grievance_id": case["grievance_id"]}
    response = client.get(endpoint, headers=auditor, params=params)
    assert response.status_code == 200
    row, = response.json()["cases"]
    for field in ("broad_location", "district_code", "subdistrict_code", "locality_code"):
        assert row[field] is None
    for probe in ({"q": "Belagavi"}, {"district_code": BELAGAVI["district_code"]}):
        filtered = client.get(endpoint, headers=auditor, params={**params, **probe})
        assert filtered.status_code == 200
        assert filtered.json()["pagination"]["total"] == 0


def test_protected_review_requires_explicit_delegation_and_stays_human(client):
    citizen = register(client)
    case, category = create_protected_case(client, citizen)
    admin = create_test_staff(
        client,
        role="regional_admin",
        scope=BELAGAVI,
        provisioning_roles=("officer", "auditor"),
    )
    reviewer = create_test_staff(
        client,
        role="officer",
        department=category["responsible_department_id"],
        scope=BELAGAVI,
    )
    distant_reviewer = create_test_staff(
        client,
        role="officer",
        department=category["responsible_department_id"],
        scope=NANDED,
    )
    reviewer_id = staff_user_id(client, reviewer)
    distant_reviewer_id = staff_user_id(client, distant_reviewer)
    case_id = case["grievance_id"]

    before_review = client.get(
        f"/api/officer/grievances/{case_id}/review",
        headers=reviewer,
    )
    assert before_review.status_code == 403
    denied = client.post(
        f"/api/officer/grievances/{case_id}/review",
        headers=reviewer,
        json={
            "decision": "approve",
            "reviewer": "unprivileged",
            "reason": "Attempt protected review without delegated permission.",
        },
    )
    assert denied.status_code == 403
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            "SELECT status FROM grievances WHERE grievance_id=?",
            (case_id,),
        ).fetchone()["status"] == "HUMAN_REVIEW"

    admin_id = staff_user_id(client, admin)
    self_grant = client.post(
        f"/api/auth/staff/{admin_id}/review-delegations",
        headers=admin,
        json={"district_code": "527", "reason": "Attempt to self grant review."},
    )
    assert self_grant.status_code == 403
    out_of_scope = client.post(
        f"/api/auth/staff/{reviewer_id}/review-delegations",
        headers=admin,
        json={"district_code": "485", "reason": "Attempt out-of-scope delegation."},
    )
    assert out_of_scope.status_code == 403
    reviewer_scope_mismatch = client.post(
        f"/api/auth/staff/{distant_reviewer_id}/review-delegations",
        headers=admin,
        json={"district_code": "527", "reason": "Target reviewer is in Nanded."},
    )
    assert reviewer_scope_mismatch.status_code == 403

    delegation = client.post(
        f"/api/auth/staff/{reviewer_id}/review-delegations",
        headers=admin,
        json={"district_code": "527", "reason": "Delegate protected case review."},
    )
    assert delegation.status_code == 201, delegation.text
    reviewer_profile = client.get("/api/auth/me", headers=reviewer)
    assert reviewer_profile.status_code == 200
    assert "case.review.protected_jurisdiction" in reviewer_profile.json()["user"]["role_metadata"]["permissions"]
    assert reviewer_profile.json()["user"]["role_metadata"]["protected_review_jurisdictions"] == [
        {"district_code": BELAGAVI["district_code"]}
    ]
    context = client.get(
        f"/api/officer/grievances/{case_id}/review",
        headers=reviewer,
    )
    assert context.status_code == 200, context.text
    assert context.json()["auto_close_allowed"] is False
    assert context.json()["identity_hidden"] is bool(category["identity_hiding"])
    context_text = context.text
    assert "secret.person@example.test" not in context_text
    assert "9876543210" not in context_text
    assert "owner_user_id" not in context_text
    assert "protected-review-citizen@example.test" not in context_text
    workbench = client.get(
        f"/api/officer/grievances/{case_id}/workbench",
        headers=reviewer,
    )
    assert workbench.status_code == 200, workbench.text
    assert workbench.json()["ai_advisory"]["workflow_authority"] == "NONE"
    assert workbench.json()["case_memory"]["available"] is False
    assert "secret.person@example.test" not in workbench.text
    assert "9876543210" not in workbench.text
    assert "Belagavi" not in workbench.text

    reviewer_queue = client.get("/api/officer/queue", headers=reviewer)
    assert case_id in {item["grievance_id"] for item in reviewer_queue.json()["cases"]}
    assert "Belagavi" not in reviewer_queue.text
    approved = client.post(
        f"/api/officer/grievances/{case_id}/review",
        headers=reviewer,
        json={
            "decision": "approve",
            "reviewer": "forged-display-name-is-ignored",
            "reason": "Human reviewer approves appropriate handling.",
        },
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["human_review_preserved"] is True
    assert approved.json()["auto_close_allowed"] is False

    with closing(connect(client.app.state.db_path)) as con:
        order = con.execute(
            "SELECT work_order_id FROM work_orders WHERE grievance_id=?",
            (case_id,),
        ).fetchone()
    completion = client.post(
        f"/api/officer/work-orders/{order['work_order_id']}/complete",
        headers=reviewer,
        json={"completion_note": "A human assertion for protected case work."},
    )
    assert completion.status_code == 200, completion.text
    citizen_feedback = client.post(
        f"/api/grievances/{case_id}/feedback",
        headers=citizen,
        json={"fixed": True, "note": "The issue appears fixed."},
    )
    assert citizen_feedback.status_code == 200
    assert citizen_feedback.json()["auto_closed"] is False
    assert citizen_feedback.json()["status"] == "HUMAN_REVIEW"

    revoked = client.delete(
        f"/api/auth/staff/{reviewer_id}/review-delegations/{delegation.json()['delegation_id']}",
        headers=admin,
    )
    assert revoked.status_code == 204
    refreshed_profile = client.get("/api/auth/me", headers=reviewer)
    assert "case.review.protected_jurisdiction" not in refreshed_profile.json()["user"]["role_metadata"]["permissions"]
    denied_after_revoke = client.post(
        f"/api/officer/grievances/{case_id}/review",
        headers=reviewer,
        json={
            "decision": "reject",
            "reviewer": "delegation-revoked",
            "reason": "Revoked reviewer cannot change protected workflow.",
        },
    )
    assert denied_after_revoke.status_code == 403
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            "SELECT status FROM grievances WHERE grievance_id=?",
            (case_id,),
        ).fetchone()["status"] == "HUMAN_REVIEW"


def test_auditors_and_out_of_scope_administrators_cannot_delegate_or_mutate(client):
    citizen = register(client)
    case, category = create_protected_case(client, citizen)
    auditor = create_test_staff(
        client,
        role="auditor",
        scope=BELAGAVI,
    )
    reviewer = create_test_staff(
        client,
        role="officer",
        department=category["responsible_department_id"],
        scope=BELAGAVI,
    )
    reviewer_id = staff_user_id(client, reviewer)
    assert client.post(
        f"/api/auth/staff/{reviewer_id}/review-delegations",
        headers=auditor,
        json={"district_code": "527", "reason": "Auditor must not grant permissions."},
    ).status_code == 403
    assert client.post(
        f"/api/officer/grievances/{case['grievance_id']}/review",
        headers=auditor,
        json={
            "decision": "approve",
            "reviewer": "auditor",
            "reason": "Auditors remain read-only.",
        },
    ).status_code == 403
    assert client.get(
        f"/api/officer/grievances/{case['grievance_id']}/review",
        headers=auditor,
    ).status_code == 403

    out_of_area_admin = create_test_staff(
        client,
        role="regional_admin",
        scope=NANDED,
        provisioning_roles=("officer",),
    )
    assert client.post(
        f"/api/auth/staff/{reviewer_id}/review-delegations",
        headers=out_of_area_admin,
        json={"district_code": "527", "reason": "No authority over Belagavi."},
    ).status_code == 403


def test_authorization_v1_migrates_additively_and_repeatably(client):
    with closing(connect(client.app.state.db_path)) as con:
        grievance_count = con.execute("SELECT COUNT(*) FROM grievances").fetchone()[0]
        con.execute("DROP TABLE protected_review_delegations")
        con.execute(
            "DELETE FROM authorization_schema_migrations WHERE version=2"
        )
        con.commit()
    ensure_authorization_schema(client.app.state.db_path)
    ensure_authorization_schema(client.app.state.db_path)
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            """SELECT MAX(version) FROM authorization_schema_migrations"""
        ).fetchone()[0] == 2
        assert con.execute(
            """SELECT name FROM sqlite_master
               WHERE type='table' AND name='protected_review_delegations'"""
        ).fetchone()
        assert con.execute("SELECT COUNT(*) FROM grievances").fetchone()[0] == grievance_count
