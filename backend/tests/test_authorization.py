from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app.db import connect
from app.main import create_app
from backend.tests.auth_support import create_test_staff


BELAGAVI_CITY = {
    "region_code": "29",
    "district_code": "527",
    "locality_code": "ULB:251824",
}
GOKAK = {
    "region_code": "29",
    "district_code": "527",
    "subdistrict_code": "5436",
}
BELAGAVI_DISTRICT = {"region_code": "29", "district_code": "527"}
NANDED_DISTRICT = {"region_code": "27", "district_code": "485"}
GOKAK_INCIDENT = {
    "district_code": "527",
    "subdistrict_code": "5436",
    "locality_code": "VILLAGE:597533",
}
CITY_INCIDENT = {
    "district_code": "527",
    "locality_code": "ULB:251824",
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("NIVARAN_LLM_PROVIDER", "none")
    with TestClient(create_app(str(tmp_path / "authorization.sqlite3"))) as test_client:
        yield test_client


def _register_citizen(client, username):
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


def _create_confirmed_case(
    client,
    citizen_headers,
    *,
    location,
    category="C003",
    broad_location="Synthetic test location",
):
    response = client.post(
        "/api/grievances",
        headers=citizen_headers,
        json={
            "description": "Synthetic water supply report for authorization testing.",
            "category_id": category,
            "broad_location": broad_location,
            **location,
        },
    )
    assert response.status_code == 201, response.text
    draft = response.json()
    confirmed = client.post(
        f"/api/grievances/{draft['grievance_id']}/confirm",
        headers=citizen_headers,
        json={"citizen_token": draft["citizen_token"]},
    )
    assert confirmed.status_code == 200, confirmed.text
    return draft


def _staff(client, role, scope, *, department=None):
    return create_test_staff(
        client,
        role=role,
        department=department,
        scope=scope,
    )


def _case_ids(response):
    assert response.status_code == 200, response.text
    return {case["grievance_id"] for case in response.json()["cases"]}


def test_citizen_ownership_and_geographic_case_visibility(client):
    citizen_one = _register_citizen(client, "scope-citizen-one")
    citizen_two = _register_citizen(client, "scope-citizen-two")
    city_case = _create_confirmed_case(
        client, citizen_one, location=CITY_INCIDENT
    )
    gokak_case = _create_confirmed_case(
        client, citizen_two, location=GOKAK_INCIDENT
    )

    city_admin = _staff(client, "regional_admin", BELAGAVI_CITY)
    gokak_admin = _staff(client, "regional_admin", GOKAK)
    district_admin = _staff(client, "regional_admin", BELAGAVI_DISTRICT)
    nanded_admin = _staff(client, "regional_admin", NANDED_DISTRICT)
    unresolved_admin = _staff(
        client,
        "regional_admin",
        {"region_code": "UNRESOLVED", "district_code": "UNKNOWN"},
    )

    city_id = city_case["grievance_id"]
    gokak_id = gokak_case["grievance_id"]
    assert _case_ids(client.get("/api/officer/queue", headers=city_admin)) == {city_id}
    assert _case_ids(client.get("/api/officer/queue", headers=gokak_admin)) == {gokak_id}
    assert _case_ids(client.get("/api/officer/queue", headers=district_admin)) == {
        city_id,
        gokak_id,
    }
    assert _case_ids(client.get("/api/officer/queue", headers=nanded_admin)) == set()
    assert _case_ids(client.get("/api/officer/queue", headers=unresolved_admin)) == set()

    assert client.get(
        f"/api/grievances/{city_id}",
        headers={**citizen_two, "X-Citizen-Token": city_case["citizen_token"]},
    ).status_code == 403
    assert client.get(
        f"/api/grievances/{city_id}",
        headers=citizen_one,
    ).status_code == 200


def test_officer_department_scope_and_auditor_read_only_protected_case(client):
    citizen = _register_citizen(client, "department-citizen")
    routine = _create_confirmed_case(
        client, citizen, location=CITY_INCIDENT
    )
    protected = _create_confirmed_case(
        client,
        citizen,
        location=CITY_INCIDENT,
        category="C017",
        broad_location="Synthetic restricted locality",
    )

    with closing(connect(client.app.state.db_path)) as con:
        department = con.execute(
            "SELECT responsible_department_id FROM categories WHERE category_id='C003'"
        ).fetchone()["responsible_department_id"]
        other_department = con.execute(
            "SELECT department_id FROM departments WHERE department_id != ? LIMIT 1",
            (department,),
        ).fetchone()["department_id"]
        work_order = con.execute(
            "SELECT work_order_id, state FROM work_orders WHERE grievance_id=?",
            (routine["grievance_id"],),
        ).fetchone()
        protected_department = con.execute(
            "SELECT department_id FROM grievances WHERE grievance_id=?",
            (protected["grievance_id"],),
        ).fetchone()["department_id"]
        con.execute(
            """INSERT INTO work_orders (
                   work_order_id, grievance_id, department_id, state,
                   idempotency_key, completion_note, officer_verified,
                   completed_at, created_at
               ) VALUES (?, ?, ?, 'ASSIGNED', ?, ?, 0, NULL, ?)""",
            (
                "WO-TEST-PROTECTED",
                protected["grievance_id"],
                protected_department,
                "private-idempotency-test",
                "Private protected work-order note.",
                "2025-01-01T00:00:00Z",
            ),
        )
        con.commit()

    matching_officer = _staff(
        client, "officer", BELAGAVI_DISTRICT, department=department
    )
    other_officer = _staff(
        client, "officer", BELAGAVI_DISTRICT, department=other_department
    )
    auditor = _staff(client, "auditor", BELAGAVI_DISTRICT)

    assert _case_ids(client.get("/api/officer/queue", headers=matching_officer)) == {
        routine["grievance_id"]
    }
    assert _case_ids(client.get("/api/officer/queue", headers=other_officer)) == set()

    auditor_queue = client.get("/api/officer/queue", headers=auditor)
    assert _case_ids(auditor_queue) == {
        routine["grievance_id"],
        protected["grievance_id"],
    }
    protected_row = next(
        case for case in auditor_queue.json()["cases"]
        if case["grievance_id"] == protected["grievance_id"]
    )
    assert protected_row["description_redacted"] == "[IDENTITY-PROTECTED]"
    assert protected_row["broad_location"] == "[IDENTITY-PROTECTED]"
    assert "Synthetic restricted locality" not in auditor_queue.text
    protected_order = next(
        order for order in auditor_queue.json()["work_orders"]
        if order["grievance_id"] == protected["grievance_id"]
    )
    assert "idempotency_key" not in protected_order
    assert "completion_note" not in protected_order
    assert "Private protected work-order note." not in auditor_queue.text
    assert "idempotency_key" not in str(auditor_queue.json())

    for headers in (other_officer, auditor):
        denied = client.post(
            f"/api/officer/work-orders/{work_order['work_order_id']}/complete",
            headers=headers,
            json={"completion_note": "Unauthorized synthetic mutation attempt."},
        )
        assert denied.status_code == 403
    assert client.post(
        f"/api/officer/grievances/{protected['grievance_id']}/review",
        headers=auditor,
        json={
            "decision": "approve",
            "reviewer": "test-auditor",
            "reason": "Read-only auditor test.",
        },
    ).status_code == 403

    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            "SELECT state FROM work_orders WHERE work_order_id=?",
            (work_order["work_order_id"],),
        ).fetchone()["state"] == work_order["state"]
        assert con.execute(
            "SELECT status FROM grievances WHERE grievance_id=?",
            (protected["grievance_id"],),
        ).fetchone()["status"] == "HUMAN_REVIEW"


