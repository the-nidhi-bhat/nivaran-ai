"""Private local PCM audio evidence. Bytes and version metadata share one SQLite row."""
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import io
import os
from pathlib import Path
import re
import uuid
import wave

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from starlette.datastructures import UploadFile

from .authorization import Actor, get_actor
from .db import atomic_transaction, connect
from .operations import _case_action

router = APIRouter(prefix="/api/private-evidence", tags=["private evidence"])
MAX_FILE = 2 * 1024 * 1024
MAX_REQUEST = MAX_FILE + 16384
FIELDS = "evidence_id,version,grievance_id,work_order_id,size,sha256,created_at"


def configure(path):
    root = Path(os.getenv("NIVARAN_PRIVATE_EVIDENCE_DIR") or Path(path).parent / ".nivaran-private").resolve()
    project = Path(__file__).resolve().parents[2]
    if any(root.is_relative_to(project / name) for name in ("frontend", "public", "static")):
        raise ValueError("Private evidence requires a non-public directory")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = sha256(str(Path(path).resolve()).encode()).hexdigest() + ".sqlite"
    target = root / name
    with closing(connect(str(target))) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS media_v1(
            evidence_id TEXT NOT NULL, version INTEGER NOT NULL, grievance_id TEXT NOT NULL,
            work_order_id TEXT, owner INTEGER NOT NULL, size INTEGER NOT NULL,
            sha256 TEXT NOT NULL, created_at TEXT NOT NULL, content BLOB NOT NULL,
            PRIMARY KEY(evidence_id,version))""")
    return str(target)


def authorize(con, actor, gid, order, writing):
    if actor.role == "auditor":
        raise HTTPException(403, "Private evidence requires operational access")
    action = "read" if actor.role == "citizen" else "work_order.complete"
    row = _case_action(con, actor, gid, action)
    if actor.role != "citizen" and (row["sensitive"] or row["identity_hiding"]):
        raise HTTPException(403, "Protected evidence is restricted to its citizen")
    if order:
        work = con.execute("SELECT * FROM work_orders WHERE grievance_id=? AND work_order_id=?",
                           (gid, order)).fetchone()
        if not work:
            raise HTTPException(404, "Work order not found")
        if writing and (work["state"] == "COMPLETED" or
                        actor.role == "officer" and work["assigned_to_user_id"] not in (None, actor.user_id)):
            raise HTTPException(409, "Work order does not accept this upload")
    elif writing and actor.role != "citizen":
        raise HTTPException(403, "Staff uploads require a work order")


async def read_audio(request):
    # Bound the entire multipart envelope, including chunked requests, before parsing.
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_REQUEST:
            raise HTTPException(413, "Evidence exceeds upload limit")
        body.extend(chunk)
    async def receive():
        return {"type": "http.request", "body": bytes(body), "more_body": False}
    bounded = Request(request.scope, receive)
    async with bounded.form(max_files=1, max_fields=0) as form:
        file = form.get("file")
        if not isinstance(file, UploadFile) or file.content_type not in {"audio/wav", "audio/x-wav"}:
            raise HTTPException(415, "A PCM WAV file is required")
        if not re.fullmatch(r"[\w -]{1,80}\.wav", file.filename or "", re.I):
            raise HTTPException(422, "Invalid WAV filename")
        data = await file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "Evidence exceeds file limit")
    try:
        if data[:4] != b"RIFF" or int.from_bytes(data[4:8], "little") + 8 != len(data):
            raise ValueError
        with wave.open(io.BytesIO(data)) as wav:
            frames = wav.getnframes()
            if not frames or wav.getnchannels() not in (1, 2) or not 8000 <= wav.getframerate() <= 96000:
                raise ValueError
            if len(wav.readframes(frames)) != frames * wav.getsampwidth() * wav.getnchannels():
                raise ValueError
    except (wave.Error, EOFError, ValueError, OverflowError):
        raise HTTPException(415, "Invalid PCM WAV content")
    return data


@router.post("/cases/{gid}", status_code=201)
async def upload(gid: str, request: Request, work_order_id: str | None = None,
                 previous_id: str | None = None, expected_version: int | None = None,
                 actor: Actor = Depends(get_actor)):
    with closing(connect(request.app.state.db_path)) as con:
        authorize(con, actor, gid, work_order_id, True)
    data = await read_audio(request)
    with closing(connect(request.app.state.db_path, isolation_level=None)) as con:
        con.execute("ATTACH DATABASE ? AS private", (request.app.state.private_evidence_path,))
        with atomic_transaction(con):
            authorize(con, actor, gid, work_order_id, True)
            eid, version = uuid.uuid4().hex, 1
            if previous_id:
                previous = con.execute("SELECT * FROM private.media_v1 WHERE evidence_id=? ORDER BY version DESC LIMIT 1",
                                       (previous_id,)).fetchone()
                if not previous or (previous["owner"], previous["grievance_id"], previous["work_order_id"]) != (actor.user_id, gid, work_order_id):
                    raise HTTPException(404, "Evidence not found")
                if previous["version"] != expected_version:
                    raise HTTPException(409, "Evidence version conflict")
                eid, version = previous_id, expected_version + 1
            used, personal = con.execute("""SELECT coalesce(sum(size),0),
                coalesce(sum(CASE WHEN owner=? THEN size ELSE 0 END),0) FROM private.media_v1""",
                (actor.user_id,)).fetchone()
            if used + len(data) > 256 * MAX_FILE or personal + len(data) > 16 * MAX_FILE:
                raise HTTPException(507, "Private evidence quota reached")
            con.execute("INSERT INTO private.media_v1 VALUES(?,?,?,?,?,?,?,?,?)", (
                eid, version, gid, work_order_id, actor.user_id, len(data), sha256(data).hexdigest(),
                datetime.now(timezone.utc).isoformat(), data))
            return {"evidence_id": eid, "version": version}


@router.get("/{eid}/versions/{version}")
def retrieve(eid: str, version: int, request: Request, download: bool = False, actor: Actor = Depends(get_actor)):
    with closing(connect(request.app.state.db_path)) as con:
        con.execute("ATTACH DATABASE ? AS private", (request.app.state.private_evidence_path,))
        row = con.execute(f"SELECT {FIELDS} FROM private.media_v1 WHERE evidence_id=? AND version=?",
                          (eid, version)).fetchone()
        if not row:
            raise HTTPException(404, "Evidence not found")
        authorize(con, actor, row["grievance_id"], row["work_order_id"], False)
        if not download:
            from fastapi.responses import JSONResponse
            return JSONResponse(dict(row), headers={"Cache-Control": "no-store"})
        content = con.execute("SELECT content FROM private.media_v1 WHERE evidence_id=? AND version=?",
                              (eid, version)).fetchone()[0]
    if sha256(content).hexdigest() != row["sha256"]:
        raise HTTPException(500, "Stored evidence failed integrity verification")
    return Response(content, media_type="application/octet-stream", headers={
        "Content-Disposition": 'attachment; filename="evidence.wav"', "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff"})
