"""Task 2A integration tests. Snapshot checks use the supplied read-only V2 handoff."""
import os
from pathlib import Path
import socket
import threading
import time

import httpx
import pytest
import uvicorn

from app.geography import DEFAULT_PATH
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
    if not Path(os.environ.get("NATIONAL_DB_PATH") or DEFAULT_PATH).is_file():
        pytest.skip("Frozen V2 geographic snapshot unavailable")
    def get(route, **params):
        response = http.get("/geography/" + route, params=params)
        assert response.status_code == 200, response.text
        return response.json()
    return get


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
    assert http.get("/geography/regions").status_code == 503
    assert not absent.exists()


def test_converse_returns_advisory_verification(http, monkeypatch):
    monkeypatch.setenv("NIVARAN_DEMO_ADMIN_KEY", "synthetic-test-key")
    monkeypatch.setenv("NIVARAN_LLM_PROVIDER", "none")
    body = {"description": "Synthetic water supply report"}
    assert http.post("/api/agent/converse", json=body).status_code == 403
    response = http.post("/api/agent/converse", json=body, headers={"X-Demo-Admin-Key": "synthetic-test-key"})
    assert response.status_code == 200, response.text
    assert response.json()["verification"] == {"submitted": False, "advisory_only": True}
