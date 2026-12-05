from fastapi.testclient import TestClient
from app.main import create_app
from backend.tests.test_citizen_portal import register, make_draft, BELAGAVI
from backend.tests.auth_support import create_test_staff


def test_unscripted_policy_shadow_and_replay(tmp_path):
    with TestClient(create_app(str(tmp_path / "shadow.db"))) as client:
        citizen = register(client, "challenge-citizen")
        admin = create_test_staff(client, role="regional_admin", scope=BELAGAVI)
        case = make_draft(client, citizen, description="Synthetic challenge: pressure drops at sunrise.", location=BELAGAVI)
        gid = case["grievance_id"]
        url = "/api/research/cases/" + gid + "/replay"
        before = client.get(url, headers=citizen).json()
        assert before["events"][0]["after_state"] == "DRAFT"
        scenario = {"category_id": "C003", "confidence": 1, "completed": True, "officer_verified": True}
        sim = "/api/research/policy-simulation"
        assert client.post(sim, headers=admin, json=scenario).json()["closure_allowed"] is False
        assert client.post(sim, headers=admin, json=dict(scenario, citizen_verified=True)).json()["closure_allowed"] is True
        assert client.post(sim, headers=admin, json=dict(scenario, category_id="unknown")).json()["routing_rule"] == "CATEGORY_UNKNOWN"
        assert client.get(url, headers=citizen).json() == before
        assert client.post("/api/grievances/" + gid + "/confirm", headers=citizen, json={}).is_success
        replay = client.get(url, params={"language": "mr"}, headers=citizen).json()
        assert replay["events"][-1]["before_state"] == "DRAFT"
        assert replay["events"][-1]["after_state"] == replay["status"] == "ASSIGNED"