def test_scoped_collections_notifications_incidents_and_agent_bypass(client):
    citizen_one = _register_citizen(client, "collection-citizen-one")
    citizen_two = _register_citizen(client, "collection-citizen-two")
    city_case = _create_confirmed_case(
        client, citizen_one, location=CITY_INCIDENT
    )
    city_case_two = _create_confirmed_case(
        client, citizen_one, location=CITY_INCIDENT
    )
    gokak_case = _create_confirmed_case(
        client, citizen_two, location=GOKAK_INCIDENT
    )
    gokak_case_two = _create_confirmed_case(
        client, citizen_two, location=GOKAK_INCIDENT
    )
    city_ids = {city_case["grievance_id"], city_case_two["grievance_id"]}
    gokak_ids = {gokak_case["grievance_id"], gokak_case_two["grievance_id"]}

    city_admin = _staff(client, "regional_admin", BELAGAVI_CITY)
    gokak_admin = _staff(client, "regional_admin", GOKAK)
    district_admin = _staff(client, "regional_admin", BELAGAVI_DISTRICT)

    notifications = {}
    for grievance_id in city_ids | gokak_ids:
        response = client.post(
            "/api/notifications",
            headers=district_admin,
            json={
                "grievance_id": grievance_id,
                "channel": "manual_test",
                "event_key": f"authz-{grievance_id}",
            },
        )
        assert response.status_code == 201, response.text
        notifications[grievance_id] = response.json()["notification_id"]

    for headers, visible_ids, hidden_ids in (
        (city_admin, city_ids, gokak_ids),
        (gokak_admin, gokak_ids, city_ids),
    ):
        queue = client.get("/api/officer/queue", headers=headers)
        assert _case_ids(queue) == visible_ids
        audit = client.get("/api/officer/audit", headers=headers)
        assert audit.status_code == 200
        assert visible_ids.issubset({event["grievance_id"] for event in audit.json()})
        assert hidden_ids.isdisjoint({event["grievance_id"] for event in audit.json()})
        insights = client.get("/api/officer/insights", headers=headers)
        assert insights.status_code == 200
        insight_data = insights.json()
        insight_case_ids = {
            grievance_id
            for group in insight_data["incident_candidates"]
            for grievance_id in group["grievance_ids"]
        } | {
            alert["grievance_id"] for alert in insight_data["sla_alerts"]
        }
        assert insight_case_ids.issubset(visible_ids)
        assert hidden_ids.isdisjoint(insight_case_ids)
        listed = client.get(
            "/api/notifications?channel=manual_test",
            headers=headers,
        )
        assert listed.status_code == 200
        listed_ids = {
            item["notification_id"] for item in listed.json()["notifications"]
        }
        assert listed_ids == {notifications[grievance_id] for grievance_id in visible_ids}

    group = client.post(
        "/api/incident-groups",
        headers=city_admin,
        json={"incident_id": "INC-CITY-SCOPE-TEST", "rationale": "Synthetic scope test."},
    )
    assert group.status_code == 201, group.text
    assert client.get(
        "/api/incident-groups/INC-CITY-SCOPE-TEST",
        headers=gokak_admin,
    ).status_code == 404
    assert client.post(
        "/api/incident-members",
        headers=gokak_admin,
        json={
            "incident_id": "INC-CITY-SCOPE-TEST",
            "grievance_id": next(iter(city_ids)),
        },
    ).status_code == 404

    order_id = client.get(
        "/api/officer/queue",
        headers=district_admin,
    ).json()["work_orders"][0]["work_order_id"]
    with closing(connect(client.app.state.db_path)) as con:
        target_case = con.execute(
            "SELECT grievance_id FROM work_orders WHERE work_order_id=?",
            (order_id,),
        ).fetchone()["grievance_id"]
        before_state = con.execute(
            "SELECT state FROM work_orders WHERE work_order_id=?",
            (order_id,),
        ).fetchone()["state"]
        before_audit_count = con.execute(
            "SELECT COUNT(*) FROM audit_events WHERE grievance_id=?",
            (target_case,),
        ).fetchone()[0]
    bypass = client.post(
        "/api/agent/run",
        headers={"X-Demo-Admin-Key": "legacy-shared-secret"},
        json={
            "action": "complete_work_order",
            "payload": {"work_order_id": order_id},
        },
    )
    assert bypass.status_code == 401
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            "SELECT state FROM work_orders WHERE work_order_id=?",
            (order_id,),
        ).fetchone()["state"] == before_state
        assert con.execute(
            "SELECT COUNT(*) FROM audit_events WHERE grievance_id=?",
            (target_case,),
        ).fetchone()[0] == before_audit_count
    assert _case_ids(client.get("/api/officer/queue", headers=district_admin)) == {
        *city_ids,
        *gokak_ids,
    }
