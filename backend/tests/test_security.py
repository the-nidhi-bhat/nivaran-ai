"""Phase C security tests for the NIVARAN backend.

Covers:
1. Missing and invalid citizen tokens
2. Accessing another citizen's complaint (IDOR)
3. Missing and invalid officer credentials
4. Citizen attempts to access officer endpoints
5. Protected complaint information leakage
6. Unauthorized status and feedback changes
7. Repeated or replayed actions
8. Audit data privacy
9. Case-memory restrictions
"""

import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from app.main import create_app, verify_token, _is_token_rate_limited
from backend.tests.auth_support import attach_test_case_scope, create_test_staff


@pytest.fixture
def client(tmp_path, monkeypatch):
    app = create_app(str(tmp_path / "test.sqlite3"))
    with TestClient(app) as c:
        c.admin_headers = create_test_staff(c)
        c.auditor_headers = create_test_staff(c, role="auditor")
        yield c


VALID_UUID = "00000000-0000-0000-0000-000000000000"


def new_grievance(client, category="C028", description="The grievance was assigned to the wrong department."):
    r = client.post("/api/grievances", json={
        "description": description,
        "category_id": category,
        "broad_location": "Demo Taluka"
    })
    assert r.status_code == 201, r.text
    attach_test_case_scope(client, r.json()["grievance_id"])
    return r.json()


# ---------------------------------------------------------------------------
# 1. Missing and invalid citizen tokens
# ---------------------------------------------------------------------------

def test_tracking_missing_token_403(client):
    g = new_grievance(client)
    r = client.get(f"/api/grievances/{g['grievance_id']}")
    assert r.status_code == 403


def test_tracking_invalid_token_403(client):
    g = new_grievance(client)
    r = client.get(f"/api/grievances/{g['grievance_id']}", headers={"X-Citizen-Token": "wrong-token"})
    assert r.status_code == 403


def test_tracking_nonexistent_complaint_403_not_404(client):
    r = client.get("/api/grievances/NIV-AAAAAAAAAA", headers={"X-Citizen-Token": "some-token"})
    assert r.status_code == 403


def test_confirm_missing_token_422(client):
    g = new_grievance(client)
    r = client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={})
    assert r.status_code == 422  # Pydantic: citizen_token is required


def test_confirm_invalid_token_403(client):
    g = new_grievance(client)
    r = client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={"citizen_token": "wrong-token"})
    assert r.status_code == 403
    with sqlite3.connect(client.app.state.db_path) as db:
        assert db.execute("SELECT status FROM grievances").fetchall() == [("DRAFT",)]
        assert db.execute(
            """SELECT COUNT(*) FROM auth_token_failure_attempts
               WHERE grievance_id=?""",
            (g["grievance_id"],),
        ).fetchone() == (1,)
        for table in ("work_orders", "notifications", "closure_contracts"):
            assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,), table


def test_feedback_invalid_token_403(client):
    g = new_grievance(client)
    client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={"citizen_token": g["citizen_token"]})
    r = client.post(f"/api/grievances/{g['grievance_id']}/feedback", json={"citizen_token": "wrong-token", "fixed": True})
    assert r.status_code == 403


def test_tracking_empty_token_403(client):
    g = new_grievance(client)
    r = client.get(f"/api/grievances/{g['grievance_id']}", headers={"X-Citizen-Token": ""})
    assert r.status_code == 403


# ---------------------------------------------------------------------------
# 2. Accessing another citizen's complaint (IDOR)
# ---------------------------------------------------------------------------

def test_cannot_access_another_citizens_complaint(client):
    a = new_grievance(client)
    b = new_grievance(client)
    r = client.get(f"/api/grievances/{b['grievance_id']}", headers={"X-Citizen-Token": a["citizen_token"]})
    assert r.status_code == 403
    r = client.post(f"/api/grievances/{b['grievance_id']}/confirm", json={"citizen_token": a["citizen_token"]})
    assert r.status_code == 403


