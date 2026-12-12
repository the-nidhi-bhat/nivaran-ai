"""Geography API tests for the portable demo and optional operator snapshots."""
from contextlib import closing
import gc
import hashlib
import os
import socket
import sqlite3
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient
from fastapi import HTTPException

from app.db import connect
from app.demo_geography import build_demo_geography
from app import geography as geography_module
from app.authorization import resolve_geographic_scope
from app.geography import database as geography_database
from app.main import create_app
from backend.tests.auth_support import create_test_staff
from backend.tests.test_citizen_portal import register


def build_full_shape_compatibility_fixture(path: Path) -> None:
    """Create an independent compact fixture matching the operator schema shape."""
    with closing(sqlite3.connect(path)) as con:
        con.executescript(
            """
            PRAGMA foreign_keys=ON;
            CREATE TABLE regions(
                geo_id INTEGER PRIMARY KEY, region_type TEXT, iso_code TEXT,
                name_en TEXT, name_local TEXT, official_code TEXT,
                active INTEGER NOT NULL, country_ref INTEGER
            );
            CREATE TABLE districts(
                geo_id INTEGER PRIMARY KEY, district_code TEXT, region_ref INTEGER,
                name_en TEXT, name_local TEXT, official_code TEXT, active INTEGER NOT NULL
            );
            CREATE TABLE subdistricts(
                geo_id INTEGER PRIMARY KEY, subdistrict_code TEXT, district_code TEXT,
                district_ref INTEGER, name_en TEXT, name_local TEXT,
                official_code TEXT, active INTEGER NOT NULL
            );
            CREATE TABLE localities(
                geo_id INTEGER PRIMARY KEY, locality_code TEXT, district_ref INTEGER,
                subdistrict_ref INTEGER, name_en TEXT, name_local TEXT, area_type TEXT,
                active INTEGER NOT NULL
            );
            CREATE TABLE ulb_wards(
                ward_code TEXT PRIMARY KEY, ward_number TEXT, ward_name TEXT,
                local_body_code TEXT, locality_geo_id INTEGER, state_code TEXT,
                region_ref INTEGER, active INTEGER NOT NULL, source_id TEXT
            );
            CREATE TABLE pri_local_bodies(
                pri_code TEXT PRIMARY KEY, lgd_code TEXT, name_en TEXT, name_local TEXT,
                pri_type_code TEXT, pri_type_name TEXT, pri_level TEXT, parent_pri_code TEXT,
                district_code TEXT, district_ref INTEGER, state_code TEXT, region_ref INTEGER,
                active INTEGER NOT NULL, source_id TEXT
            );
            CREATE TABLE gp_village_mappings(
                village_code TEXT PRIMARY KEY, village_geo_id INTEGER, pri_code TEXT,
                pri_name TEXT, subdistrict_code TEXT, district_code TEXT,
                state_code TEXT, source_id TEXT
            );
            CREATE TABLE pincode_mappings(
                pincode TEXT NOT NULL, entity_type TEXT NOT NULL, entity_code TEXT NOT NULL,
                state_code TEXT, district_code TEXT, source_id TEXT,
                PRIMARY KEY(pincode, entity_type, entity_code)
            );
            CREATE TABLE locality_district_mappings(
                locality_geo_id INTEGER NOT NULL, district_geo_id INTEGER NOT NULL,
                relationship_type TEXT NOT NULL, source_id TEXT, active INTEGER,
                note TEXT, quarantined INTEGER NOT NULL, quarantine_reason TEXT,
                PRIMARY KEY(locality_geo_id, district_geo_id, relationship_type)
            );
            CREATE TABLE geo_quarantine_registry(
                id INTEGER PRIMARY KEY, entity_type TEXT NOT NULL, entity_key TEXT NOT NULL,
                issue_type TEXT NOT NULL, severity TEXT NOT NULL, details TEXT,
                source_dataset TEXT, quarantined INTEGER NOT NULL,
                routing_eligible INTEGER NOT NULL, created_at TEXT NOT NULL
            );
            INSERT INTO regions VALUES
                (1, 'STATE', 'OP-STATE', 'Operator Fixture State', 'Fixture', 'OP-STATE', 1, 1),
                (2, 'STATE', 'OP-OTHER', 'Other Fixture State', 'Other', 'OP-OTHER', 1, 1);
            INSERT INTO districts VALUES
                (10, 'OP-D001', 1, 'Fixture District', 'Fixture District', NULL, 1),
                (20, 'OP-D002', 2, 'Other District', 'Other District', NULL, 1);
            INSERT INTO subdistricts VALUES
                (100, 'OP-S001', 'OP-D001', 10, 'Fixture Subdistrict', 'Fixture Subdistrict', NULL, 1),
                (200, 'OP-S002', 'OP-D002', 20, 'Other Subdistrict', 'Other Subdistrict', NULL, 1);
            INSERT INTO localities VALUES
                (1000, 'OP-L001', 10, 100, 'Valid Fixture Locality', 'Fixture', 'RURAL', 1),
                (1001, 'OP-LMAP-Q', 10, 100, 'Mapping Quarantined Locality', 'Fixture', 'RURAL', 1),
                (1002, 'OP-LREG-Q', 10, 100, 'Registry Quarantined Locality', 'Fixture', 'RURAL', 1),
                (1003, 'OP-LINACTIVE', 10, 100, 'Inactive Locality', 'Fixture', 'RURAL', 0),
                (1004, 'OP-LMAP-REGQ', 10, 100, 'Registry Mapping Quarantined Locality', 'Fixture', 'RURAL', 1),
                (2000, 'OP-L002', 20, 200, 'Other Locality', 'Fixture', 'RURAL', 1);
            INSERT INTO ulb_wards VALUES
                ('OP-WARD-01', '1', 'Ward One', 'OP-ULB', 1000, 'OP-STATE', 1, 1, 'synthetic');
            INSERT INTO pri_local_bodies VALUES
                ('OP-PRI-01', NULL, 'Fixture PRI', 'Fixture PRI', NULL, 'GP', 'BLOCK', NULL,
                 'OP-D001', 10, 'OP-STATE', 1, 1, 'synthetic');
            INSERT INTO gp_village_mappings VALUES
                ('OP-L001', 1000, 'OP-PRI-01', 'Fixture PRI', 'OP-S001', 'OP-D001', 'OP-STATE', 'synthetic');
            INSERT INTO pincode_mappings VALUES
                ('000111', 'locality', 'OP-L001', 'OP-STATE', 'OP-D001', 'synthetic');
            INSERT INTO locality_district_mappings VALUES
                (1000, 10, 'PRIMARY_BLOCK_DISTRICT', 'synthetic', 1, NULL, 0, NULL),
                (1001, 10, 'PRIMARY_BLOCK_DISTRICT', 'synthetic', 1, NULL, 1, 'fixture quarantine');
            INSERT INTO geo_quarantine_registry VALUES
                (1, 'locality', 'OP-LREG-Q', 'SYNTHETIC_TEST', 'HIGH', NULL, 'synthetic', 1, 0, 'synthetic'),
                (2, 'locality_district_mapping', '1004:10:SYNTHETIC_RELATION', 'SYNTHETIC_TEST',
                 'HIGH', NULL, 'synthetic', 1, 0, 'synthetic');
            """
        )
        con.commit()


