"""A citizen authorizes one helper to prepare one routine draft."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .authorization import Actor, get_actor, require_roles
from .db import connect, atomic_transaction

router = APIRouter(prefix="/api/saathi", tags=["Saathi"])
TEXT = {
    "en": "My helper may prepare one routine draft. Only I can submit it. I can revoke this permission.",
    "hi": "मेरा सहायक एक सामान्य शिकायत का मसौदा बना सकता है। केवल मैं इसे जमा कर सकता हूँ। मैं अनुमति वापस ले सकता हूँ।",
    "mr": "माझा मदतनीस एका सामान्य तक्रारीचा मसुदा तयार करू शकतो. फक्त मी तो सादर करू शकतो. मी परवानगी मागे घेऊ शकतो.",
}


class Grant(BaseModel):
    model_config = ConfigDict(extra="forbid")
    helper_user_id: int
    language: Literal["en", "hi", "mr"]
    accepted: Literal[True]
    allow_clarification: bool = False
    minutes: int = Field(ge=1, le=1440)


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["create", "clarify"]
    fields: dict[str, str] = Field(min_length=1, max_length=8)


def configure(path):
    with closing(connect(path)) as con:
        con.executescript("""CREATE TABLE IF NOT EXISTS saathi_grants_v1(
            id TEXT PRIMARY KEY,owner INTEGER NOT NULL REFERENCES users(user_id),helper INTEGER NOT NULL REFERENCES users(user_id),
            expires TEXT NOT NULL,language TEXT NOT NULL,clarify INTEGER NOT NULL,revoked INTEGER NOT NULL DEFAULT 0,
            gid TEXT UNIQUE REFERENCES grievances(grievance_id));
            CREATE TABLE IF NOT EXISTS saathi_actions_v1(id INTEGER PRIMARY KEY,consent TEXT NOT NULL REFERENCES saathi_grants_v1(id),
            actor INTEGER NOT NULL,action TEXT NOT NULL,at TEXT NOT NULL);""")


def audit(con, cid, actor, action):
    con.execute("INSERT INTO saathi_actions_v1(consent,actor,action,at) VALUES(?,?,?,?)",
                (cid, actor.user_id, action, datetime.now(timezone.utc).isoformat()))


@router.get("/consent-text")
def consent_text():
    return {"version": 1, "translations": TEXT}


@router.post("/consents", status_code=201)
def grant(body: Grant, request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "citizen")
    with closing(connect(request.app.state.db_path, isolation_level=None)) as con, atomic_transaction(con):
        if body.helper_user_id == actor.user_id or not con.execute(
            "SELECT 1 FROM users WHERE user_id=? AND role='citizen' AND is_active=1",
            (body.helper_user_id,)).fetchone():
            raise HTTPException(422, "Ineligible helper")
        cid = str(uuid4())
        expires = (datetime.now(timezone.utc) + timedelta(minutes=body.minutes)).isoformat()
        con.execute("INSERT INTO saathi_grants_v1(id,owner,helper,expires,language,clarify) VALUES(?,?,?,?,?,?)",
                    (cid, actor.user_id, body.helper_user_id, expires, body.language, body.allow_clarification))
        audit(con, cid, actor, "consent_v1_granted")
        return {"consent_id": cid, "expires": expires, "text": TEXT[body.language]}


@router.delete("/consents/{cid}")
def revoke(cid: str, request: Request, actor: Actor = Depends(get_actor)):
    with closing(connect(request.app.state.db_path, isolation_level=None)) as con, atomic_transaction(con):
        row = con.execute("SELECT revoked FROM saathi_grants_v1 WHERE id=? AND owner=?", (cid, actor.user_id)).fetchone()
        if not row:
            raise HTTPException(404, "Consent not found")
        if not row[0]:
            con.execute("UPDATE saathi_grants_v1 SET revoked=1 WHERE id=?", (cid,))
            audit(con, cid, actor, "revoked")
        return {"revoked": True}


@router.post("/consents/{cid}/draft")
def assist(cid: str, body: Change, request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "citizen")
    with closing(connect(request.app.state.db_path, isolation_level=None)) as con, atomic_transaction(con):
        row = con.execute("""SELECT s.* FROM saathi_grants_v1 s JOIN users u ON u.user_id=s.owner
            WHERE s.id=? AND s.helper=? AND u.is_active=1""", (cid, actor.user_id)).fetchone()
        if not row or row["revoked"] or row["expires"] <= datetime.now(timezone.utc).isoformat():
            raise HTTPException(403, "Active consent required")
        if body.action == "create" and row["gid"]:
            raise HTTPException(409, "Consent already has a draft")
        if body.action == "clarify" and (not row["clarify"] or not row["gid"]):
            raise HTTPException(403, "Clarification outside consent")
        gid = request.app.state.assisted_draft(con, row, body)
        con.execute("UPDATE saathi_grants_v1 SET gid=? WHERE id=?", (gid, cid))
        audit(con, cid, actor, body.action)
        return {"grievance_id": gid, "status": "DRAFT", "confirmation_required": True}


@router.get("/consents/{cid}")
def consent_history(cid: str, request: Request, actor: Actor = Depends(get_actor)):
    with closing(connect(request.app.state.db_path)) as con:
        row = con.execute("""SELECT id,owner,helper,gid,expires,language,clarify,revoked FROM saathi_grants_v1
            WHERE id=? AND owner=?""", (cid, actor.user_id)).fetchone()
        if not row:
            raise HTTPException(404, "Consent not found")
        actions = con.execute("SELECT actor,action,at FROM saathi_actions_v1 WHERE consent=? ORDER BY id", (cid,))
        return {"consent": dict(row), "consent_version": 1, "text": TEXT[row["language"]],
                "actions": [dict(action) for action in actions]}
