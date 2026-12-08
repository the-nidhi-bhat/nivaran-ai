"""Local recovery codes. Staff need a current direct administrator approval."""
from contextlib import closing
from hashlib import sha256
import secrets
import time
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from argon2.exceptions import VerificationError, InvalidHashError
from .auth import CurrentUser, _PASSWORD_HASHER, _consume_login_attempt, _set_no_store, _utc_iso
from .authorization import Actor, get_actor, require_roles, scope_contains, case_scope_from_row
from .db import connect, atomic_transaction

router = APIRouter(prefix="/api/auth", tags=["account lifecycle"])


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: SecretStr = Field(min_length=1, max_length=128)


class Change(Credentials):
    new_password: SecretStr = Field(min_length=12, max_length=128)


class Reset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recovery_code: SecretStr = Field(min_length=16, max_length=128)
    new_password: SecretStr = Field(min_length=12, max_length=128)


def configure(path):
    with closing(connect(path)) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS recovery_codes_v1(
            owner INTEGER PRIMARY KEY REFERENCES users(user_id),digest TEXT UNIQUE NOT NULL,
            expires INTEGER NOT NULL, approved_by INTEGER, approval_expires INTEGER)""")


def limit(request, key):
    retry = _consume_login_attempt(request.app.state.db_path, key, request.client.host if request.client else "unknown")
    if retry:
        raise HTTPException(429, "Try again later", headers={"Retry-After": str(retry)})


def check_password(con, user, password):
    row = con.execute("SELECT password_hash FROM users WHERE user_id=? AND is_active=1", (user,)).fetchone()
    try:
        if row and _PASSWORD_HASHER.verify(row[0], password.get_secret_value()):
            return
    except (VerificationError, InvalidHashError):
        pass
    raise HTTPException(401, "Invalid credentials")


def audit(con, actor, target, action):
    con.execute("INSERT INTO auth_audit_events VALUES(?,?,?,?,?)", (str(uuid4()), actor, target, action, _utc_iso()))


def replace_password(con, owner, new_password, action):
    digest = _PASSWORD_HASHER.hash(new_password.get_secret_value())
    con.execute("UPDATE users SET password_hash=? WHERE user_id=?", (digest, owner))
    con.execute("DELETE FROM recovery_codes_v1 WHERE owner=?", (owner,))
    con.execute("UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL", (int(time.time()), owner))
    audit(con, owner, owner, action)


@router.post("/password")
def change(body: Change, request: Request, user: CurrentUser):
    limit(request, "password:" + str(user["user_id"]))
    with closing(connect(request.app.state.db_path)) as con, atomic_transaction(con):
        check_password(con, user["user_id"], body.password)
        replace_password(con, user["user_id"], body.new_password, "PASSWORD_CHANGED")
    return {"login_required": True}


@router.post("/recovery-code")
def issue(body: Credentials, request: Request, response: Response, user: CurrentUser):
    owner = user["user_id"]
    limit(request, "recovery-issue:" + str(owner))
    with closing(connect(request.app.state.db_path)) as con, atomic_transaction(con):
        check_password(con, owner, body.password)
        code = secrets.token_urlsafe(32)
        expires = int(time.time()) + 30 * 86400
        con.execute("INSERT OR REPLACE INTO recovery_codes_v1(owner,digest,expires) VALUES(?,?,?)",
                    (owner, sha256(code.encode()).hexdigest(), expires))
        audit(con, owner, owner, "RECOVERY_CODE_ISSUED")
    _set_no_store(response)
    return {"recovery_code": code, "expires_at": expires}


def staff_authority(con, admin, target):
    row = con.execute("""SELECT s.*,u.role FROM staff_provisioning p JOIN users u ON u.user_id=p.user_id
        JOIN user_authorization_scopes s ON s.user_id=u.user_id
        WHERE u.user_id=? AND u.is_active=1 AND p.provisioned_by_user_id=?""", (target, admin)).fetchone()
    manager = con.execute("""SELECT s.* FROM users u JOIN user_authorization_scopes s ON s.user_id=u.user_id
        WHERE u.user_id=? AND u.role='regional_admin' AND u.is_active=1""", (admin,)).fetchone()
    import json
    return (row and manager and row["role"] in json.loads(manager["provisioning_roles"])
            and case_scope_from_row(manager) and case_scope_from_row(row)
            and scope_contains(case_scope_from_row(manager), case_scope_from_row(row)))


@router.post("/staff/{target}/authorize-recovery")
def approve(target: int, request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "regional_admin")
    with closing(connect(request.app.state.db_path)) as con, atomic_transaction(con):
        if target == actor.user_id or not staff_authority(con, actor.user_id, target):
            raise HTTPException(403, "Outside recovery authority")
        if not con.execute("UPDATE recovery_codes_v1 SET approved_by=?,approval_expires=? WHERE owner=? AND expires>?",
                           (actor.user_id, int(time.time()) + 900, target, int(time.time()))).rowcount:
            raise HTTPException(409, "Staff member needs an enrolled recovery code")
        audit(con, actor.user_id, target, "STAFF_RECOVERY_AUTHORIZED")
    return {"authorized": True}


@router.post("/recover")
def recover(body: Reset, request: Request):
    limit(request, "recover")
    now = int(time.time())
    with closing(connect(request.app.state.db_path)) as con, atomic_transaction(con):
        row = con.execute("""SELECT r.*,u.role FROM recovery_codes_v1 r JOIN users u ON u.user_id=r.owner
            WHERE r.digest=? AND r.expires>? AND u.is_active=1""",
            (sha256(body.recovery_code.get_secret_value().encode()).hexdigest(), now)).fetchone()
        if not row or (row["role"] != "citizen" and
            (not row["approval_expires"] or row["approval_expires"] <= now or
             not staff_authority(con, row["approved_by"], row["owner"]))):
            raise HTTPException(401, "Invalid recovery credential")
        replace_password(con, row["owner"], body.new_password, "PASSWORD_RECOVERED")
    return {"login_required": True}


@router.get("/sessions")
def sessions(request: Request, user: CurrentUser):
    with closing(connect(request.app.state.db_path)) as con:
        rows = con.execute("""SELECT session_id,created_at,expires_at FROM sessions WHERE user_id=?
            AND revoked_at IS NULL AND expires_at>? ORDER BY created_at DESC""", (user["user_id"], int(time.time())))
        return {"sessions": [dict(row) for row in rows]}


@router.delete("/sessions/{sid}")
def revoke(sid: str, request: Request, user: CurrentUser):
    with closing(connect(request.app.state.db_path)) as con, atomic_transaction(con):
        if not con.execute("UPDATE sessions SET revoked_at=? WHERE session_id=? AND user_id=? AND revoked_at IS NULL",
                           (int(time.time()), sid, user["user_id"])).rowcount:
            raise HTTPException(404, "Session not found")
        audit(con, user["user_id"], user["user_id"], "SESSION_REVOKED")
    return {"revoked": True}