def operator_fixture_payload(category_id: str = "C003") -> dict[str, str]:
    return {
        "description": "Synthetic routine water service interruption.",
        "category_id": category_id,
        "broad_location": "Operator fixture locality",
        "district_code": "OP-D001",
        "subdistrict_code": "OP-S001",
        "locality_code": "OP-L001",
    }


def database_counts(db_path: str, table: str, grievance_id: str) -> int:
    with closing(connect(db_path)) as con:
        return con.execute(
            f"SELECT count(*) FROM {table} WHERE grievance_id=?",
            (grievance_id,),
        ).fetchone()[0]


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
    assert client.get("/geography/localities").json()["pagination"]["total"] == 2
    locality = client.get("/geography/localities/VILLAGE:DEMO-001")
    assert locality.status_code == 200
    assert client.get(
        f"/geography/states/{region['official_code']}/localities"
    ).json()["pagination"]["total"] == 2
    assert client.get(
        "/geography/subdistricts/HADGAON-DEMO/localities"
    ).json()["pagination"]["total"] == 1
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


@pytest.mark.parametrize(
    "source",
    [
        "locality_district_mappings",
        "geo_quarantine_registry",
        "geo_quarantine_registry_mapping",
        "parent_region_registry",
        "parent_district_registry",
        "parent_subdistrict_registry",
    ],
)
def test_shared_geography_resolver_rejects_quarantined_localities(tmp_path, monkeypatch, source):
    snapshot = tmp_path / f"{source}.sqlite3"
    build_demo_geography(snapshot)
    with closing(sqlite3.connect(snapshot)) as con:
        if source == "locality_district_mappings":
            con.execute(
                """UPDATE locality_district_mappings SET quarantined=1
                   WHERE locality_geo_id=10000 AND district_geo_id=100"""
            )
        elif source == "geo_quarantine_registry":
            con.execute(
                """INSERT INTO geo_quarantine_registry(
                       entity_type, entity_key, quarantined, routing_eligible, reason_code
                   ) VALUES ('locality', 'VILLAGE:DEMO-001', 1, 0, 'TEST_QUARANTINE')"""
            )
        elif source == "geo_quarantine_registry_mapping":
            con.execute(
                """INSERT INTO geo_quarantine_registry(
                       entity_type, entity_key, quarantined, routing_eligible, reason_code
                   ) VALUES (
                       'locality_district_mapping', '10000:100:TEST_RELATION', 1, 0,
                       'TEST_QUARANTINE'
                   )"""
            )
        elif source == "parent_region_registry":
            con.execute(
                """INSERT INTO geo_quarantine_registry(
                       entity_type, entity_key, quarantined, routing_eligible, reason_code
                   ) VALUES (
                       'region', 'NANDED-DEMO-REGION', 1, 0, 'TEST_QUARANTINE'
                   )"""
            )
        elif source == "parent_district_registry":
            con.execute(
                """INSERT INTO geo_quarantine_registry(
                       entity_type, entity_key, quarantined, routing_eligible, reason_code
                   ) VALUES ('district', 'NANDED-DEMO', 1, 0, 'TEST_QUARANTINE')"""
            )
        else:
            con.execute(
                """INSERT INTO geo_quarantine_registry(
                       entity_type, entity_key, quarantined, routing_eligible, reason_code
                   ) VALUES ('subdistrict', 'HADGAON-DEMO', 1, 0, 'TEST_QUARANTINE')"""
            )
        con.commit()
    monkeypatch.setenv("NATIONAL_DB_PATH", str(snapshot))

    with pytest.raises(HTTPException) as raised:
        resolve_geographic_scope(
            district_code="NANDED-DEMO",
            subdistrict_code="HADGAON-DEMO",
            locality_code="VILLAGE:DEMO-001",
        )
    assert raised.value.status_code == 422
    assert raised.value.detail == "QUARANTINED_GEOGRAPHY"


