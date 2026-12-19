"""Reproducible synthetic geography fixture for offline NIVARAN demos."""

from __future__ import annotations

import hashlib
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DEMO_PATH = ROOT / "data" / "demo_geography.sqlite3"

TABLES = (
    "regions",
    "districts",
    "subdistricts",
    "localities",
    "ulb_wards",
    "pri_local_bodies",
    "gp_village_mappings",
    "pincode_mappings",
    "locality_district_mappings",
    "geo_quarantine_registry",
)

METADATA = {
    "dataset_name": "NIVARAN Synthetic Nanded Geography Demo",
    "dataset_version": "1",
    "scope": "SYNTHETIC_NANDED_DISTRICT_DEMONSTRATION",
    "provenance": (
        "Manually authored synthetic fixture; no external geography database, "
        "government source, or organizer dataset was used."
    ),
    "generation_command": "python scripts/build_demo_geography.py",
    "license_status": (
        "No third-party data or external data license applies. Project-wide "
        "licensing remains pending rights-holder authorization."
    ),
}

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE regions (
    geo_id INTEGER PRIMARY KEY,
    official_code TEXT NOT NULL UNIQUE,
    iso_code TEXT NOT NULL UNIQUE,
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    name_en TEXT NOT NULL,
    name_local TEXT NOT NULL,
    region_type TEXT NOT NULL
);
CREATE TABLE districts (
    geo_id INTEGER PRIMARY KEY,
    district_code TEXT NOT NULL UNIQUE,
    region_ref INTEGER NOT NULL REFERENCES regions(geo_id),
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    name_en TEXT NOT NULL,
    name_local TEXT NOT NULL
);
CREATE TABLE subdistricts (
    geo_id INTEGER PRIMARY KEY,
    subdistrict_code TEXT NOT NULL UNIQUE,
    district_ref INTEGER NOT NULL REFERENCES districts(geo_id),
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    name_en TEXT NOT NULL,
    name_local TEXT NOT NULL
);
CREATE TABLE localities (
    geo_id INTEGER PRIMARY KEY,
    locality_code TEXT NOT NULL UNIQUE,
    district_ref INTEGER NOT NULL REFERENCES districts(geo_id),
    subdistrict_ref INTEGER REFERENCES subdistricts(geo_id),
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    name_en TEXT NOT NULL,
    name_local TEXT NOT NULL,
    area_type TEXT NOT NULL
);
CREATE TABLE ulb_wards (
    geo_id INTEGER PRIMARY KEY,
    ward_code TEXT NOT NULL UNIQUE,
    locality_geo_id INTEGER NOT NULL REFERENCES localities(geo_id),
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    name_en TEXT NOT NULL,
    name_local TEXT NOT NULL
);
CREATE TABLE pri_local_bodies (
    pri_code TEXT PRIMARY KEY,
    district_code TEXT NOT NULL REFERENCES districts(district_code),
    parent_pri_code TEXT REFERENCES pri_local_bodies(pri_code),
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    name_en TEXT NOT NULL,
    name_local TEXT NOT NULL,
    body_type TEXT NOT NULL
);
CREATE TABLE gp_village_mappings (
    village_code TEXT NOT NULL REFERENCES localities(locality_code),
    pri_code TEXT NOT NULL REFERENCES pri_local_bodies(pri_code),
    locality_geo_id INTEGER NOT NULL REFERENCES localities(geo_id),
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    mapping_status TEXT NOT NULL,
    PRIMARY KEY (village_code, pri_code)
);
CREATE TABLE pincode_mappings (
    pincode TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_code TEXT NOT NULL,
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    locality_geo_id INTEGER NOT NULL REFERENCES localities(geo_id),
    PRIMARY KEY (pincode, entity_type, entity_code)
);
CREATE TABLE locality_district_mappings (
    locality_geo_id INTEGER NOT NULL REFERENCES localities(geo_id),
    district_geo_id INTEGER NOT NULL REFERENCES districts(geo_id),
    quarantined INTEGER NOT NULL CHECK (quarantined IN (0, 1)),
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    mapping_status TEXT NOT NULL,
    PRIMARY KEY (locality_geo_id, district_geo_id)
);
CREATE TABLE geo_quarantine_registry (
    entity_type TEXT NOT NULL,
    entity_key TEXT NOT NULL,
    quarantined INTEGER NOT NULL CHECK (quarantined IN (0, 1)),
    routing_eligible INTEGER NOT NULL CHECK (routing_eligible IN (0, 1)),
    reason_code TEXT NOT NULL,
    PRIMARY KEY (entity_type, entity_key)
);
CREATE TABLE demo_dataset_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE INDEX idx_districts_region_active ON districts(region_ref, active);
CREATE INDEX idx_subdistricts_district_active ON subdistricts(district_ref, active);
CREATE INDEX idx_localities_district_active ON localities(district_ref, active);
CREATE INDEX idx_localities_subdistrict_active ON localities(subdistrict_ref, active);
CREATE INDEX idx_ulb_wards_locality_active ON ulb_wards(locality_geo_id, active);
CREATE INDEX idx_pri_district_active ON pri_local_bodies(district_code, active);
CREATE INDEX idx_village_pri_active ON gp_village_mappings(pri_code, active);
CREATE INDEX idx_pincode_entity ON pincode_mappings(entity_type, entity_code, active);
CREATE INDEX idx_locality_district_active
    ON locality_district_mappings(locality_geo_id, district_geo_id, active);
