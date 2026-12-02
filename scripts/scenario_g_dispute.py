"""Scenario G evidence: citizen dispute persistence and the agent-path bypass.

Uses a temporary SQLite database and a random demo admin key. Prints evidence
lines; no external service and no repository mutation.
"""
from __future__ import annotations

import os
import sqlite3
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    db_path = str(Path(tmp) / "scenario_g.db")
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
                "description": "The water supply pipe is leaking in Bhokar.",
                "category_id": "C003",
                "broad_location": "Bhokar",
            },
        ).json()
        gid, token = draft["grievance_id"], draft["citizen_token"]
        confirmed = client.post(f"/api/grievances/{gid}/confirm", json={"citizen_token": token})
        print("G confirm", confirmed.status_code, confirmed.json().get("status"))
        assert confirmed.json().get("status") == "ASSIGNED"

        queue = client.get("/api/officer/queue", headers=admin).json()
        order = next(w for w in queue["work_orders"] if w["grievance_id"] == gid)
        completed = client.post(
            f"/api/officer/work-orders/{order['work_order_id']}/complete",
            headers=admin,
            json={"completion_note": "Synthetic repair completed."},
        )
        print("G work_order_complete", completed.status_code, completed.json().get("grievance_status"))

        dispute = client.post(
            f"/api/grievances/{gid}/feedback",
            json={"citizen_token": token, "fixed": False, "note": "Still leaking after repair."},
        )
        print("G dispute", dispute.status_code, dispute.json().get("status"))
        assert dispute.json().get("status") == "REOPENED"

        denied = client.post(
            f"/api/grievances/{gid}/feedback",
            json={"citizen_token": token, "fixed": True, "note": "Direct closure attempt."},
        )
        print("G direct_closure_during_dispute", denied.status_code, denied.json().get("status"))

        bypass = client.post(
            "/api/agent/run",
            headers=admin,
            json={
                "action": "submit_feedback",
                "payload": {"grievance_id": gid, "citizen_token": token, "fixed": True},
            },
        )
        print("G agent_closure_during_dispute", bypass.status_code, bypass.json().get("status"), bypass.json().get("auto_closed"))

        clearance = client.post(
            "/api/agent/run",
            headers=admin,
            json={"action": "clear_dispute", "payload": {"grievance_id": gid}},
        )
        print("G clear_dispute", clearance.status_code)

        con = sqlite3.connect(db_path)
        status, note = con.execute(
            "select status, citizen_feedback from grievances where grievance_id=?", (gid,)
        ).fetchone()
        actions = [r[0] for r in con.execute(
            "select action from audit_events where grievance_id=? order by created_at", (gid,)
        )]
        con.close()
        print("G final_status", status, "note", repr(note), "audit", actions)
