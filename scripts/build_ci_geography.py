"""Build the reusable synthetic multi-district geography fixture used by CI."""

from __future__ import annotations

from contextlib import closing
import sqlite3
from pathlib import Path


def build(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    with closing(sqlite3.connect(path)) as con, con:
        con.executescript(
            """
            CREATE TABLE regions (
                geo_id INTEGER PRIMARY KEY,
                official_code TEXT,
                iso_code TEXT,
                active INTEGER NOT NULL,
                name_en TEXT,
                name_local TEXT,
                region_type TEXT
            );
            CREATE TABLE districts (
                geo_id INTEGER PRIMARY KEY,
                district_code TEXT NOT NULL,
                region_ref INTEGER NOT NULL,
                active INTEGER NOT NULL,
                name_en TEXT,
                name_local TEXT
            );
            CREATE TABLE subdistricts (
                geo_id INTEGER PRIMARY KEY,
                subdistrict_code TEXT NOT NULL,
                district_ref INTEGER NOT NULL,
                active INTEGER NOT NULL,
                name_en TEXT,
                name_local TEXT
            );
            CREATE TABLE localities (
                geo_id INTEGER PRIMARY KEY,
                locality_code TEXT NOT NULL,
                district_ref INTEGER NOT NULL,
                subdistrict_ref INTEGER,
                active INTEGER NOT NULL,
                name_en TEXT,
                name_local TEXT,
                area_type TEXT NOT NULL
            );
            CREATE TABLE ulb_wards (
                ward_code TEXT NOT NULL,
                locality_geo_id INTEGER NOT NULL,
                active INTEGER NOT NULL,
                name_en TEXT,
                name_local TEXT
            );
            CREATE TABLE pri_local_bodies (
                pri_code TEXT PRIMARY KEY,
                district_code TEXT NOT NULL,
                parent_pri_code TEXT,
                active INTEGER NOT NULL,
                body_type TEXT
            );
            CREATE TABLE gp_village_mappings (
                village_code TEXT NOT NULL,
                pri_code TEXT NOT NULL,
                locality_geo_id INTEGER NOT NULL,
                active INTEGER NOT NULL,
                mapping_status TEXT NOT NULL,
                PRIMARY KEY (village_code, pri_code)
            );
            CREATE TABLE pincode_mappings (
                pincode TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_code TEXT NOT NULL,
                active INTEGER NOT NULL,
                PRIMARY KEY (pincode, entity_type, entity_code)
            );
            CREATE TABLE locality_district_mappings (
                locality_geo_id INTEGER NOT NULL,
                district_geo_id INTEGER NOT NULL,
                quarantined INTEGER NOT NULL,
                active INTEGER NOT NULL,
                mapping_status TEXT NOT NULL,
                PRIMARY KEY (locality_geo_id, district_geo_id)
            );
            CREATE TABLE geo_quarantine_registry (
                entity_type TEXT NOT NULL,
                entity_key TEXT NOT NULL,
                quarantined INTEGER NOT NULL,
                routing_eligible INTEGER NOT NULL,
                reason_code TEXT NOT NULL,
                PRIMARY KEY (entity_type, entity_key)
            );
            INSERT INTO regions VALUES
                (29, '29', '29', 1, 'Karnataka', 'कर्नाटक', 'STATE'),
                (27, '27', '27', 1, 'Maharashtra', 'महाराष्ट्र', 'STATE'),
                (28, 'NANDED-DEMO-REGION', 'NANDED-DEMO-REGION', 1, 'Nanded Demo Region', 'नांदेड प्रात्यक्षिक विभाग', 'TEST'),
                (900, 'TEST-REGION', 'TEST-REGION', 1, 'Synthetic Test Region', 'Synthetic Test Region', 'TEST');
            INSERT INTO districts VALUES
                (527, '527', 29, 1, 'Belagavi', 'बेळगाव'),
                (485, '485', 27, 1, 'Nanded', 'नांदेड'),
                (4851, 'NANDED-DEMO', 28, 1, 'Nanded Demo District', 'नांदेड प्रात्यक्षिक जिल्हा'),
                (9000, 'TEST-DISTRICT', 900, 1, 'Synthetic Test District', 'Synthetic Test District');
            INSERT INTO subdistricts VALUES
                (5436, '5436', 527, 1, 'Gokak', 'गोकाक'),
                (5437, '5437', 527, 1, 'Gokak Rural', 'गोकाक ग्रामीण'),
                (9001, 'TEST-SUBDISTRICT', 9000, 1, 'Synthetic Test Subdistrict', 'Synthetic Test Subdistrict');
            INSERT INTO localities VALUES
                (251824, 'ULB:251824', 527, NULL, 1, 'Belagavi Municipal Area', 'बेळगाव नगरपालिका', 'ULB_CITY'),
                (597533, 'VILLAGE:597533', 527, 5436, 1, 'Synthetic Belagavi Village', 'Synthetic Belagavi Village', 'RURAL'),
                (597534, 'VILLAGE:NANDED-DEMO', 4851, NULL, 1, 'Synthetic Nanded Village', 'सिंथेटिक नांदेड गाव', 'RURAL'),
                (597535, 'VILLAGE:GOKAK-1', 527, 5436, 1, 'Gokak Village One', 'Gokak Village One', 'RURAL'),
                (597536, 'VILLAGE:GOKAK-2', 527, 5437, 1, 'Gokak Village Two', 'Gokak Village Two', 'RURAL'),
                (9002, 'TEST-LOCALITY', 9000, 9001, 1, 'Synthetic Test Locality', 'Synthetic Test Locality', 'RURAL');
            INSERT INTO ulb_wards VALUES
                ('WARD:251824-001', 251824, 1, 'Synthetic Municipal Ward', 'Synthetic Municipal Ward');
            INSERT INTO pri_local_bodies VALUES
                ('PRI:TEST-001', '527', NULL, 1, 'GRAM_PANCHAYAT');
            INSERT INTO gp_village_mappings VALUES
                ('VILLAGE:597533', 'PRI:TEST-001', 597533, 1, 'SYNTHETIC_FIXTURE');
            INSERT INTO pincode_mappings VALUES
                ('431601', 'locality', 'VILLAGE:597533', 1);
            INSERT INTO locality_district_mappings VALUES
                (251824, 527, 0, 1, 'SYNTHETIC_FIXTURE'),
                (597533, 527, 0, 1, 'SYNTHETIC_FIXTURE'),
                (597534, 4851, 0, 1, 'SYNTHETIC_FIXTURE'),
                (597535, 527, 0, 1, 'SYNTHETIC_FIXTURE'),
                (597536, 527, 0, 1, 'SYNTHETIC_FIXTURE'),
                (9002, 9000, 0, 1, 'SYNTHETIC_FIXTURE');
            """
        )


if __name__ == "__main__":
    build(Path(".ci-geography.sqlite3").resolve())
