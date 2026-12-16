"""Opt-in Windows review entry point. Never imported by the deployed API."""
import asyncio
import hashlib
from contextlib import closing
import sqlite3
import json
import os
from pathlib import Path
import secrets
import time
from datetime import datetime

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse, Response
from app.main import app

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/rc-dec15.sqlite3"
KEY = os.environ.pop("NIVARAN_REVIEW_KEY", "")
ROLES = {"citizen":"citizen", "officer":"officer", "admin":"regional_admin", "auditor":"auditor"}
sessions = {}
lock = asyncio.Lock()


def read_password(role):
    """Unprotect in the current Windows user context without child processes."""
    import ctypes as ct
    from ctypes import wintypes as wt

    class Blob(ct.Structure):
        _fields_ = [("size", wt.DWORD), ("data", ct.c_void_p)]

    file = ROOT/".acceptance-private"/"nivaran-demo-credentials.protected"
    if file.is_symlink() or not file.is_file():
        raise ValueError()
    encrypted = file.read_bytes()
    source = ct.create_string_buffer(encrypted)
    src = Blob(len(encrypted), ct.addressof(source))
    clear = Blob()
    # CRYPTPROTECT_UI_FORBIDDEN prevents interactive prompts in the API.
    if not ct.windll.crypt32.CryptUnprotectData(
        ct.byref(src), None, None, None, None, 1, ct.byref(clear)
    ):
        raise ValueError()
    try:
        value = json.loads(ct.string_at(clear.data, clear.size))[role]
        if not isinstance(value, str) or not value:
            raise ValueError()
        return value
    finally:
        ct.memset(clear.data, 0, clear.size)
        ct.windll.kernel32.LocalFree(ct.c_void_p(clear.data))


def synthetic_database():
    # Pin the reference identifiers of the approved 20 mock departments.
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro", uri=True, timeout=1)) as conn:
        rows = conn.execute(
            "SELECT department_id,source,mock_webhook_id FROM departments ORDER BY department_id"
        ).fetchall()
        if hashlib.sha256(repr(rows).encode()).hexdigest() != (
            "707e20181314a9991b18f635dfd985e3f4438fbe1895e34a32ab58c264582493"
        ):
            return False
        return all(conn.execute(
            "SELECT 1 FROM users WHERE username=? AND role=? AND is_active=1",
            ("demo-"+role.replace("_","-"), role)
        ).fetchone() for role in ROLES.values())


def enabled(request):
    return (os.name=="nt" and os.getenv("NIVARAN_LOCAL_DEMO")=="1"
            and os.getenv("NODE_ENV")=="development" and len(KEY)>=48
            and request.client.host=="127.0.0.1" and request.headers.get("host")=="127.0.0.1:8320"
            and secrets.compare_digest(request.headers.get("x-review-key",""),KEY)
            and DB.is_file() and not DB.is_symlink()
            and Path(os.environ["NIVARAN_DB_PATH"]).resolve()==DB.resolve()
            and Path(request.app.state.db_path).resolve()==DB.resolve()
            and synthetic_database())


@app.middleware("http")
async def review(request: Request, call_next):
    if request.url.path != "/_review":
        return await call_next(request)
    if request.method!="POST" or not enabled(request):
        return Response(status_code=404)
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://127.0.0.1:8320",trust_env=False) as client:
            return await dispatch(request,client)
    except Exception:
        return Response(status_code=503)


async def dispatch(request,client):
    for sid,(_,expiration) in list(sessions.items()):
        if expiration<=time.time():
            sessions.pop(sid,None)
    sid=request.headers.get("x-review-id","")
    mode=request.headers.get("x-review-action")
    if mode in ROLES or mode=="check":
        health=(await client.get("/health")).json()
        if health.get("mock_only") is not True or health.get("dataset_scope")!="SYNTHETIC_NANDED_DISTRICT":
            return Response(status_code=403)
        if mode=="check":
            return Response(status_code=204)
        if lock.locked() or len(sessions)>=64:
            return Response(status_code=429)
        async with lock:
            role=ROLES[mode]
            password=await asyncio.to_thread(read_password,role)
            name="demo-"+role.replace("_","-")
            login=await client.post("/api/auth/login",json={"identifier":name,"password":password})
            if login.status_code!=200:
                return Response(status_code=login.status_code)
            data=login.json()
            user=data["user"]
            expiry=datetime.fromisoformat(data["expires_at"]).timestamp()
            if (user["role"]!=role or user["username"]!=name or not user["is_active"]
                    or user["role_metadata"]["dashboard"]!=role or expiry<=time.time()):
                return Response(status_code=403)
            if sid in sessions:
                old,_=sessions.pop(sid)
                await client.post("/api/auth/logout",headers={"Authorization":"Bearer "+old})
            handle=secrets.token_hex(32)
            sessions[handle]=(data["access_token"],expiry)
            return JSONResponse({"expires":int(expiry*1000)}, headers={"x-review-id":handle})
    if mode!="request" or sid not in sessions:
        return Response(status_code=401)
    token,_=sessions[sid]
    path=request.headers["x-review-path"]
    method=request.headers["x-review-method"]
    url=httpx.URL(path)
    if (url.is_absolute_url or url.host or not url.path.startswith("/api/") or
            any(x in url.path for x in ("..","\\","%","//")) or method not in ("GET","POST","PUT","PATCH","DELETE")):
        return Response(status_code=403)
    if url.path.startswith("/api/auth/") and url.path not in ("/api/auth/me","/api/auth/logout","/api/auth/sessions"):
        return Response(status_code=403)
    headers={"Authorization":"Bearer "+token}
    for key in ("content-type","idempotency-key","x-citizen-token"):
        if key in request.headers:
            headers[key]=request.headers[key]
    res=await client.request(method,path,content=await request.body(),headers=headers)
    if res.status_code==401 or url.path=="/api/auth/logout" and res.is_success:
        sessions.pop(sid,None)
    if token.encode() in res.content or b'"access_token"' in res.content:
        return Response(status_code=502)
    return Response(res.content,status_code=res.status_code,media_type=res.headers.get("content-type"))
