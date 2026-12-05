from contextlib import closing
from fastapi.testclient import TestClient
from app.db import connect
from app.main import create_app
from backend.tests.test_citizen_portal import register


def test_reset_revokes_all_sessions_and_consumes_code(tmp_path):
    path = str(tmp_path / "credentials.db")
    with TestClient(create_app(path)) as client:
        owner = register(client, "reset-owner")
        invalid = client.post("/api/auth/recover", json={"recovery_code": "private", "new_password": "invalid"})
        assert invalid.status_code == 422 and "private" not in invalid.text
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


def test_staff_reset_needs_enrolled_code_and_current_manager(tmp_path):
    from backend.tests.auth_support import create_test_staff
    from backend.tests.test_citizen_portal import BELAGAVI
    path = str(tmp_path / "staff.db")
    with TestClient(create_app(path)) as client:
        admin = create_test_staff(client, role="regional_admin", scope=BELAGAVI)
        unrelated = create_test_staff(client, role="regional_admin", scope=BELAGAVI)
        pwd = "synthetic staff password 123"
        staff = client.post("/api/auth/staff", headers=admin, json={
            "username":"recovery-staff","email":"recovery-staff@example.test","password":pwd,
            "role":"auditor","district_code":"527","authorized_district_code":"527"})
        assert staff.status_code == 201, staff.text
        uid = staff.json()["user"]["user_id"]
        token = client.post("/api/auth/login",json={"identifier":"recovery-staff","password":pwd}).json()["access_token"]
        headers = {"Authorization":"Bearer "+token}
        def enroll():
            return client.post("/api/auth/recovery-code", headers=headers, json={"password":pwd}).json()["recovery_code"]
        code = enroll()
        reset = {"recovery_code":code, "new_password":"synthetic replacement password 711"}
        assert client.post("/api/auth/recover", json=reset).status_code == 401
        approve = f"/api/auth/staff/{uid}/authorize-recovery"
        assert client.post(approve, headers=unrelated).status_code == 403
        assert client.post(approve, headers=admin).is_success
        with closing(connect(path)) as con:
            con.execute("UPDATE recovery_codes_v1 SET expires=0 WHERE owner=?", (uid,))
            con.commit()
        assert client.post("/api/auth/recover", json=reset).status_code == 401
        reset["recovery_code"] = enroll()
        assert client.post(approve, headers=admin).is_success
        assert client.post("/api/auth/recover", json=reset).is_success
        assert client.get("/api/auth/sessions", headers=headers).status_code == 401