def test_cannot_feedback_another_citizens_complaint(client):
    a = new_grievance(client)
    b = new_grievance(client)
    client.post(f"/api/grievances/{b['grievance_id']}/confirm", json={"citizen_token": b["citizen_token"]})
    r = client.post(f"/api/grievances/{b['grievance_id']}/feedback", json={"citizen_token": a["citizen_token"], "fixed": True})
    assert r.status_code == 403


# ---------------------------------------------------------------------------
# 3. Missing and invalid officer credentials
# ---------------------------------------------------------------------------

def test_officer_queue_missing_session_401(client):
    r = client.get("/api/officer/queue")
    assert r.status_code == 401


def test_officer_queue_legacy_header_401(client):
    r = client.get("/api/officer/queue", headers={"X-Demo-Admin-Key": "wrong-key"})
    assert r.status_code == 401


def test_officer_audit_missing_session_401(client):
    r = client.get("/api/officer/audit")
    assert r.status_code == 401


def test_officer_insights_missing_session_401(client):
    r = client.get("/api/officer/insights")
    assert r.status_code == 401


def test_officer_case_memory_missing_session_401(client):
    g = new_grievance(client)
    r = client.get(f"/api/officer/case-memory/{g['grievance_id']}")
    assert r.status_code == 401


def test_officer_work_complete_missing_session_401(client):
    r = client.post(f"/api/officer/work-orders/{VALID_UUID}/complete", json={"completion_note": "x" * 20})
    assert r.status_code == 401


def test_officer_work_complete_legacy_header_401(client):
    r = client.post(f"/api/officer/work-orders/{VALID_UUID}/complete", headers={"X-Demo-Admin-Key": "wrong-key"}, json={"completion_note": "x" * 20})
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# 4. Citizen attempts to access officer endpoints
# ---------------------------------------------------------------------------

def test_citizen_token_does_not_grant_officer_access(client):
    g = new_grievance(client)
    token = g["citizen_token"]
    r = client.get("/api/officer/queue", headers={"X-Demo-Admin-Key": token})
    assert r.status_code == 401
    r = client.get("/api/officer/audit", headers={"X-Demo-Admin-Key": token})
    assert r.status_code == 401
    r = client.get(f"/api/officer/case-memory/{g['grievance_id']}", headers={"X-Demo-Admin-Key": token})
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# 5. Protected complaint information leakage
# ---------------------------------------------------------------------------

def test_sensitive_case_private_description_not_leaked_in_tracking(client):
    g = new_grievance(client, category="C017", description="Contact me at 9876543210 or a@b.com confidentially.")
    client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={"citizen_token": g["citizen_token"]})
    r = client.get(f"/api/grievances/{g['grievance_id']}", headers={"X-Citizen-Token": g["citizen_token"]})
    assert r.status_code == 200
    data = r.json()
    assert "description_private" not in data
    assert "token_sha256" not in data
    serialized = str(data)
    assert "9876543210" not in serialized
    assert "a@b.com" not in serialized


def test_queue_masks_protected_case_description(client):
    g = new_grievance(client, category="C017", description="Sensitive harassment issue with private details.")
    client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={"citizen_token": g["citizen_token"]})
    q = client.get("/api/officer/queue", headers=client.auditor_headers).json()
    protected_case = next(c for c in q["cases"] if c["grievance_id"] == g["grievance_id"])
    assert protected_case["description_redacted"] == "[IDENTITY-PROTECTED]"
    assert "harassment" not in protected_case["description_redacted"]


def test_case_memory_blocks_protected_case(client):
    g = new_grievance(client, category="C017", description="Sensitive confidential issue.")
    client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={"citizen_token": g["citizen_token"]})
    r = client.get(f"/api/officer/case-memory/{g['grievance_id']}", headers=client.admin_headers)
    assert r.status_code == 403


def test_protected_case_not_in_incident_candidates(client):
    a = new_grievance(client, category="C017", description="Sensitive issue one.")
    b = new_grievance(client, category="C017", description="Sensitive issue two.")
    client.post(f"/api/grievances/{a['grievance_id']}/confirm", json={"citizen_token": a["citizen_token"]})
    client.post(f"/api/grievances/{b['grievance_id']}/confirm", json={"citizen_token": b["citizen_token"]})
    r = client.get("/api/officer/insights", headers=client.admin_headers).json()
    all_candidate_ids = [gid for group in r["incident_candidates"] for gid in group["grievance_ids"]]
    assert a["grievance_id"] not in all_candidate_ids
    assert b["grievance_id"] not in all_candidate_ids


