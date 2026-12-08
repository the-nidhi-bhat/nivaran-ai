from contextlib import closing
import hashlib

import pytest
from fastapi.testclient import TestClient

from app.db import connect
from app.main import create_app
from backend.tests.auth_support import create_test_staff


BELAGAVI = {"region_code": "29", "district_code": "527"}
BELAGAVI_CITY = {
    **BELAGAVI,
    "locality_code": "ULB:251824",
}
GOKAK_LOCATION = {
    "district_code": "527",
    "subdistrict_code": "5436",
    "locality_code": "VILLAGE:597533",
}
CITY_LOCATION = {"district_code": "527", "locality_code": "ULB:251824"}
NANDED = {"region_code": "27", "district_code": "485"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    monkeypatch.setenv("NIVARAN_LLM_PROVIDER", "none")
    with TestClient(create_app(str(tmp_path / "officer-operations.sqlite3"))) as test_client:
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


def create_case(client, citizen, *, location=CITY_LOCATION):
    response = client.post(
        "/api/grievances",
        headers=citizen,
        json={
            "description": "Broken streetlight reported by person@example.test; call 9876543210.",
            "category_id": "C003",
            "broad_location": "Test locality",
            **location,
        },
    )
    assert response.status_code == 201, response.text
    draft = response.json()
    confirmed = client.post(
        f"/api/grievances/{draft['grievance_id']}/confirm",
        headers=citizen,
        json={"citizen_token": draft["citizen_token"]},
    )
    assert confirmed.status_code == 200, confirmed.text
    return draft


def user_id(client, headers):
    token = headers["Authorization"].split(" ", 1)[1]
    with closing(connect(client.app.state.db_path)) as con:
        row = con.execute(
            """SELECT u.user_id FROM users u JOIN sessions s ON s.user_id=u.user_id
               WHERE s.token_hash=?""",
            (hashlib.sha256(token.encode()).hexdigest(),),
        ).fetchone()
    return row["user_id"]


def test_scoped_queue_dashboard_and_workbench_advisory(client):
    belagavi_citizen = register(client, "ops-belagavi-citizen")
    gokak_citizen = register(client, "ops-gokak-citizen")
    belagavi_case = create_case(client, belagavi_citizen)
    gokak_case = create_case(client, gokak_citizen, location=GOKAK_LOCATION)
    belagavi_admin = create_test_staff(client, role="regional_admin", scope=BELAGAVI_CITY)
    gokak_admin = create_test_staff(client, role="regional_admin", scope={
        **BELAGAVI, "subdistrict_code": "5436",
    })
    nanded_admin = create_test_staff(client, role="regional_admin", scope=NANDED)

    belagavi_queue = client.get("/api/officer/queue?page=1&limit=1", headers=belagavi_admin)
    assert belagavi_queue.status_code == 200
    assert belagavi_queue.json()["pagination"] == {"page": 1, "limit": 1, "total": 1}
    assert belagavi_queue.json()["cases"][0]["grievance_id"] == belagavi_case["grievance_id"]
    assert client.get("/api/officer/queue?search=9876543210", headers=belagavi_admin).json()["pagination"]["total"] == 0
    assert client.get("/api/officer/queue?status=UNKNOWN", headers=belagavi_admin).status_code == 422
    assert client.get("/api/officer/queue", headers=gokak_admin).json()["pagination"]["total"] == 1
    assert client.get("/api/officer/queue", headers=nanded_admin).json()["pagination"]["total"] == 0

    dashboard = client.get("/api/officer/dashboard", headers=belagavi_admin)
    assert dashboard.status_code == 200
    assert dashboard.json()["case_count"] == 1
    workbench = client.get(
        f"/api/officer/grievances/{belagavi_case['grievance_id']}/workbench",
        headers=belagavi_admin,
    )
    assert workbench.status_code == 200, workbench.text
    body = workbench.json()
    assert body["ai_advisory"]["workflow_authority"] == "NONE"
    assert body["policy"]["human_review_required"] is False
    assert body["case_memory"]["retrieval_mode"] in (
        "LEXICAL_BASELINE_NOT_VECTOR_RAG",
        "SEMANTIC_RAG",
    )
    assert body["case_memory"]["ranking_method"] in ("bm25", "reciprocal_rank_fusion")
    assert "9876543210" not in workbench.text
    assert "person@example.test" not in workbench.text
    assert client.get(
        f"/api/officer/grievances/{gokak_case['grievance_id']}/workbench",
        headers=belagavi_admin,
    ).status_code == 403


def test_assignment_completion_evidence_and_corrective_action_are_persisted(client):
    citizen = register(client, "ops-workorder-citizen")
    case = create_case(client, citizen)
    with closing(connect(client.app.state.db_path)) as con:
        department = con.execute(
            "SELECT responsible_department_id FROM categories WHERE category_id='C003'"
        ).fetchone()["responsible_department_id"]
        second_department = con.execute(
            "SELECT department_id FROM departments WHERE department_id != ? LIMIT 1",
            (department,),
        ).fetchone()["department_id"]
        order = con.execute(
            "SELECT work_order_id FROM work_orders WHERE grievance_id=?",
            (case["grievance_id"],),
        ).fetchone()
    admin = create_test_staff(client, role="regional_admin", scope=BELAGAVI)
    officer = create_test_staff(
        client, role="officer", scope=BELAGAVI, department=department,
    )
    peer = create_test_staff(
        client, role="officer", scope=BELAGAVI, department=department,
    )
    transfer_officer = create_test_staff(
        client, role="officer", scope=BELAGAVI, department=second_department,
    )
    assigned = client.post(
        f"/api/admin/grievances/{case['grievance_id']}/assignment",
        headers=admin,
        json={"assignee_user_id": user_id(client, officer), "reason": "Assign the case to the authorized local officer."},
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["department_id"] == department
    assert client.post(
        f"/api/officer/work-orders/{order['work_order_id']}/claim",
        headers=peer,
    ).status_code == 409
    evidence = client.post(
        f"/api/officer/work-orders/{order['work_order_id']}/evidence",
        headers=officer,
        json={
            "idempotency_key": "site-visit-20261205",
            "evidence_type": "text",
            "caption": "Site checked; fixture replacement is required.",
        },
    )
    assert evidence.status_code == 201, evidence.text
    retry = client.post(
        f"/api/officer/work-orders/{order['work_order_id']}/evidence",
        headers=officer,
        json={
            "idempotency_key": "site-visit-20261205",
            "evidence_type": "text",
            "caption": "Site checked; fixture replacement is required.",
        },
    )
    assert retry.status_code == 200
    transferred = client.post(
        f"/api/admin/grievances/{case['grievance_id']}/assignment",
        headers=admin,
        json={
            "assignee_user_id": user_id(client, transfer_officer),
            "department_id": second_department,
            "reason": "Transfer this open case to the authorized receiving department.",
        },
    )
    assert transferred.status_code == 200, transferred.text
    assert transferred.json()["department_id"] == second_department
    assert client.get("/api/officer/queue", headers=officer).json()["pagination"]["total"] == 0
    denied = client.post(
        f"/api/officer/work-orders/{order['work_order_id']}/complete",
        headers=peer,
        json={"completion_note": "Peer cannot complete another officer's assignment."},
    )
    assert denied.status_code == 403
    completed = client.post(
        f"/api/officer/work-orders/{order['work_order_id']}/complete",
        headers=transfer_officer,
        json={"completion_note": "Fixture repair work asserted complete on site."},
    )
    assert completed.status_code == 200, completed.text
    partial = client.post(
        f"/api/grievances/{case['grievance_id']}/feedback",
        headers=citizen,
        json={"resolution": "partial", "note": "The light is working intermittently."},
    )
    assert partial.status_code == 200, partial.text
    corrective = client.post(
        f"/api/officer/grievances/{case['grievance_id']}/corrective-actions",
        headers=transfer_officer,
        json={
            "idempotency_key": "replace-streetlight",
            "action": "Replace the damaged streetlight fixture and test illumination.",
        },
    )
    assert corrective.status_code == 201, corrective.text
    assert corrective.json()["corrective_action"]["status"] == "OPEN"
    corrective_order_id = corrective.json()["corrective_action"]["work_order_id"]
    corrective_complete = client.post(
        f"/api/officer/work-orders/{corrective_order_id}/complete",
        headers=transfer_officer,
        json={"completion_note": "Corrective fixture replacement asserted complete."},
    )
    assert corrective_complete.status_code == 200, corrective_complete.text
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            "SELECT COUNT(*) FROM work_order_assignment_history WHERE grievance_id=?",
            (case["grievance_id"],),
        ).fetchone()[0] == 2
        assert con.execute(
            "SELECT COUNT(*) FROM work_order_evidence WHERE work_order_id=?",
            (order["work_order_id"],),
        ).fetchone()[0] == 1
        assert con.execute(
            "SELECT status FROM grievances WHERE grievance_id=?",
            (case["grievance_id"],),
        ).fetchone()["status"] == "AWAITING_CITIZEN"
        assert con.execute(
            "SELECT status FROM corrective_actions WHERE corrective_action_id=?",
            (corrective.json()["corrective_action"]["corrective_action_id"],),
        ).fetchone()["status"] == "COMPLETED"
    notifications = client.get(
        "/api/notifications?channel=citizen_portal",
        headers=transfer_officer,
    )
    assert notifications.status_code == 200
    assert notifications.json()["notifications"] == []
    citizen_updates = client.get("/api/notifications?channel=citizen_portal", headers=citizen)
    notification_id = citizen_updates.json()["notifications"][0]["notification_id"]
    ack = client.post(
        f"/api/officer/notifications/{notification_id}/acknowledge",
        headers=transfer_officer,
        json={"note": "The operational update was reviewed."},
    )
    assert ack.status_code == 403, ack.text


def test_incident_status_update_preserves_individual_grievance_workflows(client):
    citizen = register(client, "ops-incident-citizen")
    first = create_case(client, citizen)
    second = create_case(client, citizen)
    admin = create_test_staff(client, role="regional_admin", scope=BELAGAVI)
    approved = client.post(
        "/api/incident-groups/approve",
        headers=admin,
        json={
            "category_id": "C003",
            "broad_location": "Test locality",
            "grievance_ids": [first["grievance_id"], second["grievance_id"]],
            "rationale": "Coordinate two independently filed reports.",
        },
    )
    assert approved.status_code == 201, approved.text
    updated = client.post(
        f"/api/incident-groups/{approved.json()['incident_id']}/status",
        headers=admin,
        json={"status": "DISMISSED", "reason": "Human review found no shared incident."},
    )
    assert updated.status_code == 200, updated.text
    assert set(updated.json()["grievance_ids_preserved"]) == {
        first["grievance_id"], second["grievance_id"],
    }
    with closing(connect(client.app.state.db_path)) as con:
        statuses = {
            row["grievance_id"]: row["status"]
            for row in con.execute(
                "SELECT grievance_id, status FROM grievances WHERE grievance_id IN (?, ?)",
                (first["grievance_id"], second["grievance_id"]),
            )
        }
        assert con.execute(
            "SELECT status FROM incident_groups WHERE incident_id=?",
            (approved.json()["incident_id"],),
        ).fetchone()["status"] == "DISMISSED"
    assert statuses == {
        first["grievance_id"]: "ASSIGNED",
        second["grievance_id"]: "ASSIGNED",
    }


def test_auditor_and_out_of_scope_staff_cannot_use_mutation_routes(client):
    citizen = register(client, "ops-readonly-citizen")
    case = create_case(client, citizen)
    with closing(connect(client.app.state.db_path)) as con:
        department = con.execute(
            "SELECT responsible_department_id FROM categories WHERE category_id='C003'"
        ).fetchone()["responsible_department_id"]
    auditor = create_test_staff(client, role="auditor", scope=BELAGAVI)
    other_officer = create_test_staff(
        client, role="officer", scope=NANDED, department=department,
    )
    with closing(connect(client.app.state.db_path)) as con:
        order_id = con.execute(
            "SELECT work_order_id FROM work_orders WHERE grievance_id=?",
            (case["grievance_id"],),
        ).fetchone()["work_order_id"]
    updates = client.get("/api/notifications", headers=citizen).json()["notifications"]
    assert updates
    for prefix in ("/api/notifications", "/api/officer/notifications"):
        response = client.post(f"{prefix}/{updates[0]['notification_id']}/acknowledge",
                               headers=auditor, json={})
        assert response.status_code == 403
    for headers in (auditor, other_officer):
        response = client.post(
            f"/api/officer/work-orders/{order_id}/evidence",
            headers=headers,
            json={
                "idempotency_key": "unauthorized-evidence",
                "evidence_type": "text",
                "caption": "Attempt to add evidence out of scope.",
            },
        )
        assert response.status_code == 403
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            "SELECT COUNT(*) FROM work_order_evidence WHERE work_order_id=?",
            (order_id,),
        ).fetchone()[0] == 0
