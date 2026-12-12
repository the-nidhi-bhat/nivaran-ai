"""Private local audio, image and document evidence. Bytes and version metadata share one SQLite row."""
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import io
import os
from pathlib import Path
import re
import struct
import uuid
import wave

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from starlette.datastructures import UploadFile

from .authorization import Actor, get_actor
from .db import atomic_transaction, connect
from .operations import _case_action

router = APIRouter(prefix="/api/private-evidence", tags=["private evidence"])
MAX_FILE = 2 * 1024 * 1024
MAX_REQUEST = MAX_FILE + 16384
FIELDS = "evidence_id,version,grievance_id,work_order_id,size,sha256,created_at"
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png"}
ALLOWED_DOCUMENT_TYPES = {"application/pdf"}
ALLOWED_TYPES = {"audio/wav", "audio/x-wav"} | ALLOWED_IMAGE_TYPES | ALLOWED_DOCUMENT_TYPES


def configure(path):
    root = Path(os.getenv("NIVARAN_PRIVATE_EVIDENCE_DIR") or Path(path).parent / ".nivaran-private").resolve()
    project = Path(__file__).resolve().parents[2]
    if root.is_relative_to(project / "frontend") or {"public", "static", "wwwroot"}.intersection(part.lower() for part in root.parts):
        raise ValueError("Private evidence requires a non-public directory")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(connect(path, isolation_level=None)) as operational, atomic_transaction(operational):
        operational.execute("""CREATE TABLE IF NOT EXISTS private_evidence_refs_v1(
            evidence_id TEXT NOT NULL, version INTEGER NOT NULL, grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
            work_order_id TEXT REFERENCES work_orders(work_order_id), owner INTEGER NOT NULL REFERENCES users(user_id),
            sha256 TEXT NOT NULL, PRIMARY KEY(evidence_id,version))""")
        operational.execute("""CREATE TABLE IF NOT EXISTS private_store_v1(
            singleton INTEGER PRIMARY KEY CHECK(singleton=1),store_id TEXT NOT NULL)""")
        entry = operational.execute("SELECT store_id FROM private_store_v1 WHERE singleton=1").fetchone()
        if entry:
            store_id = entry[0]
        else:
            legacy_id = sha256(str(Path(path).resolve()).encode()).hexdigest()
            store_id = legacy_id if (root / (legacy_id + ".sqlite")).is_file() else uuid.uuid4().hex
            operational.execute("INSERT INTO private_store_v1 VALUES(1,?)", (store_id,))
        if not re.fullmatch(r"(?:[0-9a-f]{32}|[0-9a-f]{64})", store_id):
            raise ValueError("Invalid private store identifier")
        target = root / (store_id + ".sqlite")
        if not target.is_file() and operational.execute("SELECT 1 FROM private_evidence_refs_v1 LIMIT 1").fetchone():
            raise RuntimeError("Restore the private evidence database before starting this instance")
    with closing(connect(str(target))) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS media_v1(
            evidence_id TEXT NOT NULL, version INTEGER NOT NULL, grievance_id TEXT NOT NULL,
            work_order_id TEXT, owner INTEGER NOT NULL, size INTEGER NOT NULL,
            sha256 TEXT NOT NULL, created_at TEXT NOT NULL, content BLOB NOT NULL,
            PRIMARY KEY(evidence_id,version))""")
        columns = {row[1] for row in db.execute("PRAGMA table_info(media_v1)").fetchall()}
        if "content_type" not in columns:
            db.execute("ALTER TABLE media_v1 ADD COLUMN content_type TEXT")
        if "filename" not in columns:
            db.execute("ALTER TABLE media_v1 ADD COLUMN filename TEXT")
        db.commit()
    return str(target)


def authorize(con, actor, gid, order, writing, uploader=None):
    if actor.role == "auditor":
        raise HTTPException(403, "Private evidence requires operational access")
    action = "read" if actor.role == "citizen" else "work_order.complete"
    row = _case_action(con, actor, gid, action)
    if actor.role != "citizen" and row["status"] == "DRAFT":
        raise HTTPException(403, "Citizen draft evidence is private")
    if (
        actor.role != "citizen"
        and (
            row["sensitive"] or row["identity_hiding"]
            or row["protected_disclosure_review"]
        )
            and not writing and uploader != actor.user_id):
        raise HTTPException(403, "Protected evidence is restricted to the citizen and its authorized uploader")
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


def validate_image_pdf(data: bytes, content_type: str) -> None:
    if content_type == "image/png":
        if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
            raise HTTPException(415, "Invalid PNG content")
        if data[12:16] != b"IHDR":
            raise HTTPException(415, "Invalid PNG content")
    elif content_type == "image/jpeg":
        if len(data) < 4 or data[:2] != b"\xff\xd8" or data[-2:] != b"\xff\xd9":
            raise HTTPException(415, "Invalid JPEG content")
    elif content_type == "application/pdf":
        if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-1024:]:
            raise HTTPException(415, "Invalid PDF content")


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
        if not isinstance(file, UploadFile) or file.content_type not in ALLOWED_TYPES:
            raise HTTPException(415, "A WAV, PNG, JPEG or PDF file is required")
        if not re.fullmatch(r"[\w .()-]{1,120}", file.filename or ""):
            raise HTTPException(422, "Invalid evidence filename")
        allowed_suffixes = {
            "audio/wav": ".wav", "audio/x-wav": ".wav",
            "image/png": ".png", "image/jpeg": ".jpg",
            "application/pdf": ".pdf",
        }
        if not (file.filename or "").lower().endswith(allowed_suffixes[file.content_type]):
            raise HTTPException(422, "Evidence filename extension does not match content")
        data = await file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "Evidence exceeds file limit")
    if file.content_type in {"audio/wav", "audio/x-wav"}:
        try:
            if data[:4] != b"RIFF" or int.from_bytes(data[4:8], "little") + 8 != len(data):
                raise ValueError
            with wave.open(io.BytesIO(data)) as wav:
                frames = wav.getnframes()
                if not frames or wav.getnchannels() not in (1, 2) or not 8000 <= wav.getframerate() <= 96000:
                    raise ValueError
                if len(wav.readframes(frames)) != frames * wav.getsampwidth() * wav.getnchannels():
                    raise ValueError
        except (wave.Error, EOFError, ValueError, OverflowError, struct.error):
            raise HTTPException(415, "Invalid PCM WAV content")
    else:
        validate_image_pdf(data, file.content_type)
    return data, file.content_type, file.filename


@router.post("/cases/{gid}", status_code=201, openapi_extra={"requestBody": {"required": True, "content": {
    "multipart/form-data": {"schema": {"type": "object", "required": ["file"],
        "properties": {"file": {"type": "string", "format": "binary"}}}}}}})
async def upload(gid: str, request: Request, work_order_id: str | None = None,
                 previous_id: str | None = None, expected_version: int | None = None,
                 actor: Actor = Depends(get_actor)):
    with closing(connect(request.app.state.db_path)) as con:
        authorize(con, actor, gid, work_order_id, True)
    data, content_type, filename = await read_audio(request)
    with closing(connect(request.app.state.db_path, isolation_level=None)) as con:
        con.execute("ATTACH DATABASE ? AS private", (request.app.state.private_evidence_path,))
        with atomic_transaction(con):
            authorize(con, actor, gid, work_order_id, True)
            eid, version = uuid.uuid4().hex, 1
            if previous_id:
                previous = con.execute("SELECT owner,grievance_id,work_order_id,version FROM private.media_v1 WHERE evidence_id=? ORDER BY version DESC LIMIT 1",
                                       (previous_id,)).fetchone()
                if not previous or (previous["owner"], previous["grievance_id"], previous["work_order_id"]) != (actor.user_id, gid, work_order_id):
                    raise HTTPException(404, "Evidence not found")
                if previous["version"] != expected_version:
                    raise HTTPException(409, "Evidence version conflict")
                eid, version = previous_id, expected_version + 1
            used, personal, total_rows, owner_rows = con.execute("""SELECT coalesce(sum(size),0),
                coalesce(sum(CASE WHEN owner=? THEN size ELSE 0 END),0), count(*),count(CASE WHEN owner=? THEN 1 END) FROM private.media_v1""",
                (actor.user_id, actor.user_id)).fetchone()
            if (used + len(data) > 256 * MAX_FILE or personal + len(data) > 16 * MAX_FILE
                    or total_rows >= 10000 or owner_rows >= 500):
                raise HTTPException(507, "Private evidence quota reached")
            con.execute("INSERT INTO private.media_v1 VALUES(?,?,?,?,?,?,?,?,?,?,?)", (
                eid, version, gid, work_order_id, actor.user_id, len(data), sha256(data).hexdigest(),
                datetime.now(timezone.utc).isoformat(), data, content_type, filename))
            con.execute("INSERT INTO private_evidence_refs_v1 VALUES(?,?,?,?,?,?)",
                        (eid, version, gid, work_order_id, actor.user_id, sha256(data).hexdigest()))
            return {"evidence_id": eid, "version": version}


@router.get("/{eid}/versions/{version}")
def retrieve(eid: str, version: int, request: Request, download: bool = False, actor: Actor = Depends(get_actor)):
    with closing(connect(request.app.state.db_path)) as con:
        con.execute("ATTACH DATABASE ? AS private", (request.app.state.private_evidence_path,))
        row = con.execute(f"SELECT {FIELDS},owner FROM private.media_v1 WHERE evidence_id=? AND version=?",
                          (eid, version)).fetchone()
        if not row:
            raise HTTPException(404, "Evidence not found")
        authorize(con, actor, row["grievance_id"], row["work_order_id"], False, row["owner"])
        if not download:
            return JSONResponse({key: row[key] for key in row.keys() if key != "owner"}, headers={"Cache-Control": "no-store"})
        media = con.execute("SELECT content,content_type,filename FROM private.media_v1 WHERE evidence_id=? AND version=?",
                            (eid, version)).fetchone()
        content = media["content"]
    if sha256(content).hexdigest() != row["sha256"]:
        raise HTTPException(500, "Stored evidence failed integrity verification")
    safe_name = re.sub(r"[^A-Za-z0-9_. -]", "_", media["filename"] or "evidence.bin")[:120]
    return Response(content, media_type=media["content_type"] or "application/octet-stream", headers={
        "Content-Disposition": f'attachment; filename="{safe_name}"', "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff"})