# ---------------------------------------------------------------------------
# 6. Unauthorized status and feedback changes
# ---------------------------------------------------------------------------

def test_feedback_without_token_rejected(client):
    g = new_grievance(client)
    client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={"citizen_token": g["citizen_token"]})
    r = client.post(f"/api/grievances/{g['grievance_id']}/feedback", json={"fixed": True})  # citizen_token missing
    assert r.status_code == 422  # Pydantic validation


def test_feedback_wrong_token_rejected(client):
    g = new_grievance(client)
    client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={"citizen_token": g["citizen_token"]})
    r = client.post(f"/api/grievances/{g['grievance_id']}/feedback", json={"citizen_token": "wrong-token", "fixed": True})
    assert r.status_code == 403


def test_feedback_on_draft_rejected(client):
    g = new_grievance(client)  # not yet confirmed
    r = client.post(f"/api/grievances/{g['grievance_id']}/feedback", json={"citizen_token": g["citizen_token"], "fixed": True})
    assert r.status_code == 409


def test_feedback_on_closed_rejected(client):
    g = new_grievance(client)
    token = g["citizen_token"]
    gid = g["grievance_id"]
    client.post(f"/api/grievances/{gid}/confirm", json={"citizen_token": token})
    q = client.get("/api/officer/queue", headers=client.admin_headers).json()
    oid = q["work_orders"][0]["work_order_id"]
    client.post(f"/api/officer/work-orders/{oid}/complete", headers=client.admin_headers, json={"completion_note": "x" * 20})
    client.post(f"/api/grievances/{gid}/feedback", json={"citizen_token": token, "fixed": True})  # closes it
    r = client.post(f"/api/grievances/{gid}/feedback", json={"citizen_token": token, "fixed": True})
    assert r.status_code == 409  # Already closed


# ---------------------------------------------------------------------------
# 7. Repeated or replayed actions
# ---------------------------------------------------------------------------

def test_confirm_twice_rejected(client):
    g = new_grievance(client)
    token = g["citizen_token"]
    gid = g["grievance_id"]
    r1 = client.post(f"/api/grievances/{gid}/confirm", json={"citizen_token": token})
    assert r1.status_code == 200
    r2 = client.post(f"/api/grievances/{gid}/confirm", json={"citizen_token": token})
    assert r2.status_code == 409  # already confirmed


def test_complete_work_order_twice_idempotent(client):
    g = new_grievance(client)
    token = g["citizen_token"]
    gid = g["grievance_id"]
    client.post(f"/api/grievances/{gid}/confirm", json={"citizen_token": token})
    q = client.get("/api/officer/queue", headers=client.admin_headers).json()
    oid = q["work_orders"][0]["work_order_id"]
    r1 = client.post(f"/api/officer/work-orders/{oid}/complete", headers=client.admin_headers, json={"completion_note": "x" * 20})
    assert r1.status_code == 200
    r2 = client.post(f"/api/officer/work-orders/{oid}/complete", headers=client.admin_headers, json={"completion_note": "x" * 20})
    assert r2.status_code == 200
    assert r2.json().get("idempotent") is True


def test_dispute_blocks_completion_and_closure_until_resolved(client):
    g = new_grievance(client)
    token = g["citizen_token"]
    gid = g["grievance_id"]
    client.post(f"/api/grievances/{gid}/confirm", json={"citizen_token": token})
    # Citizen disputes (not fixed)
    r = client.post(f"/api/grievances/{gid}/feedback", json={"citizen_token": token, "fixed": False})
    assert r.json()["status"] == "REOPENED"
    # Open dispute blocks work-order completion (atomic dispute safeguard)
    q = client.get("/api/officer/queue", headers=client.admin_headers).json()
    oid = q["work_orders"][0]["work_order_id"]
    blocked = client.post(f"/api/officer/work-orders/{oid}/complete", headers=client.admin_headers, json={"completion_note": "x" * 20})
    assert blocked.status_code == 409
    # Citizen fixed=True still cannot auto-close while dispute is open
    r = client.post(f"/api/grievances/{gid}/feedback", json={"citizen_token": token, "fixed": True})
    assert not r.json()["auto_closed"]
    assert r.json()["policy_rule"] == "OPEN_DISPUTE"


