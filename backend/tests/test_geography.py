"""Geography API tests for the portable demo and optional operator snapshots."""
from contextlib import closing
import socket
import sqlite3
import threading
import time

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from app.db import connect
from app.demo_geography import build_demo_geography
from app import geography as geography_module
from app.geography import database as geography_database
from app.main import create_app


@pytest.fixture(scope="module")
def http(tmp_path_factory):
    directory = tmp_path_factory.mktemp("geographic-http")
    app = create_app(str(directory / "synthetic.sqlite3"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 45
            while not server.started:
                assert thread.is_alive() and time.monotonic() < deadline
                time.sleep(0.05)
            with httpx.Client(base_url=f"http://127.0.0.1:{sock.getsockname()[1]}", timeout=30,
                              trust_env=False) as client:
                yield client
        finally:
            server.should_exit = True
            thread.join(30)
            assert not thread.is_alive()


@pytest.fixture
def geo(http):
    status = http.get("/health").json()["geography"]
    if status["mode"] != "operator_override" or status["connection_status"] != "connected":
        pytest.skip("Full operator-supplied geography snapshot unavailable")
    def get(route, **params):
        response = http.get("/geography/" + route, params=params)
        assert response.status_code == 200, response.text
        return response.json()
    return get


@pytest.fixture
def demo_geo(http):
    status = http.get("/health").json()["geography"]
    if status["mode"] != "synthetic_demo":
        pytest.skip("The configured operator snapshot is active")
    assert status["connection_status"] == "connected"
    assert status["scope"] == "synthetic_nanded_district_demonstration"
    return http


def test_demo_snapshot_build_is_reproducible(tmp_path):
    first = build_demo_geography(tmp_path / "first.sqlite3")
    second = build_demo_geography(tmp_path / "second.sqlite3")
    assert first["sha256"] == second["sha256"]
    assert first["row_counts"] == second["row_counts"]
    assert first["size_bytes"] <= 1024 * 1024
    assert first["total_rows"] == 15


def test_startup_generates_missing_demo_snapshot(tmp_path, monkeypatch):
    snapshot = tmp_path / "data" / "demo.sqlite3"
    monkeypatch.delenv("NATIONAL_DB_PATH", raising=False)
    monkeypatch.setattr(geography_module, "DEFAULT_PATH", snapshot)
    with TestClient(create_app(str(tmp_path / "application.sqlite3"))) as client:
        assert snapshot.is_file()
        status = client.get("/health").json()["geography"]
    assert status["mode"] == "synthetic_demo"
    assert status["connection_status"] == "connected"


def test_demo_endpoints_and_safe_geography_resolution(demo_geo):
    client = demo_geo
    status = client.get("/health").json()["geography"]
    assert status == {
        "mode": "synthetic_demo",
        "scope": "synthetic_nanded_district_demonstration",
        "connection_status": "connected",
        "read_only": True,
        "required_table_count": 10,
    }

    region = client.get("/geography/regions").json()["regions"][0]
    assert client.get(f"/geography/regions/{region['official_code']}").status_code == 200
    assert client.get("/geography/districts").json()["pagination"]["total"] == 1
    district = client.get("/geography/districts/NANDED-DEMO")
    assert district.status_code == 200
    assert district.json()["region_name"] == region["name_en"]
    assert client.get(
        f"/geography/states/{region['official_code']}/districts"
    ).json()["pagination"]["total"] == 1
    assert client.get(
        f"/geography/states/{region['official_code']}/subdistricts"
    ).json()["pagination"]["total"] == 1
    subdistrict = client.get("/geography/subdistricts/HADGAON-DEMO")
    assert subdistrict.status_code == 200
    assert client.get(
        "/geography/districts/NANDED-DEMO/subdistricts"
    ).json()["pagination"]["total"] == 1
    assert client.get("/geography/subdistricts").json()["pagination"]["total"] == 1
    assert client.get("/geography/localities").json()["pagination"]["total"] == 3
    locality = client.get("/geography/localities/VILLAGE:DEMO-001")
    assert locality.status_code == 200
    assert client.get(
        f"/geography/states/{region['official_code']}/localities"
    ).json()["pagination"]["total"] == 3
    assert client.get(
        "/geography/subdistricts/HADGAON-DEMO/localities"
    ).json()["pagination"]["total"] == 2
    assert client.get("/geography/municipalities", params={"district_code": "NANDED-DEMO"}).json()[
        "pagination"
    ]["total"] == 1
    assert client.get("/geography/ulb-wards").json()["pagination"]["total"] == 1
    assert client.get("/geography/ulb-wards/WARD:DEMO-001").status_code == 200
    assert client.get("/geography/pri-bodies").json()["pagination"]["total"] == 1
    assert client.get("/geography/pri-bodies/PRI:DEMO-001").status_code == 200
    assert client.get("/geography/village-mappings").json()["pagination"]["total"] == 1
    assert client.get("/geography/village-mappings/VILLAGE:DEMO-001").json()[
        "village_mappings"
    ][0]["pri_code"] == "PRI:DEMO-001"
    assert client.get("/geography/pin-mappings").json()["pagination"]["total"] == 2
    assert client.get("/geography/pin-mappings/000001").json()["pagination"]["total"] == 2
    assert client.get(
        "/geography/search", params={"query": "NANDED-DEMO", "entity_type": "district"}
    ).json()["pagination"]["total"] == 1
    hierarchy = client.get("/geography/hierarchy/VILLAGE:DEMO-001").json()
    assert hierarchy["resolution"] == "resolved"
    assert hierarchy["hierarchy"]["district"]["code"] == "NANDED-DEMO"

    valid = client.post(
        "/geography/validate-incident-location",
        params={"district_code": "NANDED-DEMO", "locality_code": "VILLAGE:DEMO-001"},
    ).json()
    assert valid["valid"] is True
    assert valid["operationally_authorized"] is False
    quarantined = client.post(
        "/geography/validate-incident-location",
        params={"district_code": "NANDED-DEMO", "locality_code": "VILLAGE:DEMO-QUARANTINED"},
    ).json()
    assert quarantined["valid"] is False
    assert quarantined["reason"] == "QUARANTINED"
    mismatch = client.post(
        "/geography/validate-incident-location",
        params={"district_code": "UNKNOWN-DISTRICT", "locality_code": "VILLAGE:DEMO-001"},
    ).json()
    assert mismatch["valid"] is False
    assert mismatch["reason"] == "UNKNOWN_LOCATION"
    assert client.get("/geography/districts/UNKNOWN-DISTRICT").status_code == 404
    assert client.get("/geography/search", params={"query": "not in demo scope"}).json()[
        "pagination"
    ]["total"] == 0

    dependency = iter(geography_database())
    connection = next(dependency)
    try:
        assert connection.execute("PRAGMA query_only").fetchone()[0] == 1
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM districts")
    finally:
        dependency.close()


def test_routine_grievance_routes_with_demo_geography(tmp_path, monkeypatch):
    monkeypatch.delenv("NATIONAL_DB_PATH", raising=False)
    db_path = tmp_path / "routine-demo.sqlite3"
    with TestClient(create_app(str(db_path))) as client:
        categories = client.get("/api/categories").json()
        routine_category = next(
            category
            for category in categories
            if not category["sensitive"] and not category["identity_hiding"]
        )
        draft = client.post(
            "/api/grievances",
            json={
                "description": "Synthetic demo water service interruption.",
                "category_id": routine_category["category_id"],
                "broad_location": "Demo village",
                "district_code": "NANDED-DEMO",
                "subdistrict_code": "HADGAON-DEMO",
                "locality_code": "VILLAGE:DEMO-001",
            },
        )
        assert draft.status_code == 201, draft.text
        assert draft.json()["jurisdiction_status"] == "RESOLVED"
        confirmed = client.post(
            f"/api/grievances/{draft.json()['grievance_id']}/confirm",
            json={"citizen_token": draft.json()["citizen_token"]},
        )
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["status"] == "ASSIGNED"
        assert confirmed.json()["work_order_created"] is True

    with closing(connect(str(db_path))) as connection:
        grievance = connection.execute(
            "SELECT status FROM grievances WHERE grievance_id=?",
            (draft.json()["grievance_id"],),
        ).fetchone()
        work_orders = connection.execute(
            "SELECT count(*) FROM work_orders WHERE grievance_id=?",
            (draft.json()["grievance_id"],),
        ).fetchone()[0]
    assert grievance["status"] == "ASSIGNED"
    assert work_orders == 1


def test_live_hierarchy_and_pages(geo):
    for name, kind, state, district in [
        ("Belagavi", "district", "Karnataka", "Belagavi"),
        ("Gokak", "subdistrict", "Karnataka", "Belagavi"),
        ("Nanded", "district", "Maharashtra", "Nanded"),
    ]:
        chain = geo("hierarchy/" + name, entity_type=kind)["hierarchy"]
        assert chain["region"]["name_en"] == state and chain["district"]["name_en"] == district
        assert chain[kind]["name_en"] == name
    assert geo("hierarchy/Nanded")["resolution"] == "ambiguous"
    first = geo("search", query="Gokak", limit=1)
    second = geo("search", query="Gokak", limit=1, page=2)
    assert first["pagination"]["total"] == second["pagination"]["total"] > 1
    assert first["results"][0]["geo_id"] != second["results"][0]["geo_id"]
    state = geo("hierarchy/Belagavi", entity_type="district")["hierarchy"]["region"]["code"]
    for kind in ("districts", "subdistricts", "localities"):
        assert geo(f"states/{state}/{kind}", limit=2)["pagination"]["returned"] == 2
    assert geo("districts/527/subdistricts", limit=1)["subdistricts"][0]["district_code"] == "527"
    assert geo("subdistricts/5436/localities", limit=1)["localities"][0]["subdistrict_ref"] == 1004578


def test_hierarchy_ignores_list_pagination(geo, http):
    geo("hierarchy/Belagavi", entity_type="district")  # Skip when the frozen snapshot is absent.
    for params in ({"page": 2}, {"limit": 1}):
        response = http.get("/geography/hierarchy/Belagavi",
                            params={"entity_type": "district", **params})
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["resolution"] == "resolved"
        assert body["hierarchy"]["region"]["name_en"] == "Karnataka"
        assert body["hierarchy"]["district"]["name_en"] == "Belagavi"


def test_live_reference_collections_and_details(geo):
    for route, key, code in [
        ("regions", "regions", "official_code"), ("districts", "districts", "district_code"),
        ("subdistricts", "subdistricts", "subdistrict_code"), ("localities", "localities", "locality_code"),
        ("ulb-wards", "ulb_wards", "ward_code"), ("pri-bodies", "pri_local_bodies", "pri_code"),
        ("village-mappings", "village_mappings", "village_code"),
    ]:
        item = geo(route, limit=1)[key][0]
        result = geo(f"{route}/{item[code]}")
        if route == "village-mappings":
            result = result[key][0]
        assert result[code] == item[code]
    town = geo("municipalities", district_code="527", limit=1)["municipalities"][0]
    assert town["area_type"].startswith("ULB_")
    for ward in geo("ulb-wards", locality_geo_id=town["geo_id"])["ulb_wards"]:
        assert ward["locality_geo_id"] == town["geo_id"]
    assert geo("pin-mappings", pincode="431601", limit=2)["pincode_mappings"]
    assert all(r["pincode"] == "431601" for r in geo("pin-mappings/431601")["pincode_mappings"])


def test_invalid_and_unresolved(http, geo):
    for route in ("districts/bad", "states/bad/districts", "hierarchy/no-such-administrative-place"):
        assert http.get("/geography/" + route).status_code == 404
    for route in ("regions?limit=0", "districts?page=-1", "search?query=x&limit=101", "pin-mappings/123"):
        assert http.get("/geography/" + route).status_code == 422
    loc = geo("subdistricts/5436/localities", limit=1)["localities"][0]["locality_code"]
    for district, locality, valid in [("527", loc, True), ("485", loc, False), ("527", "BAD", False),
                                      ("527", "ULB:248466", False), ("bad", None, False)]:
        params = {"district_code": district}
        if locality:
            params["locality_code"] = locality
        response = http.post("/geography/validate-incident-location", params=params)
        assert response.status_code == 200
        assert response.json()["valid"] is valid
        assert response.json()["operationally_authorized"] is False


def test_missing_snapshot(http, tmp_path, monkeypatch):
    absent = tmp_path / "missing.db"
    monkeypatch.setenv("NATIONAL_DB_PATH", str(absent))
    response = http.get("/geography/regions")
    assert response.status_code == 503
    assert response.json()["detail"] == "Geographic reference configuration is invalid"
    status = http.get("/health").json()["geography"]
    assert status["mode"] == "operator_override"
    assert status["scope"] == "operator_supplied"
    assert status["connection_status"] == "configuration_error"
    assert not absent.exists()


def test_empty_explicit_override_does_not_fall_back(http, monkeypatch):
    monkeypatch.setenv("NATIONAL_DB_PATH", "")
    response = http.get("/geography/regions")
    assert response.status_code == 503
    assert http.get("/health").json()["geography"]["connection_status"] == "configuration_error"


def test_valid_operator_override_is_used_read_only(tmp_path, http, monkeypatch):
    override = tmp_path / "operator-demo.sqlite3"
    build_demo_geography(override)
    monkeypatch.setenv("NATIONAL_DB_PATH", str(override))
    status = http.get("/health").json()["geography"]
    assert status["mode"] == "operator_override"
    assert status["scope"] == "operator_supplied"
    assert status["connection_status"] == "connected"
    assert http.get("/geography/districts/NANDED-DEMO").status_code == 200
    with closing(sqlite3.connect(override)) as connection:
        rows = connection.execute("SELECT count(*) FROM districts").fetchone()[0]
    assert rows == 1


def test_incompatible_explicit_override_is_reported(tmp_path, http, monkeypatch):
    invalid = tmp_path / "incompatible.sqlite3"
    with closing(sqlite3.connect(invalid)) as connection:
        connection.execute("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)")
        connection.commit()
    monkeypatch.setenv("NATIONAL_DB_PATH", str(invalid))
    response = http.get("/geography/regions")
    assert response.status_code == 503
    assert http.get("/health").json()["geography"]["connection_status"] == "configuration_error"


def test_converse_rejects_demo_key_authorization_bypass(http, monkeypatch):
    monkeypatch.setenv("NIVARAN_LLM_PROVIDER", "none")
    body = {"description": "Synthetic water supply report"}
    response = http.post(
        "/api/agent/converse",
        json=body,
        headers={"X-Demo-Admin-Key": "synthetic-test-key"},
    )
    assert response.status_code == 401, response.text
