"""Exercise the real startup scanner, notification API and persisted corrective cycles."""
from contextlib import closing
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app import main
from app.db import connect
from backend.tests.auth_support import create_test_staff
from backend.tests.test_citizen_portal import BELAGAVI, make_draft, register


def test_restart_delivers_current_verification_reminder_once(tmp_path, monkeypatch):
    path = str(tmp_path / "verification.db")
    monkeypatch.setenv("NIVARAN_VERIFICATION_DAYS", "2")
    with TestClient(main.create_app(path)) as client:
        owner = register(client, "reminder-owner")
        other = register(client, "reminder-other")
        gid = make_draft(client, owner, description="Synthetic water supply needs repair.",
                         location=BELAGAVI)["grievance_id"]
        assert client.post(f"/api/grievances/{gid}/confirm", headers=owner, json={}).is_success
        with closing(connect(path)) as con:
            order, dept = con.execute(
                "SELECT work_order_id, department_id FROM work_orders WHERE grievance_id=?", (gid,)
            ).fetchone()
        officer = create_test_staff(client, role="officer", department=dept, scope=BELAGAVI)
        admin = create_test_staff(client, role="regional_admin", scope=BELAGAVI)
        def complete(work):
            res = client.post(f"/api/officer/work-orders/{work}/complete", headers=officer,
                              json={"completion_note": "Water pressure measured after repair."})
            assert res.is_success, res.text
            return res.json()
        assert complete(order)["idempotent"] is False
        assert complete(order)["idempotent"] is True
        assert client.post(f"/api/grievances/{gid}/feedback", headers=owner,
                           json={"resolution": "partial", "note": "Pressure still drops."}).is_success
        review = client.post(f"/api/officer/grievances/{gid}/review", headers=admin,
                             json={"decision": "approve", "reviewer": "test-admin",
                                   "reason": "Authorize corrective water pressure repair."})
        assert review.is_success, review.text
        corrective = review.json()["work_order_id"]
        assert corrective != order
        complete(corrective)
        with closing(connect(path)) as con:
            rows = con.execute("""SELECT due_at,completed_at FROM prooflock_verification_v1
                                  JOIN work_orders USING(work_order_id)""").fetchall()
        assert len(rows) == 2
        for due, completed in rows:
            assert datetime.fromisoformat(due) - datetime.fromisoformat(completed) == timedelta(days=2)
        def snapshot():
            with closing(connect(path)) as db:
                status = db.execute("SELECT status FROM grievances WHERE grievance_id=?", (gid,)).fetchone()[0]
                events = [tuple(row) for row in db.execute(
                    "SELECT action, created_at, rule_code FROM audit_events WHERE grievance_id=? ORDER BY rowid", (gid,)
                )]
            return status, events

        original_status, original_events = snapshot()
        assert sum(action == "WORK_COMPLETED" for action, _, _ in original_events) >= 2
    future = main.now() + timedelta(days=3)
    monkeypatch.setattr(main, "now", lambda: future)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setenv("NIVARAN_SLA_AUTO_SCAN_INTERVAL", "900")
    for _ in range(2):
        with TestClient(main.create_app(path)) as client:
            status, events = snapshot()
            assert status == original_status
            assert events[:len(original_events)] == original_events
            listing = client.get("/api/citizen/grievances", headers=owner)
            assert listing.is_success
            assert [case["grievance_id"] for case in listing.json()["cases"]] == [gid]
            assert gid not in client.get("/api/citizen/grievances", headers=other).text
            feed = client.get("/api/notifications", headers=owner)
            assert feed.is_success, feed.text
            keys = [n["event_key"] for n in feed.json()["notifications"]]
            assert keys.count("verification-due:" + corrective) == 1
            assert "verification-due:" + order not in keys
            assert client.get("/api/notifications", headers=other).json()["notifications"] == []
            assert client.get(f"/api/grievances/{gid}", headers=owner).json()["status"] == "AWAITING_CITIZEN"
    with closing(connect(path)) as con:
        assert con.execute("SELECT count(*) FROM notifications WHERE event_key LIKE 'verification-due:%'").fetchone()[0] == 1
        assert con.execute("SELECT reminded_at FROM prooflock_verification_v1 WHERE work_order_id=?", (order,)).fetchone()[0] is None


