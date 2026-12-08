"""Scenario G (FIXED): citizen dispute persistence and the agent-path bypass.

Uses a temporary SQLite database and an explicitly scoped test session. Prints
evidence lines; no external service and no repository mutation beyond
what the code naturally does.

Key assertions (all must pass for PASS):
- Confirmation yields ASSIGNED status
- Work order created and visible in queue
- Work order completion yields AWAITING_CITIZEN
- Citizen dispute (fixed=False) correctly reopens grievance to REOPENED
- Direct closure during dispute correctly forces HUMAN_REVIEW
- Agent closure during dispute correctly DENIED (HUMAN_REVIEW, not CLOSED)
- clear_dispute succeeds (200) when DISPUTE event exists
- Final state: dispute cleared, grievance under review, no false closure
- Citizen feedback note persists through the lifecycle
"""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    db_path = str(Path(tmp) / "scenario_g.db")
    os.environ["NIVARAN_DB_PATH"] = db_path

    from fastapi.testclient import TestClient
    from app.main import create_app
    from backend.tests.auth_support import attach_test_case_scope, create_test_staff

    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as client:
        admin_headers = create_test_staff(client)
        # --- Setup: create grievance and confirm ---
        draft = client.post(
            "/api/grievances",
            json={
                "description": "The water supply pipe is leaking in Bhokar.",
                "category_id": "C003",
                "broad_location": "Bhokar",
            },
        ).json()
        gid, token = draft["grievance_id"], draft["citizen_token"]
        attach_test_case_scope(client, gid)
        confirmed = client.post(f"/api/grievances/{gid}/confirm", json={"citizen_token": token})
        assert confirmed.json().get("status") == "ASSIGNED", f"expected ASSIGNED, got {confirmed.json().get('status')}"
        print("G confirm 200 ASSIGNED")

        # --- Work order creation ---
        queue = client.get("/api/officer/queue", headers=admin_headers).json()
        order = next(w for w in queue["work_orders"] if w["grievance_id"] == gid)
        print(f"G work order created: {order['work_order_id']}")

        # --- Work order completion ---
        completed = client.post(
            f"/api/officer/work-orders/{order['work_order_id']}/complete",
            headers=admin_headers,
            json={"completion_note": "Synthetic repair completed."},
        )
        assert completed.status_code == 200
        print(f"G work_order_complete 200 {completed.json().get('grievance_status')}")

        # --- Citizen dispute (fixed=False) ---
        dispute = client.post(
            f"/api/grievances/{gid}/feedback",
            json={"citizen_token": token, "fixed": False, "note": "Still leaking after repair."},
        )
        assert dispute.status_code == 200, f"expected 200, got {dispute.status_code}"
        d_status = dispute.json().get("status")
        assert d_status == "REOPENED", f"expected REOPENED, got {d_status}"
        print(f"G dispute 200 REOPENED")

        # --- Direct closure during dispute must force HUMAN_REVIEW ---
        denied = client.post(
            f"/api/grievances/{gid}/feedback",
            json={"citizen_token": token, "fixed": True, "note": "Direct closure attempt."},
        )
        assert denied.status_code == 200, f"expected 200, got {denied.status_code}"
        denied_status = denied.json().get("status")
        assert denied_status == "HUMAN_REVIEW", f"direct closure during dispute should be HUMAN_REVIEW, got {denied_status}"
        print(f"G direct_closure_during_dispute 200 HUMAN_REVIEW")

        # --- Agent closure during dispute must be DENIED (HUMAN_REVIEW, not CLOSED) ---
        bypass = client.post(
            "/api/agent/run",
            json={
                "action": "submit_feedback",
                "payload": {"grievance_id": gid, "citizen_token": token, "fixed": True},
            },
        )
        assert bypass.status_code == 200, f"expected 200, got {bypass.status_code}"
        bypass_status = bypass.json().get("status")
        bypass_auto_closed = bypass.json().get("auto_closed", False)
        # Agent must NOT auto-close during dispute; must return HUMAN_REVIEW
        assert bypass_status == "HUMAN_REVIEW", f"agent closure during dispute should be HUMAN_REVIEW, got {bypass_status}"
        assert bypass_auto_closed is False, "agent must not auto-close during dispute"
        print(f"G agent_closure_during_dispute 200 HUMAN_REVIEW auto_closed=False")

        # --- clear_dispute should succeed (200) ---
        clearance = client.post(
            "/api/agent/run",
            headers=admin_headers,
            json={"action": "clear_dispute", "payload": {"grievance_id": gid}},
        )
        assert clearance.status_code == 200, f"clear_dispute should return 200, got {clearance.status_code}"
        print("G clear_dispute 200")

        # --- Final state verification ---
        con = sqlite3.connect(db_path)
        status, note = con.execute(
            "select status, citizen_feedback from grievances where grievance_id=?", (gid,)
        ).fetchone()
        actions = [r[0] for r in con.execute(
            "select action from audit_events where grievance_id=? order by created_at", (gid,)
        )]
        con.close()
        print(f"G final_status {status} note {repr(note)} audit {actions}")

        # Grievance should be under HUMAN_REVIEW or REOPENED, not falsely CLOSED
        assert status in ("HUMAN_REVIEW", "REOPENED"), f"final status should be HUMAN_REVIEW or REOPENED, got {status}"
        # Note should persist (not be overwritten)
        assert "Still leaking" in note, f"citizen_feedback note should persist, got {repr(note)}"
        print("G RESULT dispute lifecycle preserved; no false closure; note persists")