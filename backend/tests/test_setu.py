from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import create_app
from backend.tests.test_citizen_portal import register


def test_atomic_replay_and_resume(tmp_path):
    path = str(tmp_path / "setu.db")
    draft = str(uuid4())
    def op(action, version, **kwargs):
        return dict(operation_id=str(uuid4()), draft_id=draft, action=action, expected_version=version, **kwargs)
    create = op("create", 0, fields={"description": "Synthetic offline water issue", "category_id": "C003", "broad_location": "Demo"})
    edit = op("edit", 1, fields={"description": "Updated offline water pressure issue."})
    with TestClient(create_app(path)) as client:
        headers = register(client, "offline-owner")
        other = register(client, "offline-other")
        def send(operation):
            r = client.post("/api/setu/sync", json={"operations": [operation]}, headers=headers)
            assert r.is_success, r.text
            return r.json()["operations"][0]
        assert send(edit)["state"] == "pending"
        with ThreadPoolExecutor(2) as pool:
            receipts = list(pool.map(send, [create, create]))
        assert receipts[0] == receipts[1]
        assert receipts[0]["state"] == "accepted"
        assert send(dict(create, fields={}))["state"] == "conflict"
        assert send(edit)["version"] == 2
        assert send(op("edit", 1, fields=edit["fields"]))["state"] == "conflict"
        assert send(op("confirm", 2))["state"] == "rejected"
        confirm = op("confirm", 2, citizen_confirmed=True)
        receipt = send(confirm)
        assert receipt["state"] == "accepted"
    with TestClient(create_app(path)) as client:
        assert send(confirm) == receipt
        url = "/api/setu/receipts/" + confirm["operation_id"]
        recovered = client.get(url, headers=headers).json()
        assert recovered["receipt_id"] == receipt["receipt_id"]
        assert "citizen_token" not in recovered
        assert client.get(url, headers=other).status_code == 404