# ---------------------------------------------------------------------------
# 8. Audit data privacy
# ---------------------------------------------------------------------------

def test_citizen_cannot_access_officer_audit(client):
    g = new_grievance(client)
    r = client.get("/api/officer/audit", headers={"X-Demo-Admin-Key": g["citizen_token"]})
    assert r.status_code == 401


def test_officer_audit_requires_session(client):
    r = client.get("/api/officer/audit")
    assert r.status_code == 401


def test_tracking_audit_reasons_are_redacted(client):
    g = new_grievance(client, category="C017", description="Contact me at 9876543210 or a@b.com")
    client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={"citizen_token": g["citizen_token"]})
    r = client.get(f"/api/grievances/{g['grievance_id']}", headers={"X-Citizen-Token": g["citizen_token"]})
    assert r.status_code == 200
    audit_text = str(r.json()["audit"])
    assert "9876543210" not in audit_text
    assert "a@b.com" not in audit_text


def test_no_audit_write_endpoint(client):
    r = client.put("/api/officer/audit", headers=client.admin_headers)
    assert r.status_code == 405  # method not allowed
    r = client.delete("/api/officer/audit", headers=client.admin_headers)
    assert r.status_code == 405


# ---------------------------------------------------------------------------
# 9. Case-memory restrictions
# ---------------------------------------------------------------------------

def test_case_memory_allows_non_protected_case(client):
    g = new_grievance(client, category="C028", description="Routine complaint about a wrong department assignment.")
    client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={"citizen_token": g["citizen_token"]})
    r = client.get(f"/api/officer/case-memory/{g['grievance_id']}", headers=client.admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["retrieval_mode"] in ("LEXICAL_BASELINE_NOT_VECTOR_RAG", "SEMANTIC_RAG")
    assert "supporting_cases" in data
    assert "is_semantic_rag" in data
    assert "retrieval_status" in data


def test_case_memory_blocks_sensitive_case(client):
    g = new_grievance(client, category="C017", description="Sensitive confidential issue.")
    client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={"citizen_token": g["citizen_token"]})
    r = client.get(f"/api/officer/case-memory/{g['grievance_id']}", headers=client.admin_headers)
    assert r.status_code == 403


def test_case_memory_blocks_identity_hiding_case(client):
    g = new_grievance(client, category="C030", description="Confidential medical-service access concern.")
    client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={"citizen_token": g["citizen_token"]})
    r = client.get(f"/api/officer/case-memory/{g['grievance_id']}", headers=client.admin_headers)
    assert r.status_code == 403


# ---------------------------------------------------------------------------
# Input validation: ID formats
# ---------------------------------------------------------------------------

def test_invalid_grievance_id_format_422(client):
    r = client.get("/api/grievances/NOT-A-VALID-ID", headers={"X-Citizen-Token": "token"})
    assert r.status_code == 422


def test_invalid_grievance_id_format_confirm_422(client):
    r = client.post("/api/grievances/bad-id/confirm", json={"citizen_token": "token"})
    assert r.status_code == 422


def test_invalid_order_id_format_422(client):
    r = client.post("/api/officer/work-orders/not-a-uuid/complete", headers=client.admin_headers, json={"completion_note": "x" * 20})
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# Brute-force rate limiter (unit-level)
# ---------------------------------------------------------------------------

