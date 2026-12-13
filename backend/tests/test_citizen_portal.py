from contextlib import closing
import hashlib

import pytest
from fastapi.testclient import TestClient

from app.db import connect
from app.main import create_app
from backend.tests.auth_support import create_test_staff


BELAGAVI = {"region_code": "29", "district_code": "527"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("NIVARAN_LLM_PROVIDER", "none")
    with TestClient(create_app(str(tmp_path / "citizen-portal.sqlite3"))) as test_client:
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


def make_draft(client, headers, *, description, location=None, category="C003"):
    response = client.post(
        "/api/grievances",
        headers=headers,
        json={
            "description": description,
            "category_id": category,
            "broad_location": "Synthetic citizen location",
            **(location or {}),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def user_id(client, headers):
    token = headers["Authorization"].removeprefix("Bearer ")
    with closing(connect(client.app.state.db_path)) as con:
        row = con.execute(
            "SELECT user_id FROM sessions WHERE token_hash=?",
            (hashlib.sha256(token.encode()).hexdigest(),),
        ).fetchone()
    return row["user_id"]


def test_account_portal_is_owner_scoped_and_unresolved_cases_never_route(client):
    citizen_one = register(client, "portal-citizen-one")
    citizen_two = register(client, "portal-citizen-two")
    unresolved = make_draft(
        client,
        citizen_one,
        description="A water supply issue needing location review.",
    )
    editable = make_draft(
        client,
        citizen_one,
        description="A separate streetlight issue for editing.",
        location=BELAGAVI,
    )
    other = make_draft(
        client,
        citizen_two,
        description="Another citizen's private complaint.",
        location=BELAGAVI,
    )

    history = client.get("/api/citizen/grievances", headers=citizen_one)
    assert history.status_code == 200
    assert {case["grievance_id"] for case in history.json()["cases"]} == {
        unresolved["grievance_id"],
        editable["grievance_id"],
    }
    assert other["grievance_id"] not in str(history.json())
    assert client.get(
        f"/api/grievances/{other['grievance_id']}",
        headers={
            **citizen_one,
            "X-Citizen-Token": other["citizen_token"],
        },
    ).status_code == 403

    edited = client.patch(
        f"/api/grievances/{editable['grievance_id']}",
        headers=citizen_one,
        json={
            "description": "A revised streetlight issue for editing.",
            "broad_location": "Updated synthetic location",
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["changed"] is True
    replay = client.patch(
        f"/api/grievances/{editable['grievance_id']}",
        headers=citizen_one,
        json={
            "description": "A revised streetlight issue for editing.",
            "broad_location": "Updated synthetic location",
        },
    )
    assert replay.status_code == 200
    assert replay.json()["changed"] is False
    assert client.patch(
        f"/api/grievances/{editable['grievance_id']}",
        headers=citizen_two,
        json={"description": "An unauthorized edit to another case."},
    ).status_code == 403

    confirmed = client.post(
        f"/api/grievances/{unresolved['grievance_id']}/confirm",
        headers=citizen_one,
        json={},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "HUMAN_REVIEW"
    assert confirmed.json()["jurisdiction_status"] == "UNRESOLVED"
    assert confirmed.json()["work_order_created"] is False
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            "SELECT COUNT(*) FROM work_orders WHERE grievance_id=?",
            (unresolved["grievance_id"],),
        ).fetchone()[0] == 0

    location_update = client.patch(
        f"/api/grievances/{unresolved['grievance_id']}",
        headers=citizen_one,
        json={"district_code": "527"},
    )
    assert location_update.status_code == 200, location_update.text
    assert location_update.json()["status"] == "HUMAN_REVIEW"
    assert location_update.json()["jurisdiction_status"] == "RESOLVED"
    assert client.post(
        f"/api/grievances/{unresolved['grievance_id']}/confirm",
        headers=citizen_one,
        json={},
    ).status_code == 409

    detail = client.get(
        f"/api/grievances/{unresolved['grievance_id']}",
        headers=citizen_one,
    )
    assert detail.status_code == 200
    assert detail.json()["resolution_status"] == "AWAITING_HUMAN_REVIEW"
    assert detail.json()["description"] == "A water supply issue needing location review."
    dashboard = client.get("/api/citizen/dashboard", headers=citizen_one)
    assert dashboard.status_code == 200
    assert dashboard.json()["total_grievances"] == 2
    assert dashboard.json()["status_counts"] == {"DRAFT": 1, "HUMAN_REVIEW": 1}
    assert dashboard.headers["cache-control"] == "no-store"

    admin = create_test_staff(
        client,
        role="regional_admin",
        scope=BELAGAVI,
    )
    queue = client.get("/api/officer/queue", headers=admin)
    assert unresolved["grievance_id"] in {
        case["grievance_id"] for case in queue.json()["cases"]
    }


def test_citizen_notifications_and_evidence_metadata_are_private_and_idempotent(client):
    citizen_one = register(client, "evidence-citizen-one")
    citizen_two = register(client, "evidence-citizen-two")
    case = make_draft(
        client,
        citizen_one,
        description="A complaint with a citizen evidence record.",
        location=BELAGAVI,
    )
    confirmed = client.post(
        f"/api/grievances/{case['grievance_id']}/confirm",
        headers=citizen_one,
        json={},
    )
    assert confirmed.status_code == 200

    payload = {
        "idempotency_key": "citizen-evidence-0001",
        "evidence_type": "photo",
        "caption": "Photo of the reported broken public water tap.",
    }
    first = client.post(
        f"/api/grievances/{case['grievance_id']}/evidence",
        headers=citizen_one,
        json=payload,
    )
    assert first.status_code == 201, first.text
    retry = client.post(
        f"/api/grievances/{case['grievance_id']}/evidence",
        headers=citizen_one,
        json=payload,
    )
    assert retry.status_code == 200
    assert retry.json()["idempotent"] is True
    assert retry.json()["evidence_id"] == first.json()["evidence_id"]
    conflict = client.post(
        f"/api/grievances/{case['grievance_id']}/evidence",
        headers=citizen_one,
        json={**payload, "caption": "Different caption under the same idempotency key."},
    )
    assert conflict.status_code == 409

    evidence = client.get(
        f"/api/grievances/{case['grievance_id']}/evidence",
        headers=citizen_one,
    )
    assert evidence.status_code == 200
    assert len(evidence.json()["evidence"]) == 1
    assert client.get(
        f"/api/grievances/{case['grievance_id']}/evidence",
        headers={
            **citizen_two,
            "X-Citizen-Token": case["citizen_token"],
        },
    ).status_code == 403

    notifications = client.get("/api/notifications", headers=citizen_one)
    assert notifications.status_code == 200
    assert {item["event_key"] for item in notifications.json()["notifications"]} >= {
        "case-confirmed",
        f"evidence-submitted:{first.json()['evidence_id']}",
    }
    assert client.get(
        "/api/notifications",
        headers=citizen_two,
    ).json()["notifications"] == []


def test_citizen_notification_acknowledgement_is_persistent_and_owner_scoped(client):
    citizen = register(client, "ack-citizen")
    stranger = register(client, "ack-stranger")
    case = make_draft(
        client,
        citizen,
        description="A synthetic broken water pipe notification case.",
        location=BELAGAVI,
    )
    confirmed = client.post(
        f"/api/grievances/{case['grievance_id']}/confirm",
        headers=citizen,
        json={},
    )
    assert confirmed.status_code == 200
    listed = client.get("/api/notifications?channel=citizen_portal", headers=citizen)
    assert listed.status_code == 200
    notifications = listed.json()["notifications"]
    assert notifications
    notification_id = notifications[0]["notification_id"]
    assert client.post(
        f"/api/notifications/{notification_id}/acknowledge",
        headers=stranger,
        json={"note": "Unauthorized acknowledgement attempt."},
    ).status_code == 403
    first = client.post(
        f"/api/notifications/{notification_id}/acknowledge",
        headers=citizen,
        json={"note": "Citizen reviewed the update."},
    )
    assert first.status_code == 200
    assert first.json()["acknowledged"] is True
    retry = client.post(
        f"/api/notifications/{notification_id}/acknowledge",
        headers=citizen,
        json={"note": "Citizen reviewed the update."},
    )
    assert retry.status_code == 200
    assert retry.json()["idempotent"] is True
    listed_again = client.get(
        "/api/notifications?channel=citizen_portal",
        headers=citizen,
    )
    assert listed_again.status_code == 200
    row = next(
        item for item in listed_again.json()["notifications"]
        if item["notification_id"] == notification_id
    )
    assert row["state"] == "ACKNOWLEDGED"


def test_server_side_grievance_search_is_scoped_filtered_and_paginated(client):
    citizen = register(client, "search-citizen")
    stranger = register(client, "search-stranger")
    own = make_draft(
        client,
        citizen,
        description="A broken public water pipe near the school.",
        location=BELAGAVI,
        category="C003",
    )
    make_draft(
        client,
        stranger,
        description="A separate streetlight complaint.",
        location=BELAGAVI,
        category="C002",
    )
    own_confirmed = client.post(
        f"/api/grievances/{own['grievance_id']}/confirm",
        headers=citizen,
        json={},
    )
    assert own_confirmed.status_code == 200
    found = client.get(
        "/api/grievances/search",
        headers=citizen,
        params={
            "q": "water pipe",
            "category_id": "C003",
            "status": "ASSIGNED",
            "district_code": "527",
            "page": 1,
            "limit": 10,
        },
    )
    assert found.status_code == 200
    assert found.headers["cache-control"] == "no-store"
    ids = {row["grievance_id"] for row in found.json()["cases"]}
    assert own["grievance_id"] in ids
    assert found.json()["pagination"]["total"] >= 1
    empty = client.get(
        "/api/grievances/search",
        headers=citizen,
        params={"q": "unrelated-string-not-present"},
    )
    assert empty.status_code == 200
    assert empty.json()["cases"] == []


def test_partial_resolution_requires_corrective_work_and_final_citizen_confirmation(client):
    citizen = register(client, "partial-citizen")
    case = make_draft(
        client,
        citizen,
        description="A water issue for partial-resolution workflow testing.",
        location=BELAGAVI,
    )
    confirmed = client.post(
        f"/api/grievances/{case['grievance_id']}/confirm",
        headers=citizen,
        json={},
    )
    assert confirmed.status_code == 200
    with closing(connect(client.app.state.db_path)) as con:
        category = con.execute(
            "SELECT responsible_department_id FROM categories WHERE category_id='C003'"
        ).fetchone()
        first_order = con.execute(
            "SELECT work_order_id FROM work_orders WHERE grievance_id=?",
            (case["grievance_id"],),
        ).fetchone()
    officer = create_test_staff(
        client,
        role="officer",
        department=category["responsible_department_id"],
        scope=BELAGAVI,
    )
    completed = client.post(
        f"/api/officer/work-orders/{first_order['work_order_id']}/complete",
        headers=officer,
        json={"completion_note": "Synthetic work completion assertion."},
    )
    assert completed.status_code == 200, completed.text
    partial = client.post(
        f"/api/grievances/{case['grievance_id']}/feedback",
        headers=citizen,
        json={"resolution": "partial", "note": "The water service is only partly restored."},
    )
    assert partial.status_code == 200
    assert partial.json()["status"] == "PARTIALLY_RESOLVED"
    assert partial.json()["auto_closed"] is False
    premature_confirmation = client.post(
        f"/api/grievances/{case['grievance_id']}/feedback",
        headers=citizen,
        json={"fixed": True, "note": "The original work is not enough."},
    )
    assert premature_confirmation.status_code == 200
    assert premature_confirmation.json()["auto_closed"] is False
    assert premature_confirmation.json()["status"] == "HUMAN_REVIEW"

    admin = create_test_staff(
        client,
        role="regional_admin",
        scope=BELAGAVI,
    )
    approved = client.post(
        f"/api/officer/grievances/{case['grievance_id']}/review",
        headers=admin,
        json={
            "decision": "approve",
            "reviewer": "test-regional-admin",
            "reason": "Authorize the required corrective work.",
        },
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["corrective_work_order"] is True
    assert approved.json()["status"] == "ASSIGNED"
    with closing(connect(client.app.state.db_path)) as con:
        orders = con.execute(
            "SELECT work_order_id, state FROM work_orders WHERE grievance_id=? ORDER BY created_at",
            (case["grievance_id"],),
        ).fetchall()
    assert len(orders) == 2
    assert orders[0]["state"] == "COMPLETED"
    assert orders[1]["state"] != "COMPLETED"

    premature_after_approval = client.post(
        f"/api/grievances/{case['grievance_id']}/feedback",
        headers=citizen,
        json={"fixed": True, "note": "Corrective work remains incomplete."},
    )
    assert premature_after_approval.status_code == 200
    assert premature_after_approval.json()["auto_closed"] is False
    corrective_complete = client.post(
        f"/api/officer/work-orders/{orders[1]['work_order_id']}/complete",
        headers=officer,
        json={"completion_note": "Synthetic corrective work completed."},
    )
    assert corrective_complete.status_code == 200
    final_confirmation = client.post(
        f"/api/grievances/{case['grievance_id']}/feedback",
        headers=citizen,
        json={"fixed": True, "note": "The water service is now restored."},
    )
    assert final_confirmation.status_code == 200
    assert final_confirmation.json()["status"] == "CLOSED"
    assert final_confirmation.json()["auto_closed"] is True
    detail = client.get(
        f"/api/grievances/{case['grievance_id']}",
        headers=citizen,
    )
    assert detail.json()["resolution_status"] == "CITIZEN_CONFIRMED"
    assert len(detail.json()["work_orders"]) == 2