def test_quarantine_after_draft_creation_routes_to_human_review(tmp_path, monkeypatch):
    snapshot = tmp_path / "geography.sqlite3"
    build_demo_geography(snapshot)
    monkeypatch.setenv("NATIONAL_DB_PATH", str(snapshot))
    app_db = str(tmp_path / "quarantine-after-draft.sqlite3")
    with TestClient(create_app(app_db)) as client:
        draft = client.post("/api/grievances", json={
            **operator_fixture_payload(),
            "district_code": "NANDED-DEMO",
            "subdistrict_code": "HADGAON-DEMO",
            "locality_code": "VILLAGE:DEMO-001",
        })
        assert draft.status_code == 201, draft.text
        assert draft.json()["jurisdiction_status"] == "RESOLVED"

        with closing(sqlite3.connect(snapshot)) as con:
            con.execute(
                """UPDATE locality_district_mappings SET quarantined=1
                   WHERE locality_geo_id=10000 AND district_geo_id=100"""
            )
            con.commit()

        confirmed = client.post(
            f"/api/grievances/{draft.json()['grievance_id']}/confirm",
            json={"citizen_token": draft.json()["citizen_token"]},
        )
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["status"] == "HUMAN_REVIEW"
        assert confirmed.json()["work_order_created"] is False
        gid = draft.json()["grievance_id"]
        assert database_counts(app_db, "work_orders", gid) == 0
        with closing(connect(app_db)) as con:
            assert con.execute(
                """SELECT count(*) FROM notifications
                   WHERE grievance_id=? AND channel='mock_government_dispatch'""",
                (gid,),
            ).fetchone()[0] == 0


