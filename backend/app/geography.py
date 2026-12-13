"""Public administrative geography from a demo snapshot or operator override."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from .demo_geography import DEFAULT_DEMO_PATH

router = APIRouter(prefix="/geography", tags=["geography"])
DEFAULT_PATH = DEFAULT_DEMO_PATH

REQUIRED_COLUMNS = {
    "regions": {"geo_id", "official_code", "iso_code", "active", "name_en", "name_local", "region_type"},
    "districts": {"geo_id", "district_code", "region_ref", "active", "name_en", "name_local"},
    "subdistricts": {"geo_id", "subdistrict_code", "district_ref", "active", "name_en", "name_local"},
    "localities": {
        "geo_id", "locality_code", "district_ref", "subdistrict_ref", "active",
        "name_en", "name_local", "area_type",
    },
    "ulb_wards": {"ward_code", "locality_geo_id", "active"},
    "pri_local_bodies": {"pri_code", "district_code", "parent_pri_code", "active"},
    "gp_village_mappings": {"village_code", "pri_code"},
    "pincode_mappings": {"pincode", "entity_type", "entity_code"},
    "locality_district_mappings": {
        "locality_geo_id", "district_geo_id", "quarantined", "active",
    },
    "geo_quarantine_registry": {
        "entity_type", "entity_key", "quarantined", "routing_eligible",
    },
}

LOCALITY_ROUTING_ELIGIBLE = """
    EXISTS (
        SELECT 1 FROM districts d
        JOIN regions r ON r.geo_id=d.region_ref
        WHERE d.geo_id=localities.district_ref AND d.active=1 AND r.active=1
          AND NOT EXISTS (
              SELECT 1 FROM geo_quarantine_registry q
              WHERE q.entity_type='district'
                AND q.entity_key IN (d.district_code, CAST(d.geo_id AS TEXT))
                AND (q.quarantined=1 OR q.routing_eligible=0)
          )
          AND NOT EXISTS (
              SELECT 1 FROM geo_quarantine_registry q
              WHERE q.entity_type='region'
                AND q.entity_key IN (r.official_code, r.iso_code, CAST(r.geo_id AS TEXT))
                AND (q.quarantined=1 OR q.routing_eligible=0)
          )
    )
    AND (
        localities.subdistrict_ref IS NULL
        OR EXISTS (
            SELECT 1 FROM subdistricts s
            WHERE s.geo_id=localities.subdistrict_ref AND s.active=1
              AND NOT EXISTS (
                  SELECT 1 FROM geo_quarantine_registry q
                  WHERE q.entity_type='subdistrict'
                    AND q.entity_key IN (s.subdistrict_code, CAST(s.geo_id AS TEXT))
                    AND (q.quarantined=1 OR q.routing_eligible=0)
              )
        )
    )
    AND NOT EXISTS (
        SELECT 1 FROM geo_quarantine_registry q
        WHERE q.entity_type='locality'
          AND q.entity_key IN (localities.locality_code, CAST(localities.geo_id AS TEXT))
          AND (q.quarantined=1 OR q.routing_eligible=0)
    )
    AND NOT EXISTS (
        SELECT 1 FROM locality_district_mappings m
        WHERE m.locality_geo_id=localities.geo_id
          AND m.district_geo_id=localities.district_ref
          AND (m.quarantined=1 OR COALESCE(m.active, 0)!=1)
    )
    AND NOT EXISTS (
        SELECT 1 FROM geo_quarantine_registry q
        WHERE q.entity_type='locality_district_mapping'
          AND q.entity_key LIKE CAST(localities.geo_id AS TEXT) || ':'
                                  || CAST(localities.district_ref AS TEXT) || ':%'
          AND (q.quarantined=1 OR q.routing_eligible=0)
    )