def test_token_rate_limiter_blocks_after_threshold(client):
    gid = "NIV-RATELIMIT01"
    with sqlite3.connect(client.app.state.db_path) as db:
        db.executemany(
            "INSERT INTO auth_token_failure_attempts(grievance_id, failed_at) VALUES (?, ?)",
            [(gid, time.time())] * 50,
        )
    assert _is_token_rate_limited(client.app.state.db_path, gid) is True

    assert _is_token_rate_limited(client.app.state.db_path, "NIV-NONEXISTENT") is False


def test_token_rate_limiter_is_shared_by_app_instances(client):
    gid = "NIV-RATELIMIT03"
    db_path = client.app.state.db_path
    with sqlite3.connect(db_path) as db:
        db.executemany(
            "INSERT INTO auth_token_failure_attempts(grievance_id, failed_at) VALUES (?, ?)",
            [(gid, time.time())] * 50,
        )
    second_app = create_app(db_path)
    with TestClient(second_app):
        assert _is_token_rate_limited(second_app.state.db_path, gid) is True


def test_verify_token_rate_limited_returns_429(client):
    from fastapi import HTTPException
    gid = "NIV-RATELIMIT02"
    db_path = client.app.state.db_path
    with sqlite3.connect(db_path) as db:
        db.executemany(
            "INSERT INTO auth_token_failure_attempts(grievance_id, failed_at) VALUES (?, ?)",
            [(gid, time.time())] * 50,
        )
    with pytest.raises(HTTPException) as exc:
        verify_token(None, "token", grievance_id=gid, db_path=db_path)
    assert exc.value.status_code == 429


#--------------------------------------------------------------------------
# New: Agent execution tests
#--------------------------------------------------------------------------

def test_agent_confirm_complaint_missing_auth(client):
    """Agent confirm_complaint without authentication returns 401."""
    r = client.post('/api/agent/run', json={'action': 'confirm_complaint'})
    assert r.status_code == 401

def test_agent_get_case_status_missing_auth(client):
    """Agent get_case_status without authentication returns 401."""
    r = client.post('/api/agent/run', json={'action': 'get_case_status'})
    assert r.status_code == 401

def test_list_incident_members_admin_with_group(client):
    """List incident members after creating incident group and adding grievance."""
    # Create incident group (admin auth required)
    r = client.post('/api/incident-groups', json={'incident_id': 'INC-001', 'rationale': 'Test incident group'}, headers=client.admin_headers)
    assert r.status_code == 201, r.text
    # Add grievance to incident group
    g = new_grievance(client)
    payload = {'incident_id': 'INC-001', 'grievance_id': g['grievance_id']}
    assert client.post('/api/incident-members', json=payload, headers=client.admin_headers).status_code == 409
    with sqlite3.connect(client.app.state.db_path) as db:
        assert db.execute('SELECT COUNT(*) FROM incident_members').fetchone() == (0,)
    assert client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={'citizen_token': g['citizen_token']}).status_code == 200
    r = client.post('/api/incident-members', json={'incident_id': 'INC-001', 'grievance_id': g['grievance_id']}, headers=client.admin_headers)
    assert r.status_code == 201, r.text
    # List incident members
    r = client.get('/api/incident-members/INC-001', headers=client.admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert len(data['members']) >= 1

def test_create_notification_admin_valid(client):
    """Create notification with valid grievance_id and channel returns 201."""
    g = new_grievance(client)
    payload = {'grievance_id': g['grievance_id'], 'channel': 'web'}
    assert client.post('/api/notifications', json=payload, headers=client.admin_headers).status_code == 409
    with sqlite3.connect(client.app.state.db_path) as db:
        assert db.execute('SELECT COUNT(*) FROM notifications').fetchone() == (0,)
    assert client.post(f"/api/grievances/{g['grievance_id']}/confirm", json={'citizen_token': g['citizen_token']}).status_code == 200
    r = client.post('/api/notifications', json={'grievance_id': g['grievance_id'], 'channel': 'web'}, headers=client.admin_headers)
    assert r.status_code == 201, r.text

def test_invalid_agent_action_with_auth(client):
    """Agent run with invalid action returns 400 (bad request)."""
    r = client.post('/api/agent/run', json={'action': 'invalid_action'}, headers=client.admin_headers)
    assert r.status_code == 400, r.text  # Unknown action