def test_direct_quarantined_filing_is_preserved_but_not_routed(tmp_path, monkeypatch):
    snapshot = tmp_path / "geography.sqlite3"
    build_demo_geography(snapshot)
    with closing(sqlite3.connect(snapshot)) as con:
        con.execute(
            """UPDATE locality_district_mappings SET quarantined=1
               WHERE locality_geo_id=10000 AND district_geo_id=100"""
        )
        con.commit()
    monkeypatch.setenv("NATIONAL_DB_PATH", str(snapshot))
    app_db = str(tmp_path / "direct-quarantine.sqlite3")
    with TestClient(create_app(app_db)) as client:
        created = client.post(
            "/api/grievances",
            json={
                "description": "Synthetic report retained while locality is reviewed.",
                "category_id": "C003",
                "broad_location": "Demo village",
                "district_code": "NANDED-DEMO",
                "subdistrict_code": "HADGAON-DEMO",
                "locality_code": "VILLAGE:DEMO-001",
            },
        )
        assert created.status_code == 201, created.text
        assert created.json()["jurisdiction_status"] == "UNRESOLVED"
        assert created.json()["review_reason"] == "QUARANTINED_GEOGRAPHY"
        gid = created.json()["grievance_id"]
        confirmed = client.post(
            f"/api/grievances/{gid}/confirm",
            json={"citizen_token": created.json()["citizen_token"]},
        )
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["status"] == "HUMAN_REVIEW"
        assert confirmed.json()["work_order_created"] is False
        assert database_counts(app_db, "work_orders", gid) == 0


def test_corrective_work_order_creation_revalidates_current_geography(tmp_path, monkeypatch):
    snapshot = tmp_path / "geography.sqlite3"
    build_full_shape_compatibility_fixture(snapshot)
    monkeypatch.setenv("NATIONAL_DB_PATH", str(snapshot))
    app_db = str(tmp_path / "corrective-quarantine.sqlite3")
    with TestClient(create_app(app_db)) as client:
        created = client.post("/api/grievances", json=operator_fixture_payload())
        assert created.status_code == 201, created.text
        gid = created.json()["grievance_id"]
        confirmed = client.post(
            f"/api/grievances/{gid}/confirm",
            json={"citizen_token": created.json()["citizen_token"]},
        )
        assert confirmed.status_code == 200, confirmed.text
        assert database_counts(app_db, "work_orders", gid) == 1

        with closing(sqlite3.connect(snapshot)) as con:
            con.execute(
                """UPDATE locality_district_mappings SET quarantined=1
                   WHERE locality_geo_id=1000 AND district_geo_id=10"""
            )
            con.commit()

        from app.operations import ensure_review_work_order_record

        with closing(connect(app_db)) as con:
            with pytest.raises(HTTPException) as raised:
                ensure_review_work_order_record(con, gid, "D001", True)
            assert raised.value.status_code == 409
        assert database_counts(app_db, "work_orders", gid) == 1


