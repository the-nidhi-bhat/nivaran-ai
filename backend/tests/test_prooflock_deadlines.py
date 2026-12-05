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
    future = main.now() + timedelta(days=3)
    monkeypatch.setattr(main, "now", lambda: future)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setenv("NIVARAN_SLA_AUTO_SCAN_INTERVAL", "900")
    for _ in range(2):
        with TestClient(main.create_app(path)) as client:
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
