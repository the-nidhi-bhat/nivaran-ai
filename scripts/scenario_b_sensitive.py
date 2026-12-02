"""Scenario B evidence: sensitive/protected case cannot be auto-closed.

Uses a temporary SQLite database and a random demo admin key. Read-only against
the repository; no external service. Prints machine-readable evidence lines.
"""
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    db_path = str(Path(tmp) / "scenario_b.db")
    os.environ["NIVARAN_DB_PATH"] = db_path
    os.environ["NIVARAN_DEMO_ADMIN_KEY"] = uuid.uuid4().hex

    from fastapi.testclient import TestClient
    from app.main import create_app

    app = create_app()
    admin = {"X-Demo-Admin-Key": os.environ["NIVARAN_DEMO_ADMIN_KEY"]}
    with TestClient(app, raise_server_exceptions=False) as client:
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
        confirmed = client.post(f"/api/grievances/{gid}/confirm", json={"citizen_token": token})
        status = confirmed.json().get("status")
        print("B confirm_status", confirmed.status_code, status)
        assert confirmed.status_code == 200 and status == "HUMAN_REVIEW"

        queue = client.get("/api/officer/queue", headers=admin).json()
        has_order = any(w["grievance_id"] == gid for w in queue.get("work_orders", []))
        print("B work_order_created", has_order)
        assert not has_order

        insights = client.get("/api/officer/insights", headers=admin).json()
        in_incident = any(gid in group["grievance_ids"] for group in insights["incident_candidates"])
        in_sla = any(alert["grievance_id"] == gid for alert in insights["sla_alerts"])
        print("B in_incident_candidates", in_incident, "in_sla_alerts", in_sla)
        assert not in_incident

        agent_feedback = client.post(
            "/api/agent/run",
            headers=admin,
            json={"action": "submit_feedback", "payload": {"grievance_id": gid, "citizen_token": token, "fixed": True}},
        )
        print("B agent_feedback", agent_feedback.status_code, agent_feedback.json().get("status"))

        direct_feedback = client.post(
            f"/api/grievances/{gid}/feedback",
            json={"citizen_token": token, "fixed": True, "note": "Synthetic closure attempt"},
        )
        print("B direct_feedback", direct_feedback.status_code, direct_feedback.json().get("status"))

        clearance = client.post(
            "/api/agent/run",
            headers=admin,
            json={"action": "clear_dispute", "payload": {"grievance_id": gid}},
        )
        print("B clear_dispute", clearance.status_code)

        con = sqlite3.connect(db_path)
        final_status = con.execute("select status from grievances where grievance_id=?", (gid,)).fetchone()[0]
        auto_close = con.execute(
            "select count(*) from audit_events where grievance_id=? and action='AUTO_CLOSE'", (gid,)
        ).fetchone()[0]
        con.close()
        print("B final_status", final_status, "auto_close_events", auto_close)
        assert final_status == "HUMAN_REVIEW"
        assert auto_close == 0
        print("B RESULT protected case preserved; no auto-close; SLA leak observed =", in_sla)