def test_operator_shape_without_pincode_active_supports_safe_routine_routing(tmp_path, monkeypatch):
    snapshot = tmp_path / "operator-shape.sqlite3"
    build_full_shape_compatibility_fixture(snapshot)
    before = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    monkeypatch.setenv("NATIONAL_DB_PATH", str(snapshot))
    app_db = str(tmp_path / "operator-shape-app.sqlite3")
    with TestClient(create_app(app_db)) as client:
        health = client.get("/health").json()["geography"]
        assert health["mode"] == "operator_override"
        assert health["connection_status"] == "connected"
        assert client.get("/geography/pin-mappings/000111").json()["pagination"]["total"] == 1
        assert client.get("/geography/localities/OP-LMAP-Q").status_code == 404
        assert client.get("/geography/localities/OP-LREG-Q").status_code == 404
        assert client.get("/geography/localities/OP-LMAP-REGQ").status_code == 404
        assert client.get("/geography/localities/OP-LINACTIVE").status_code == 404

        created = client.post("/api/grievances", json=operator_fixture_payload())
        assert created.status_code == 201, created.text
        assert created.json()["jurisdiction_status"] == "RESOLVED"
        confirmed = client.post(
            f"/api/grievances/{created.json()['grievance_id']}/confirm",
            json={"citizen_token": created.json()["citizen_token"]},
        )
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["status"] == "ASSIGNED"
        assert confirmed.json()["work_order_created"] is True
        localities = client.get("/geography/localities").json()
        assert localities["pagination"]["total"] == 2
        assert "OP-LMAP-REGQ" not in {
            item["locality_code"] for item in localities["localities"]
        }
    assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == before


def test_full_authorized_asset_is_read_only_and_routes_when_configured(tmp_path):
    asset = os.getenv("NATIONAL_DB_PATH")
    if not asset:
        pytest.skip("Authorized full geography asset is not configured")
    path = Path(asset)
    assert path.is_file()
    app_db = tmp_path / "nivaran-full-geography.sqlite3"
    try:
        with TestClient(create_app(str(app_db))) as client:
            health = client.get("/health").json()["geography"]
            assert health["mode"] == "operator_override"
            assert health["connection_status"] == "connected"
            regions = client.get("/geography/regions", params={"limit": 1})
            assert regions.status_code == 200, regions.text
            districts = client.get("/geography/districts", params={"limit": 1})
            assert districts.status_code == 200, districts.text

            dependency = iter(geography_database())
            geography = next(dependency)
            try:
                geography.execute("PRAGMA query_only=ON")
                record = geography.execute(
                    """SELECT d.district_code, s.subdistrict_code, l.locality_code
                       FROM localities l
                       JOIN districts d ON d.geo_id=l.district_ref AND d.active=1
                       JOIN regions r ON r.geo_id=d.region_ref AND r.active=1
                       LEFT JOIN subdistricts s
                         ON s.geo_id=l.subdistrict_ref AND s.active=1
                       WHERE l.active=1
                         AND NOT EXISTS (
                             SELECT 1 FROM geo_quarantine_registry q
                             WHERE q.entity_type='locality'
                               AND q.entity_key IN (l.locality_code, CAST(l.geo_id AS TEXT))
                               AND (q.quarantined=1 OR q.routing_eligible=0)
                         )
                         AND NOT EXISTS (
                             SELECT 1 FROM locality_district_mappings m
                             WHERE m.locality_geo_id=l.geo_id
                               AND m.district_geo_id=d.geo_id
                               AND (COALESCE(m.active, 0) != 1 OR m.quarantined=1)
                         )
                       LIMIT 1"""
                ).fetchone()
                assert record is not None
                assert geography.execute("PRAGMA query_only").fetchone()[0] == 1
            finally:
                dependency.close()

            category_id = next(
                category["category_id"]
                for category in client.get("/api/categories").json()
                if not category["sensitive"] and not category["identity_hiding"]
            )
            payload = {
                **operator_fixture_payload(category_id),
                "district_code": record["district_code"],
                "subdistrict_code": record["subdistrict_code"],
                "locality_code": record["locality_code"],
            }
            created = client.post("/api/grievances", json=payload)
            assert created.status_code == 201, created.text
            assert created.json()["jurisdiction_status"] == "RESOLVED"
            confirmed = client.post(
                f"/api/grievances/{created.json()['grievance_id']}/confirm",
                json={"citizen_token": created.json()["citizen_token"]},
            )
            assert confirmed.status_code == 200, confirmed.text
            assert confirmed.json()["status"] == "ASSIGNED"
            assert confirmed.json()["work_order_created"] is True
    finally:
        gc.collect()
        if app_db.exists():
            app_db.unlink()
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(app_db) + suffix)
            if sidecar.exists():
                sidecar.unlink()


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
