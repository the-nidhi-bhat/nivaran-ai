from contextlib import closing
from fastapi.testclient import TestClient
from app.db import connect
from app.main import create_app
from backend.tests.test_citizen_portal import register


def test_helper_authority_ends_at_confirmation(tmp_path):
    path = str(tmp_path / "assistance.db")
    with TestClient(create_app(path)) as client:
        owner = register(client, "represented-user")
        helper = register(client, "assisting-user")
        helper_id = client.get("/api/citizen/dashboard", headers=helper).json()["user_id"]
        grants = "/api/saathi/consents"
        grant = {"helper_user_id": helper_id, "accepted": True, "allow_clarification": True,
                 "minutes": 5, "language": "mr"}
        consent = client.post(grants, headers=owner, json=grant)
        assert consent.status_code == 201, consent.text
        url = grants + "/" + consent.json()["consent_id"]
        fields = {"description": "Synthetic assisted report of water damage.", "category_id": "C003", "broad_location": "Demo"}
        draft = client.post(url + "/draft", headers=helper, json={"action": "create", "fields": fields})
        assert draft.is_success, draft.text
        gid = draft.json()["grievance_id"]
        clarify = {"action": "clarify", "fields": {"description": "Updated synthetic report of water damage."}}
        assert client.post(url + "/draft", headers=helper, json=clarify).is_success
        assert client.post("/api/grievances/" + gid + "/confirm", headers=helper, json={}).status_code == 403
        assert client.get(url, headers=helper).status_code == 404
        history = client.get(url, headers=owner).json()
        assert [a["action"] for a in history["actions"]] == ["consent_v1_granted", "create", "clarify"]
        assert client.delete(url, headers=owner).is_success
        assert client.post(url + "/draft", headers=helper, json=clarify).status_code == 403
        assert client.post("/api/grievances/" + gid + "/confirm", headers=owner, json={}).is_success
        cid = client.post(grants, headers=owner, json=grant).json()["consent_id"]
        with closing(connect(path)) as con:
            con.execute("UPDATE saathi_grants_v1 SET expires='2000-01-01' WHERE id=?", (cid,))
            con.commit()
            assert con.execute("SELECT count(*) FROM saathi_actions_v1").fetchone()[0] == 5
        assert client.post(grants + "/" + cid + "/draft", headers=helper,
                           json={"action": "create", "fields": fields}).status_code == 403