"""


def _configured_path() -> tuple[Path, bool]:
    if "NATIONAL_DB_PATH" in os.environ:
        configured = os.environ["NATIONAL_DB_PATH"].strip()
        if not configured:
            raise ValueError("NATIONAL_DB_PATH is set but empty")
        return Path(configured).expanduser(), True
    return DEFAULT_PATH, False


def _validate_schema(db: sqlite3.Connection) -> None:
    available = {
        row["name"]
        for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    missing_tables = sorted(set(REQUIRED_COLUMNS) - available)
    if missing_tables:
        raise ValueError("Geography database is missing required tables")
    for table, expected in REQUIRED_COLUMNS.items():
        columns = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
        if not expected.issubset(columns):
            raise ValueError("Geography database has an incompatible schema")


def ensure_demo_snapshot() -> None:
    if "NATIONAL_DB_PATH" in os.environ or DEFAULT_PATH.exists():
        return
    from .demo_geography import build_demo_geography

    build_demo_geography(DEFAULT_PATH)


def geography_health() -> dict[str, object]:
    try:
        path, is_override = _configured_path()
        with closing(sqlite3.connect(
            path.resolve().as_uri() + "?mode=ro&immutable=1",
            uri=True,
            check_same_thread=False,
        )) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            _validate_schema(db)
        status = "connected"
    except (OSError, sqlite3.DatabaseError, ValueError):
        is_override = "NATIONAL_DB_PATH" in os.environ
        status = "configuration_error" if is_override else "unavailable"
    return {
        "mode": "operator_override" if is_override else "synthetic_demo",
        "scope": "operator_supplied" if is_override else "synthetic_nanded_district_demonstration",
        "connection_status": status,
        "read_only": True,
        "required_table_count": len(REQUIRED_COLUMNS),
    }


def database():
    try:
        path, _ = _configured_path()
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1",
                                     uri=True, check_same_thread=False)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            _validate_schema(db)
            yield db
    except (sqlite3.DatabaseError, OSError, ValueError) as exc:
        detail = (
            "Geographic reference configuration is invalid"
            if "NATIONAL_DB_PATH" in os.environ
            else "Geographic reference database unavailable"
        )
        raise HTTPException(503, detail) from exc


DB = Annotated[sqlite3.Connection, Depends(database)]


class Page:
    def __init__(self, page: Annotated[int, Query(ge=1, le=2147483647)] = 1,
                 limit: Annotated[int, Query(ge=1, le=100)] = 50):
        self.number = page
        self.limit = limit

    def query(self, db, key, source, where="1", params=(), order="geo_id"):
        total = db.execute(f"SELECT count(*) FROM {source} WHERE {where}", params).fetchone()[0]
        rows = db.execute(f"SELECT * FROM {source} WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?",
                          (*params, self.limit, (self.number - 1) * self.limit))
        items = [dict(row) for row in rows]
        return {key: items, "pagination": {"page": self.number, "limit": self.limit,
                "total": total, "returned": len(items), "pages": (total + self.limit - 1) // self.limit}}


Paging = Annotated[Page, Depends()]
DISTRICTS = """(SELECT d.*, r.name_en AS region_name, r.region_type FROM districts d
                JOIN regions r ON r.geo_id=d.region_ref WHERE r.active=1)"""
TALUKS = """(SELECT s.*, d.name_en AS district_name, d.region_ref, r.name_en AS region_name
            FROM subdistricts s JOIN districts d ON d.geo_id=s.district_ref
            JOIN regions r ON r.geo_id=d.region_ref WHERE d.active=1 AND r.active=1)"""


def detail(db, source, where, params):
    row = db.execute(f"SELECT * FROM {source} WHERE {where} LIMIT 1", params).fetchone()
    if row is None:
        raise HTTPException(404, "Geographic identifier not found")
    return dict(row)


@router.get("/regions")
def regions(db: DB, p: Paging):
    return p.query(db, "regions", "regions", "active=1", order="name_en, geo_id")


@router.get("/regions/{region_code}")
def region(region_code: str, db: DB):
    return detail(db, "regions", "active=1 AND (official_code=? OR iso_code=? OR geo_id=?)",
                  (region_code,) * 3)


@router.get("/districts")
def districts(db: DB, p: Paging):
    return p.query(db, "districts", DISTRICTS, "active=1", order="name_en, geo_id")


@router.get("/districts/{district_code}")
def district(district_code: str, db: DB):
    return detail(db, DISTRICTS, "active=1 AND district_code=?", (district_code,))


@router.get("/states/{state_code}/districts")
def state_districts(state_code: str, db: DB, p: Paging):
    key = region(state_code, db)["geo_id"]
    return p.query(db, "districts", DISTRICTS, "active=1 AND region_ref=?", (key,), "name_en, geo_id")


@router.get("/subdistricts")
def subdistricts(db: DB, p: Paging):
    return p.query(db, "subdistricts", TALUKS, "active=1", order="name_en, geo_id")


@router.get("/subdistricts/{subdistrict_code}")
def subdistrict(subdistrict_code: str, db: DB):
    return detail(db, TALUKS, "active=1 AND subdistrict_code=?", (subdistrict_code,))


@router.get("/states/{state_code}/subdistricts")
def state_subdistricts(state_code: str, db: DB, p: Paging):
    key = region(state_code, db)["geo_id"]
    return p.query(db, "subdistricts", TALUKS, "active=1 AND region_ref=?", (key,), "name_en, geo_id")


@router.get("/districts/{district_code}/subdistricts")
def district_subdistricts(district_code: str, db: DB, p: Paging):
    key = district(district_code, db)["geo_id"]
    return p.query(db, "subdistricts", TALUKS, "active=1 AND district_ref=?", (key,), "name_en, geo_id")


@router.get("/localities")
def localities(db: DB, p: Paging):
    return p.query(db, "localities", "localities",
                   f"active=1 AND ({LOCALITY_ROUTING_ELIGIBLE})", order="name_en, geo_id")


@router.get("/localities/{locality_code}")
def locality(locality_code: str, db: DB):
    return detail(
        db, "localities",
        f"active=1 AND locality_code=? AND ({LOCALITY_ROUTING_ELIGIBLE})",
        (locality_code,),
    )


@router.get("/states/{state_code}/localities")
def state_localities(state_code: str, db: DB, p: Paging):
    key = region(state_code, db)["geo_id"]
    return p.query(db, "localities", "localities", f"""active=1 AND ({LOCALITY_ROUTING_ELIGIBLE})
                   AND district_ref IN (SELECT geo_id FROM districts WHERE active=1 AND region_ref=?)""",
                   (key,), "name_en, geo_id")


@router.get("/subdistricts/{subdistrict_code}/localities")
def taluk_localities(subdistrict_code: str, db: DB, p: Paging):
    key = subdistrict(subdistrict_code, db)["geo_id"]
    return p.query(db, "localities", "localities",
                   f"active=1 AND ({LOCALITY_ROUTING_ELIGIBLE}) AND subdistrict_ref=?",
                   (key,), "name_en, geo_id")


@router.get("/municipalities")
def municipalities(db: DB, p: Paging, district_code: str | None = None):
    where = "active=1 AND area_type GLOB 'ULB_*'"
    params = ()
    if district_code is not None:
        where += " AND district_ref=?"
        params = (district(district_code, db)["geo_id"],)
    return p.query(db, "municipalities", "localities", where, params, "name_en, geo_id")


def filtered_page(db, p, key, table, order, filters, active=False):
    conditions = ["active=1" if active else "1"]
    params = []
    for expression, value in filters:
        if value is not None:
            conditions.append(expression)
            params.append(value)
    return p.query(db, key, table, " AND ".join(conditions), params, order)


@router.get("/ulb-wards")
def wards(db: DB, p: Paging, ward_code: str | None = None, locality_geo_id: int | None = None):
    return filtered_page(db, p, "ulb_wards", "ulb_wards", "ward_code",
                         [("instr(ward_code,?)=1", ward_code), ("locality_geo_id=?", locality_geo_id)], True)


@router.get("/ulb-wards/{ward_code}")
def ward(ward_code: str, db: DB):
    return detail(db, "ulb_wards", "active=1 AND ward_code=?", (ward_code,))


@router.get("/pri-bodies")
def panchayats(db: DB, p: Paging, pri_code: str | None = None, district_code: str | None = None,
               parent_pri_code: str | None = None):
    return filtered_page(db, p, "pri_local_bodies", "pri_local_bodies", "pri_code",
                         [("instr(pri_code,?)=1", pri_code), ("district_code=?", district_code),
                          ("parent_pri_code=?", parent_pri_code)], True)


@router.get("/pri-bodies/{pri_code}")
def panchayat(pri_code: str, db: DB):
    return detail(db, "pri_local_bodies", "active=1 AND pri_code=?", (pri_code,))


@router.get("/village-mappings")
def villages(db: DB, p: Paging, village_code: str | None = None, pri_code: str | None = None):
    return filtered_page(db, p, "village_mappings", "gp_village_mappings", "village_code, pri_code, rowid",
                         [("instr(village_code,?)=1", village_code), ("pri_code=?", pri_code)])


@router.get("/village-mappings/{village_code}")
def village(village_code: str, db: DB, p: Paging):
    result = p.query(db, "village_mappings", "gp_village_mappings", "village_code=?", (village_code,),
                     "pri_code, rowid")
    if not result["pagination"]["total"]:
        raise HTTPException(404, "Village mapping not found")
    return result


@router.get("/pin-mappings")
def pins(db: DB, p: Paging, pincode: Annotated[str | None, Query(pattern=r"^[0-9]{1,6}$")] = None):
    return filtered_page(db, p, "pincode_mappings", "pincode_mappings", "pincode, entity_type, entity_code, rowid",
                         [("instr(pincode,?)=1", pincode)])


@router.get("/pin-mappings/{pincode}")
def pin(pincode: str, db: DB, p: Paging):
    if len(pincode) != 6 or not pincode.isascii() or not pincode.isdigit():
        raise HTTPException(422, "Expected a six-digit PIN")
    result = p.query(db, "pincode_mappings", "pincode_mappings", "pincode=?", (pincode,),
                     "entity_type, entity_code, rowid")
    if not result["pagination"]["total"]:
        raise HTTPException(404, "PIN not found")
    return result


# These four tables share stable geo_id keys. Codes are scoped to their entity type.
ENTITIES = {
    "region": ("regions", "official_code"),
    "district": ("districts", "district_code"),
    "subdistrict": ("subdistricts", "subdistrict_code"),
    "locality": ("localities", "locality_code"),
}
Entity = Literal["region", "district", "subdistrict", "locality"]


def candidates(db, p, term, entity, exact):
    term = term.strip()
    if not term or len(term) > 120:
        raise HTTPException(422, "Expected a geographic name or code of 1 to 120 characters")
    selects, params = [], []
    for kind, (table, code) in ENTITIES.items():
        if entity and kind != entity:
            continue
        match = "name_en=? COLLATE NOCASE OR name_local=? COLLATE NOCASE" if exact else (
            "instr(lower(name_en),lower(?))>0 OR instr(lower(name_local),lower(?))>0")
        predicate = f"({match} OR {code}=? OR geo_id=?)"
        if kind == "locality":
            # SQLite CASE short-circuits. Run the correlated parent and
            # quarantine checks only after the name/code matches.
            predicate = f"CASE WHEN {predicate} THEN ({LOCALITY_ROUTING_ELIGIBLE}) ELSE 0 END"
        selects.append(f"SELECT '{kind}' AS entity_type, geo_id, {code} AS code, name_en, name_local "
                       f"FROM {table} WHERE active=1 AND {predicate}")
        params.extend((term, term, term, term))
    return p.query(db, "results", "(" + " UNION ALL ".join(selects) + ")", params=params,
                   order="name_en COLLATE NOCASE, entity_type, geo_id")


@router.get("/search")
def search(query: str, db: DB, p: Paging, entity_type: Entity | None = None):
    return candidates(db, p, query, entity_type, False)


@router.get("/hierarchy/{location}")
def hierarchy(location: str, db: DB, entity_type: Entity | None = None):
    # A location lookup is unique-or-ambiguous, not a list: fix the first page so
    # caller-supplied page/limit values cannot hide an existing single match.
    matches = candidates(db, Page(page=1, limit=50), location, entity_type, True)
    total = matches["pagination"]["total"]
    if not total:
        raise HTTPException(404, "Location not found")
    if total != 1 or not matches["results"]:
        return {"location": location, "resolution": "ambiguous" if total > 1 else "empty_page",
                "hierarchy": None, **matches}
    hit = matches["results"][0]
    kind, key = hit["entity_type"], hit["geo_id"]
    parents = {"locality": ("subdistrict", "subdistrict_ref"), "subdistrict": ("district", "district_ref"),
               "district": ("region", "region_ref")}
    chain = {}
    while key is not None:
        table, code = ENTITIES[kind]
        row = detail(db, table, "geo_id=? AND active=1", (key,))
        chain[kind] = {"geo_id": key, "code": row[code], "name_en": row["name_en"]}
        if kind == "region":
            break
        parent, column = parents[kind]
        if kind == "locality" and row[column] is None:
            parent, column = "district", "district_ref"
        kind, key = parent, row[column]
    return {"location": location, "resolution": "resolved" if "region" in chain else "unresolved",
            "hierarchy": chain}


@router.post("/validate-incident-location")
def validate_location(district_code: str, db: DB, locality_code: str | None = None):
    result = {"district_code": district_code, "locality_code": locality_code, "valid": False,
              "operationally_authorized": False, "supporting_records": 0}
    try:
        from .authorization import resolve_geographic_scope

        resolve_geographic_scope(district_code=district_code, locality_code=locality_code)
        d = district(district_code, db)
        loc = locality(locality_code, db) if locality_code is not None else None
    except HTTPException as exc:
        if exc.status_code != 404:
            if exc.status_code != 422:
                raise
        detail_text = str(exc.detail).upper()
        reason = (
            "QUARANTINED" if "QUARANTINED" in detail_text else
            "INACTIVE_GEOGRAPHIC_MAPPING" if "INACTIVE" in detail_text else
            "UNKNOWN_LOCATION" if "UNKNOWN" in detail_text else
            "DISTRICT_UNRESOLVED_OR_MISMATCH"
        )
        return {**result, "reason": reason}
    return {**result, "valid": True, "reason": "ADMINISTRATIVE_MATCH", "district_name": d["name_en"],
            "locality_name": loc["name_en"] if loc else "", "supporting_records": 2 if loc else 1}
