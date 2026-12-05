"""Account-scoped Setu operation journal and optimistic draft synchronization."""
from contextlib import closing
from hashlib import sha256
import json
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from .authorization import Actor, get_actor, require_roles
from .db import connect, atomic_transaction

router = APIRouter(prefix="/api/setu", tags=["Setu"])


class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: UUID
    draft_id: UUID
    action: Literal["create", "edit", "confirm"]
    expected_version: int = Field(ge=0)
    fields: dict[str, str] = Field(default_factory=dict, max_length=8)
    citizen_confirmed: bool = False


class Batch(BaseModel):
    operations: list[dict] = Field(min_length=1, max_length=25)


def configure(path):
    with closing(connect(path)) as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS setu_drafts_v1(owner INTEGER NOT NULL REFERENCES users(user_id),
            client_id TEXT NOT NULL, gid TEXT NOT NULL UNIQUE REFERENCES grievances(grievance_id),
            version INTEGER NOT NULL, PRIMARY KEY(owner,client_id));
        CREATE TABLE IF NOT EXISTS setu_intents_v1(owner INTEGER NOT NULL REFERENCES users(user_id),
            op TEXT NOT NULL,digest TEXT NOT NULL,PRIMARY KEY(owner,op));
        CREATE TABLE IF NOT EXISTS setu_receipts_v1(owner INTEGER NOT NULL REFERENCES users(user_id),
            op TEXT NOT NULL, digest TEXT NOT NULL, receipt TEXT NOT NULL, PRIMARY KEY(owner,op));
        CREATE TRIGGER IF NOT EXISTS setu_version_v1 AFTER UPDATE ON grievances
            BEGIN UPDATE setu_drafts_v1 SET version=version+1 WHERE gid=NEW.grievance_id; END;
        """)


def apply(request, actor, operation):
    op = str(operation.operation_id)
    draft = str(operation.draft_id)
    digest = sha256(json.dumps(operation.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    # Remember the payload even if a dependency is missing or business validation fails.
    with closing(connect(request.app.state.db_path, isolation_level=None)) as intent, atomic_transaction(intent):
        intent.execute("INSERT OR IGNORE INTO setu_intents_v1 VALUES(?,?,?)", (actor.user_id, op, digest))
        known = intent.execute("SELECT digest FROM setu_intents_v1 WHERE owner=? AND op=?", (actor.user_id, op)).fetchone()
        if known[0] != digest:
            return {"state": "conflict", "reason": "operation_payload_changed"}
    with closing(connect(request.app.state.db_path, isolation_level=None)) as con, atomic_transaction(con):
        old = con.execute("SELECT digest,receipt FROM setu_receipts_v1 WHERE owner=? AND op=?",
                          (actor.user_id, op)).fetchone()
        if old:
            if old["digest"] != digest:
                return {"state": "conflict", "reason": "operation_payload_changed"}
            return json.loads(old["receipt"])
        row = con.execute("SELECT gid,version FROM setu_drafts_v1 WHERE owner=? AND client_id=?",
                          (actor.user_id, draft)).fetchone()
        if operation.action != "create" and not row:
            return {"state": "pending", "reason": "missing_draft"}
        if operation.expected_version != (row["version"] if row else 0) or (operation.action == "create" and row):
            return {"state": "conflict", "current_version": row["version"] if row else 0}
        gid = request.app.state.setu_mutate(con, actor, operation, row)
        if not row:
            con.execute("INSERT INTO setu_drafts_v1 VALUES(?,?,?,1)", (actor.user_id, draft, gid))
        version = con.execute("SELECT version FROM setu_drafts_v1 WHERE gid=?", (gid,)).fetchone()[0]
        receipt = {"state": "accepted", "grievance_id": gid, "version": version,
                   "receipt_id": str(uuid4()), "action": operation.action}
        con.execute("INSERT INTO setu_receipts_v1 VALUES(?,?,?,?)", (actor.user_id, op, digest, json.dumps(receipt)))
        return receipt


@router.post("/sync")
def sync(batch: Batch, request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "citizen")
    results = []
    for index, item in enumerate(batch.operations):
        try:
            op = Operation.model_validate(item)
        except ValidationError:
            results.append({"index": index, "state": "rejected", "reason": "invalid_operation"})
            continue
        try:
            result = apply(request, actor, op)
        except ValidationError:
            result = {"state": "rejected", "reason": "invalid_draft_fields"}
        except HTTPException as exc:
            result = {"state": "conflict" if exc.status_code == 409 else "rejected", "reason": exc.detail}
        results.append({"operation_id": str(op.operation_id), **result})
    return {"operations": results}


@router.get("/receipts/{operation_id}")
def recover(operation_id: UUID, request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "citizen")
    with closing(connect(request.app.state.db_path)) as con:
        row = con.execute("SELECT receipt FROM setu_receipts_v1 WHERE owner=? AND op=?",
                          (actor.user_id, str(operation_id))).fetchone()
    if not row:
        raise HTTPException(404, "Receipt not found")
    return json.loads(row[0])


@router.get("/drafts/{draft_id}")
def current_draft(draft_id: UUID, request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "citizen")
    with closing(connect(request.app.state.db_path)) as con:
        row = con.execute("""SELECT d.gid AS grievance_id,d.version,g.status,g.description_private AS description,
            g.broad_location,g.category_id,a.district_code,a.subdistrict_code,a.locality_code
            FROM setu_drafts_v1 d JOIN grievances g ON g.grievance_id=d.gid
            JOIN grievance_authorization a ON a.grievance_id=d.gid
            WHERE d.owner=? AND a.owner_user_id=d.owner AND d.client_id=?""",
            (actor.user_id,str(draft_id))).fetchone()
        if not row:
            raise HTTPException(404, "Draft not found")
        from fastapi.responses import JSONResponse
        return JSONResponse(dict(row), headers={"Cache-Control":"no-store"})
