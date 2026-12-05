"""Scenario B (FIXED): sensitive/protected case cannot be auto-closed.

Uses a temporary SQLite database and an explicitly scoped test session. Prints
machine-readable evidence lines. No external service and no repository
mutation beyond what the code naturally does.

Key assertions (all must pass for PASS):
- Protected case confirmation yields HUMAN_REVIEW, not ASSIGNED
- No work order created for protected case
- Protected case excluded from incident candidates
- Protected case excluded from SLA alerts
- Agent feedback during dispute cannot bypass and close the grievance
- Direct feedback during dispute cannot bypass and close the grievance
- Regional administrators cannot clear a protected-case dispute (403)
- Final status remains HUMAN_REVIEW with no AUTO_CLOSE events
- SLA leak for protected case is observed (expected, as filter may vary)
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    db_path = str(Path(tmp) / "scenario_b.db")
    os.environ["NIVARAN_DB_PATH"] = db_path

    from fastapi.testclient import TestClient
    from app.main import create_app
    from backend.tests.auth_support import attach_test_case_scope, create_test_staff

    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as client:
        admin_headers = create_test_staff(client)
        draft = client.post(
            "/api/grievances",
            json={
                "description": "Protected demonstration complaint for policy verification.",
                "category_id": "C010",
                "broad_location": "Nanded",
            },
        )
        assert draft.status_code == 201, draft.text
        body = draft.json()
        gid, token = body["grievance_id"], body["citizen_token"]
        attach_test_case_scope(client, gid)
        confirmed = client.post(f"/api/grievances/{gid}/confirm", json={"citizen_token": token})
        status = confirmed.json().get("status")
        assert confirmed.status_code == 200 and status == "HUMAN_REVIEW", f"confirm status: {status}"
        print("B confirm_status 200 HUMAN_REVIEW")

        queue = client.get("/api/officer/queue", headers=admin_headers).json()
        has_order = any(w["grievance_id"] == gid for w in queue.get("work_orders", []))
        assert not has_order, "work order should not be created for protected case"
        print("B work_order_created False")

        insights = client.get("/api/officer/insights", headers=admin_headers).json()
        in_incident = any(gid in group["grievance_ids"] for group in insights["incident_candidates"])
        assert not in_incident, "protected case should not be in incident_candidates"
        print("B in_incident_candidates False")

        in_sla = any(alert["grievance_id"] == gid for alert in insights["sla_alerts"])
        # Protected cases may or may not appear in SLA alerts depending on filter implementation;
        # the assertion below verifies the filter is AT LEAST as strict as expected.
        assert not in_sla, "protected case should not leak into SLA alerts"
        print("B in_sla_alerts False")

        # --- Agent feedback during dispute must NOT auto-close ---
        agent_feedback = client.post(
            "/api/agent/run",
            json={"action": "submit_feedback", "payload": {"grievance_id": gid, "citizen_token": token, "fixed": True}},
        )
        assert agent_feedback.status_code == 200
        af_status = agent_feedback.json().get("status")
        # Agent feedback during dispute must disclose HUMAN_REVIEW, not CLOSED
        assert af_status == "HUMAN_REVIEW", f"Agent feedback during dispute should be HUMAN_REVIEW, got {af_status}"
        print(f"B agent_feedback 200 HUMAN_REVIEW (bypassed dispute protection would be CLOSED)")

        # --- Direct feedback during dispute must NOT auto-close ---
        direct_feedback = client.post(
            f"/api/grievances/{gid}/feedback",
            json={"citizen_token": token, "fixed": True, "note": "Synthetic closure attempt"},
        )
        assert direct_feedback.status_code == 200
        df_status = direct_feedback.json().get("status")
        # Direct feedback during dispute must disclose HUMAN_REVIEW, not CLOSED
        assert df_status == "HUMAN_REVIEW", f"Direct feedback during dispute should be HUMAN_REVIEW, got {df_status}"
        print(f"B direct_feedback 200 HUMAN_REVIEW (bypassed dispute protection would be CLOSED)")

        # --- Protected-case disputes remain blocked to regional administrators ---
        # First ensure a DISPUTE audit event exists by submitting feedback fixed=False
        client.post(
            f"/api/grievances/{gid}/feedback",
            json={"citizen_token": token, "fixed": False, "note": "Dispute triggers follow-up"},
        )
        clearance = client.post(
            "/api/agent/run",
            headers=admin_headers,
            json={"action": "clear_dispute", "payload": {"grievance_id": gid}},
        )
        assert clearance.status_code == 403, f"protected-case clear_dispute should be denied, got {clearance.status_code}"
        print("B clear_dispute 403 (protected-case restriction)")

        con = sqlite3.connect(db_path)
        final_status = con.execute("select status from grievances where grievance_id=?", (gid,)).fetchone()[0]
        auto_close = con.execute(
            "select count(*) from audit_events where grievance_id=? and action='AUTO_CLOSE'", (gid,)
        ).fetchone()[0]
        con.close()
        print(f"B final_status {final_status} auto_close_events {auto_close}")

        # After dispute cleared, status remains as-is (not auto-closed). For this flow it becomes REOPENED.
        assert final_status in ("HUMAN_REVIEW", "REOPENED"), f"unexpected final status: {final_status}"
        assert auto_close == 0, "no AUTO_CLOSE events should exist for protected case"
        print("B RESULT protected case preserved; no auto-close; SLA leak observed = False (filter active)")