CREATE INDEX idx_quarantine_lookup
    ON geo_quarantine_registry(entity_type, entity_key, quarantined);
"""

ROWS = {
    "regions": [
        (1, "NANDED-DEMO-REGION", "NANDED-DEMO-REGION", 1,
         "Nanded demo region", "नांदेड प्रात्यक्षिक विभाग", "SYNTHETIC_REGION"),
    ],
    "districts": [
        (100, "NANDED-DEMO", 1, 1, "Nanded demo district", "नांदेड प्रात्यक्षिक जिल्हा"),
    ],
    "subdistricts": [
        (1000, "HADGAON-DEMO", 100, 1, "Hadgaon demo subdistrict", "हदगाव प्रात्यक्षिक तालुका"),
    ],
    "localities": [
        (10000, "VILLAGE:DEMO-001", 100, 1000, 1, "Demo village", "प्रात्यक्षिक गाव", "RURAL"),
        (10001, "ULB:DEMO-001", 100, None, 1, "Demo municipal area", "प्रात्यक्षिक नगरपालिका", "ULB_DEMO"),
        (10002, "VILLAGE:DEMO-QUARANTINED", 100, 1000, 1,
         "Quarantined demo locality", "पडताळणीतील प्रात्यक्षिक गाव", "RURAL"),
    ],
    "ulb_wards": [
        (20000, "WARD:DEMO-001", 10001, 1, "Demo municipal ward", "प्रात्यक्षिक प्रभाग"),
    ],
    "pri_local_bodies": [
        ("PRI:DEMO-001", "NANDED-DEMO", None, 1, "Demo village council", "प्रात्यक्षिक ग्रामपंचायत", "GRAM_PANCHAYAT"),
    ],
    "gp_village_mappings": [
        ("VILLAGE:DEMO-001", "PRI:DEMO-001", 10000, 1, "SYNTHETIC_FIXTURE"),
    ],
    "pincode_mappings": [
        ("000001", "locality", "VILLAGE:DEMO-001", 1, 10000),
        ("000001", "locality", "ULB:DEMO-001", 1, 10001),
    ],
    "locality_district_mappings": [
        (10000, 100, 0, 1, "SYNTHETIC_FIXTURE"),
        (10001, 100, 0, 1, "SYNTHETIC_FIXTURE"),
        (10002, 100, 1, 1, "QUARANTINED_TEST_FIXTURE"),
    ],
    "geo_quarantine_registry": [
        ("locality", "VILLAGE:DEMO-QUARANTINED", 1, 0, "SYNTHETIC_QUARANTINE_TEST"),
    ],
}


def _insert_rows(connection: sqlite3.Connection) -> None:
    for table, rows in ROWS.items():
        placeholders = ",".join("?" for _ in rows[0])
        connection.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)
    connection.executemany(
        "INSERT INTO demo_dataset_metadata(key, value) VALUES (?, ?)",
        sorted(METADATA.items()),
    )


def _database_summary(path: Path) -> dict[str, object]:
    with closing(sqlite3.connect(path)) as connection:
        counts = {
            table: connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            for table in TABLES
        }
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_key_errors = connection.execute("PRAGMA foreign_key_check").fetchall()
    if integrity != "ok" or foreign_key_errors:
        raise sqlite3.DatabaseError("Generated demo geography failed integrity checks")
    content = path.read_bytes()
    return {
        "path": str(path),
        "size_bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "row_counts": counts,
        "total_rows": sum(counts.values()),
    }


def build_demo_geography(path: Path = DEFAULT_DEMO_PATH, *, overwrite: bool = False) -> dict[str, object]:
    """Create the synthetic snapshot atomically and return reproducibility details."""
    destination = path.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite existing geography snapshot: {destination}")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.stem}-",
        suffix=".sqlite3",
        dir=destination.parent,
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with closing(sqlite3.connect(temporary)) as connection:
            connection.execute("PRAGMA page_size=4096")
            connection.execute("PRAGMA journal_mode=DELETE")
            connection.executescript(SCHEMA)
            _insert_rows(connection)
            connection.execute("PRAGMA user_version=1")
            connection.execute("PRAGMA application_id=1313426769")
            connection.commit()
            connection.execute("VACUUM")
        _database_summary(temporary)
        os.replace(temporary, destination)
    finally:
        if temporary.exists():
            temporary.unlink()
    return _database_summary(destination)