def test_protected_final_approval_requires_latest_verified_order(tmp_path):
    from backend.tests.test_protected_review_delegation import create_protected_case, staff_user_id
    with TestClient(main.create_app(str(tmp_path / "protected-closure.db"))) as client:
        owner = register(client, "verified-owner")
        case, category = create_protected_case(client, owner)
        gid = case["grievance_id"]
        admin = create_test_staff(client, role="regional_admin", scope=BELAGAVI)
        reviewer = create_test_staff(client, role="officer", scope=BELAGAVI, department=category["responsible_department_id"])
        delegated = client.post(f"/api/auth/staff/{staff_user_id(client,reviewer)}/review-delegations",
                                headers=admin, json={"district_code":"527", "reason":"Review this protected synthetic case."})
        assert delegated.status_code == 201, delegated.text
        review = client.post(f"/api/officer/grievances/{gid}/review", headers=reviewer,
                             json={"decision":"approve","reviewer":"fixture","reason":"Authorize protected work order."})
        assert review.is_success, review.text
        oid = review.json()["work_order_id"]
        endpoint = f"/api/officer/grievances/{gid}/approve-verified-resolution"
        approval = {"work_order_id": oid, "reason":"Authorized human checked the citizen verdict."}
        assert client.post(endpoint, headers=admin, json=approval).status_code == 403
        assert client.post(endpoint, headers=reviewer, json=approval).status_code == 409
        assert client.post(f"/api/officer/work-orders/{oid}/complete", headers=reviewer,
                           json={"completion_note":"Reviewed synthetic protected work."}).is_success
        assert client.post(endpoint, headers=reviewer, json=approval).status_code == 409
        verdict = client.post(f"/api/grievances/{gid}/feedback", headers=owner, json={"resolution":"resolved","work_order_id":oid})
        assert verdict.json()["status"] == "HUMAN_REVIEW"
        assert client.post(endpoint, headers=reviewer, json=approval).json()["auto_closed"] is False
        assert client.post(endpoint, headers=reviewer, json=approval).json()["idempotent"] is True


def test_repeat_failure_requires_fresh_category_evidence_and_escalates(tmp_path, monkeypatch):
    monkeypatch.setenv("NIVARAN_RESOLUTION_EVIDENCE", '{"C003":["text"]}')
    path = str(tmp_path / "repeated.db")
    with TestClient(main.create_app(path)) as client:
        owner = register(client, "repeat-owner")
        gid = make_draft(client, owner, description="Synthetic repeated water failure.", location=BELAGAVI)["grievance_id"]
        assert client.post(f"/api/grievances/{gid}/confirm", headers=owner, json={}).is_success
        admin = create_test_staff(client, role="regional_admin", scope=BELAGAVI)
        with closing(connect(path)) as con:
            oid = con.execute("SELECT work_order_id FROM work_orders WHERE grievance_id=?", (gid,)).fetchone()[0]
        for cycle in range(2):
            base = f"/api/officer/work-orders/{oid}"
            note = {"completion_note":"Repair and pressure inspection performed."}
            assert client.post(base + "/complete", headers=admin, json=note).status_code == 409
            for idx in range(cycle + 1):
                evidence = {"idempotency_key":f"evidence-{idx}", "evidence_type":"text",
                            "caption":f"Synthetic pressure reading from visit {idx}."}
                assert client.post(base + "/evidence", headers=admin, json=evidence).is_success
                if idx < cycle:
                    assert client.post(base + "/complete", headers=admin, json=note).status_code == 409
            assert client.post(base + "/complete", headers=admin, json=note).is_success
            feedback_url = f"/api/grievances/{gid}/feedback"
            verdict = {"resolution":"partial", "work_order_id":oid, "dispute_reason":"issue_recurred"}
            assert client.post(feedback_url, headers=owner, json=dict(verdict,evidence_ids=["unknown"])).status_code == 422
            assert client.post(feedback_url, headers=owner, json=verdict).is_success
            assert client.post(feedback_url, headers=owner, json=verdict).json()["idempotent"]
            if cycle == 0:
                corrective = client.post(f"/api/officer/grievances/{gid}/review", headers=admin,
                    json={"decision":"approve","reviewer":"fixture","reason":"Authorize new corrective work."})
                assert corrective.is_success
                oid = corrective.json()["work_order_id"]
                assert client.post(feedback_url, headers=owner, json=verdict).status_code == 409
        with closing(connect(path)) as con:
            assert con.execute("SELECT count(*) FROM audit_events WHERE action='REPEATED_RESOLUTION_FAILURE'").fetchone()[0] == 1
            assert con.execute("SELECT count(*) FROM dispute_records WHERE grievance_id=?", (gid,)).fetchone()[0] == 2


def test_corrective_review_creates_fresh_order_from_created_work(tmp_path):
    from app.operations import ensure_review_work_order_record

    path = str(tmp_path / "fresh-corrective.db")
    with TestClient(main.create_app(path)) as client:
        owner = register(client, "fresh-corrective-owner")
        gid = make_draft(client, owner, description="Synthetic corrective work fixture.", location=BELAGAVI)["grievance_id"]
        with closing(connect(path)) as con:
            con.execute(
                "INSERT OR IGNORE INTO work_orders(work_order_id,grievance_id,department_id,state,idempotency_key,created_at)"
                " VALUES(?,?,?,?,?,?)",
                ("WO-CREATED-FIXTURE", gid, "D001", "CREATED", "review-approve:" + gid, "2026-12-05T00:00:00+00:00"),
            )
            con.commit()
            first, corrective = ensure_review_work_order_record(con, gid, "D001", True)
            assert corrective is True
            assert first["work_order_id"] != "WO-CREATED-FIXTURE"
