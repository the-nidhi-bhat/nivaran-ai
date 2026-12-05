from contextlib import closing
from fastapi.testclient import TestClient
from app.db import connect
from app.main import create_app
from backend.tests.test_citizen_portal import register


def test_reset_revokes_all_sessions_and_consumes_code(tmp_path):
    path = str(tmp_path / "credentials.db")
    with TestClient(create_app(path)) as client:
        owner = register(client, "reset-owner")
        old = {"identifier": "reset-owner", "password": "correct horse battery staple 42"}
        second = client.post("/api/auth/login", json=old).json()["access_token"]
        assert len(client.get("/api/auth/sessions", headers=owner).json()["sessions"]) == 2
        issued = client.post("/api/auth/recovery-code", headers=owner, json={"password": old["password"]})
        assert issued.is_success, issued.text
        code = issued.json()["recovery_code"]
        with closing(connect(path)) as con:
            assert code not in str(tuple(con.execute("SELECT * FROM recovery_codes_v1").fetchone()))
        reset = {"recovery_code": code, "new_password": "fresh replacement password 25"}
        assert client.post("/api/auth/recover", json=reset).is_success
        assert client.post("/api/auth/recover", json=reset).status_code == 401
        for headers in (owner, {"Authorization": "Bearer " + second}):
            assert client.get("/api/auth/sessions", headers=headers).status_code == 401
        assert client.post("/api/auth/login", json=old).status_code == 401
        new = client.post("/api/auth/login", json=dict(old, password=reset["new_password"]))
        assert new.is_success
        headers = {"Authorization": "Bearer " + new.json()["access_token"]}
        assert client.post("/api/auth/password", headers=headers,
                           json={"password": reset["new_password"], "new_password": "another valid password 123"}).is_success
        assert client.get("/api/auth/sessions", headers=headers).status_code == 401
