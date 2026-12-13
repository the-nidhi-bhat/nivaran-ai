"""NIVARAN day-one vertical slice. All decisions are deterministic; no AI model is wired yet."""
from contextlib import asynccontextmanager, nullcontext
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import hmac
import json
import logging
import os
import sqlite3
from pathlib import Path
import re
import secrets
import time
import uuid

from argon2 import PasswordHasher

from fastapi import FastAPI, HTTPException, Header, Query, UploadFile, File, Form, Depends, Request, Response
from fastapi import Body
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
import tempfile
import wave

from .db import (
    DEFAULT_DATA_DIR,
    atomic_transaction,
    connect,
    ensure_workflow_schema,
    init_db,
)
from . import prooflock_deadlines, private_evidence, setu, saathi, trust_certificates, account_lifecycle, research_workflows
from .auth import ensure_auth_schema, router as auth_router
from .authorization import (
    Actor,
    case_scope_from_row,
    ensure_authorization_schema,
    get_actor,
    get_optional_actor,
    require_case_access,
    require_citizen_case,
    require_group_access,
    require_roles,
    resolve_geographic_scope,
    save_grievance_authorization,
    visible_case_rows,
)
from .geography import ensure_demo_snapshot, geography_health, router as geography_router
from .governance import (
    ensure_governance_schema,
    router as governance_router,
    snapshot_category_policy,
)
from .operations import (
    ensure_operations_schema,
    ensure_review_work_order_record,
    router as operations_router,
)
from .observability.local import trace, trace_context
from .policy import (
    CategoryPolicy,
    ClosureEvidence,
    Decision,
    evaluate_auto_close,
    evaluate_category_policy,
    requires_human_review,
)
from .intake.protection import analyze_protected_disclosure
from .intake.sufficiency import evaluate_sufficiency
from .insights import incident_analysis, sla_watch
from .retrieval.query import search as retrieval_search

logger = logging.getLogger(__name__)
FRONTEND_PATH = Path(__file__).resolve().parents[2] / 'frontend' / 'index.html'

def now() -> datetime:
    return datetime.now(timezone.utc)

def timestamp() -> str:
    return now().isoformat()

def redact(text: str) -> str:
    """Demonstration masking only. Not a complete PII recognizer."""
    text = re.sub(r'(?<!\d)(?:\+91[- ]?)?[6-9]\d{9}(?!\d)', '[PHONE]', text)
    text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b','[EMAIL]',text)
    return text


# ---------------------------------------------------------------------------
# Citizen tracking tokens remain independent high-entropy legacy credentials.
# Staff authorization uses authenticated accounts and explicit resource scope.
# ---------------------------------------------------------------------------

GRIIEVANCE_ID_RE = re.compile(r'^NIV-[0-9A-F]{10}$')
WORK_ORDER_ID_RE = re.compile(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
)

_MAX_FAILED_TOKEN_ATTEMPTS = 50
_TOKEN_ATTEMPT_WINDOW_SECONDS = 60 * 60  # 1 hour


def _is_token_rate_limited(
    db_path: str, gid: str, con: sqlite3.Connection | None = None
) -> bool:
    cutoff = time.time() - _TOKEN_ATTEMPT_WINDOW_SECONDS
    if con is None:
        with connect(db_path) as read_con:
            count = read_con.execute(
                """SELECT COUNT(*) FROM auth_token_failure_attempts
                   WHERE grievance_id=? AND failed_at > ?""",
                (gid, cutoff),
            ).fetchone()[0]
    else:
        count = con.execute(
            """SELECT COUNT(*) FROM auth_token_failure_attempts
               WHERE grievance_id=? AND failed_at > ?""",
            (gid, cutoff),
        ).fetchone()[0]
    return count >= _MAX_FAILED_TOKEN_ATTEMPTS


def _record_token_failure(
    db_path: str, gid: str, con: sqlite3.Connection | None = None
) -> None:
    now_ts = time.time()
    cutoff = now_ts - _TOKEN_ATTEMPT_WINDOW_SECONDS
    def record_attempt(connection: sqlite3.Connection) -> None:
        connection.execute(
            "DELETE FROM auth_token_failure_attempts WHERE failed_at <= ?",
            (cutoff,),
        )
        count = connection.execute(
            """SELECT COUNT(*) FROM auth_token_failure_attempts
               WHERE grievance_id=? AND failed_at > ?""",
            (gid, cutoff),
        ).fetchone()[0]
        if count >= _MAX_FAILED_TOKEN_ATTEMPTS:
            raise HTTPException(
                429, 'Too many failed tracking attempts; try again later'
            )
        connection.execute(
            """INSERT INTO auth_token_failure_attempts(grievance_id, failed_at)
               VALUES (?, ?)""",
            (gid, now_ts),
        )

    if con is not None:
        record_attempt(con)
        con.commit()
        return
    with connect(db_path, isolation_level=None) as attempt_con:
        with atomic_transaction(attempt_con):
            record_attempt(attempt_con)


def validate_gid(gid: str) -> None:
    if not GRIIEVANCE_ID_RE.match(gid or ''):
        raise HTTPException(422,'Invalid grievance ID format')


def validate_order_id(order_id: str) -> None:
    if not WORK_ORDER_ID_RE.match(order_id or ''):
        raise HTTPException(422,'Invalid work order ID format')


def verify_token(
    row,
    citizen_token: str,
    grievance_id: str | None = None,
    db_path: str | None = None,
    con: sqlite3.Connection | None = None,
):
    # Rate-limit repeated failed attempts against a single grievance ID.
    if grievance_id and not db_path:
        raise ValueError("db_path is required for tracking-token rate limiting")
    if grievance_id and _is_token_rate_limited(db_path, grievance_id, con):
        raise HTTPException(429,'Too many failed tracking attempts; try again later')
    if not row:
        if grievance_id:
            _record_token_failure(db_path, grievance_id, con)
        raise HTTPException(403,'Invalid tracking credentials')
    try:
        stored_hash = row['token_sha256']
        # Backward compatible: legacy SHA256 hex (constant-time) OR experimental Argon2id
        if isinstance(stored_hash, str) and stored_hash.startswith('$'):
            ph = PasswordHasher()
            ok = ph.verify(stored_hash, citizen_token.encode())
        else:
            ok = hmac.compare_digest(sha256(citizen_token.encode()).hexdigest(), stored_hash)
    except Exception:
        if grievance_id:
            _record_token_failure(db_path, grievance_id, con)
        raise HTTPException(403,'Invalid tracking credentials')
    if not ok:
        if grievance_id:
            _record_token_failure(db_path, grievance_id, con)
        raise HTTPException(403,'Invalid tracking credentials')


class NewComplaint(BaseModel):
    description: str = Field(min_length=12, max_length=4000)
    category_id: str
    broad_location: str = Field(min_length=2, max_length=120)
    workflow_thread_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    request_id: str | None = Field(default=None, min_length=8, max_length=128)
    request_secret: str | None = Field(default=None, min_length=16, max_length=256)
    district_code: str | None = Field(default=None, max_length=32)
    subdistrict_code: str | None = Field(default=None, max_length=32)
    locality_code: str | None = Field(default=None, max_length=32)

class TokenBody(BaseModel):
    citizen_token: str | None = None


class ConfirmationBody(TokenBody):
    simulate_routing_correction: bool = Field(default=False, strict=True)


class DraftUpdateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str | None = Field(default=None, min_length=12, max_length=4000)
    category_id: str | None = Field(default=None, min_length=1, max_length=32)
    broad_location: str | None = Field(default=None, min_length=2, max_length=120)
    district_code: str | None = Field(default=None, max_length=32)
    subdistrict_code: str | None = Field(default=None, max_length=32)
    locality_code: str | None = Field(default=None, max_length=32)

class CompletionBody(BaseModel):
    completion_note: str = Field(min_length=15, max_length=2000)

class FeedbackBody(BaseModel):
    citizen_token: str | None = None
    fixed: bool | None = None
    resolution: Literal["resolved", "partial", "not_resolved"] | None = None
    dispute_reason: Literal["incomplete_work", "issue_recurred", "wrong_location", "other"] | None = None
    evidence_ids: list[str] = Field(default_factory=list, max_length=10)
    work_order_id: str | None = Field(default=None, max_length=64)
    note: str = Field(default='', max_length=1000)


class ProtectedClosureBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    work_order_id: str = Field(min_length=1, max_length=64)
    reason: str = Field(min_length=10, max_length=500)


class CitizenEvidenceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str = Field(min_length=8, max_length=128)
    evidence_type: Literal["text", "photo", "document", "audio", "other"]
    caption: str = Field(min_length=1, max_length=1000)


class ReviewDecisionBody(BaseModel):
    decision: str = Field(pattern='^(approve|reject|escalate)$')
    reviewer: str = Field(min_length=2, max_length=120)
    reason: str = Field(min_length=5, max_length=1000)


class IncidentApproveBody(BaseModel):
    category_id: str = Field(min_length=1, max_length=32)
    broad_location: str = Field(min_length=1, max_length=120)
    grievance_ids: list[str] = Field(min_length=2, max_length=200)
    rationale: str = Field(min_length=10, max_length=1000)
    incident_id: str | None = Field(default=None, min_length=3, max_length=80)


class IntakeDraftBody(BaseModel):
    description: str = Field(min_length=1, max_length=4000)
    category_id: str | None = None
    broad_location: str | None = Field(default=None, max_length=120)
    language: str | None = Field(default=None, max_length=16)
    request_id: str | None = Field(default=None, min_length=8, max_length=128)
    request_secret: str | None = Field(default=None, min_length=16, max_length=256)


class IntakeClarifyBody(BaseModel):
    description: str = Field(min_length=1, max_length=4000)
    clarification_response: str = Field(min_length=1, max_length=2000)
    category_id: str | None = None
    broad_location: str | None = Field(default=None, max_length=120)
    language: str | None = Field(default=None, max_length=16)
    request_id: str | None = Field(default=None, min_length=8, max_length=128)
    request_secret: str | None = Field(default=None, min_length=16, max_length=256)


def row_dict(row):
    return dict(row) if row else None

def policy_from(row):
    return CategoryPolicy(
        row['effective_category_id'] or row['category_id'],
        bool(row['sensitive']),
        bool(row['identity_hiding']),
        bool(row['auto_resolution_allowed']),
    )


def _resolve_incident_scope(payload: BaseModel | dict) -> tuple[dict[str, str] | None, str | None]:
    get_value = payload.get if isinstance(payload, dict) else lambda key: getattr(payload, key, None)
    try:
        scope = resolve_geographic_scope(
            district_code=get_value("district_code"),
            subdistrict_code=get_value("subdistrict_code"),
            locality_code=get_value("locality_code"),
        )
        return scope, None
    except HTTPException as exc:
        if exc.status_code == 422:
            if exc.detail == "QUARANTINED_GEOGRAPHY":
                return None, "QUARANTINED_GEOGRAPHY"
            return None, "INVALID_OR_MISMATCHED_GEOGRAPHY"
        if exc.status_code == 503:
            return None, "GEOGRAPHY_REFERENCE_UNAVAILABLE"
        raise


def _set_private_response(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

def log(con,grievance_id,actor,action,rule_code,reason):
    con.execute('INSERT INTO audit_events VALUES (?,?,?,?,?,?,?)',
                (str(uuid.uuid4()),grievance_id,actor,action,rule_code,redact(reason),timestamp()))


class IntakeBodyLimit:
    """Bound incoming intake and agent bodies before JSON or graph processing."""

    limit_bytes = 128 * 1024

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (scope["type"] != "http" or scope["method"] != "POST"
                or not scope["path"].startswith(("/api/intake/", "/api/agent/"))):
            await self.app(scope, receive, send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.limit_bytes:
                await JSONResponse({"detail": "Request body exceeds intake limit"}, status_code=413)(
                    scope, receive, send
                )
                return
            body.extend(chunk)
            if not message.get("more_body"):
                break

        delivered = False
        async def replay():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


def create_app(db_path=None,data_dir=None):
    default_db = Path(__file__).resolve().parents[2] / 'nivarandemo.sqlite3'
    raw = db_path or os.environ.get('NIVARAN_DB_PATH')
    path = str(Path(raw).resolve()) if raw else str(default_db)
    source = Path(data_dir or os.environ.get('NIVARAN_DATA_DIR',DEFAULT_DATA_DIR))

    def _enrich_sla_cases(cases: list[dict]) -> list[dict]:
        """Attach scoped workload, recurrence and transfer-history aggregates."""
        if not cases:
            return cases
        by_id = {str(case['grievance_id']): case for case in cases}
        case_ids = sorted(by_id)
        placeholders = ','.join('?' for _ in case_ids)
        cutoff = (now() - timedelta(days=90)).isoformat()
        with connect(path) as con:
            workloads = {
                row['department_id']: row['open_case_count']
                for row in con.execute(
                    f"""SELECT department_id, COUNT(DISTINCT grievance_id) AS open_case_count
                        FROM work_orders
                        WHERE state NOT IN ('COMPLETED', 'CANCELLED')
                          AND grievance_id IN ({placeholders})
                        GROUP BY department_id""",
                    case_ids,
                )
            }
            recent = con.execute(
                f"""SELECT g.grievance_id,
                           COALESCE(g.effective_category_id,g.category_id) AS category_id,
                           g.created_at,
                           a.district_code, a.subdistrict_code, a.locality_code
                    FROM grievances g
                    JOIN categories c
                      ON c.category_id=COALESCE(g.effective_category_id,g.category_id)
                    LEFT JOIN grievance_authorization a ON a.grievance_id=g.grievance_id
                    WHERE g.status!='DRAFT' AND g.created_at>=?
                      AND c.sensitive=0 AND c.identity_hiding=0
                      AND g.protected_disclosure_review=0
                      AND g.grievance_id IN ({placeholders})""",
                [cutoff, *case_ids],
            ).fetchall()
            assignment_history = con.execute(
                f"""SELECT grievance_id, previous_department_id, department_id
                    FROM work_order_assignment_history
                    WHERE grievance_id IN ({placeholders})
                    ORDER BY grievance_id, created_at, assignment_id""",
                case_ids,
            ).fetchall()

        recurrence_totals: dict[tuple[str, str, str, str], int] = {}
        for row in recent:
            if not row['district_code']:
                continue
            level = 'locality' if row['locality_code'] else 'subdistrict'
            location = row['locality_code'] or row['subdistrict_code']
            if not location:
                continue
            key = (row['category_id'], level, row['district_code'], location)
            recurrence_totals[key] = recurrence_totals.get(key, 0) + 1

        transfer_history: dict[str, list] = {}
        for row in assignment_history:
            transfer_history.setdefault(row['grievance_id'], []).append(row)

        for grievance_id, case in by_id.items():
            case['department_workload'] = workloads.get(case.get('department_id'))
            scope = case.get('geographic_scope') or {}
            district = scope.get('district_code')
            level = 'locality' if scope.get('locality_code') else 'subdistrict'
            location = scope.get('locality_code') or scope.get('subdistrict_code')
            key = (
                str(case.get('category_id') or ''),
                level,
                str(district or ''),
                str(location or ''),
            )
            case['recurrence_count'] = (
                max(recurrence_totals.get(key, 0) - 1, 0)
                if district and location else None
            )

            visited_departments: set[str] = set()
            transfer_count = 0
            transfer_loops = 0
            for history in transfer_history.get(grievance_id, []):
                previous = history['previous_department_id']
                current = history['department_id']
                if not previous or previous == current:
                    continue
                if not visited_departments:
                    visited_departments.add(previous)
                transfer_count += 1
                if current in visited_departments:
                    transfer_loops += 1
                visited_departments.add(current)
            case['department_transfer_count'] = transfer_count
            case['department_transfer_loop_count'] = transfer_loops
        return cases

    def _run_sla_scan(
        simulate_days_ahead: int = 0,
        grievance_ids: set[str] | None = None,
    ) -> dict:
        """Idempotent SLA escalation scan. Persists notifications/audit events once per alert key."""
        with connect(path) as con:
            cases=[dict(r) for r in con.execute('''SELECT g.grievance_id,
                   COALESCE(g.effective_category_id,g.category_id) AS category_id,
                   g.broad_location,g.department_id,g.status,g.created_at,g.due_at,
                   c.sensitive,c.identity_hiding,g.protected_disclosure_review
                   FROM grievances g JOIN categories c
                     ON c.category_id=COALESCE(g.effective_category_id,g.category_id)''')]
        if grievance_ids is not None:
            cases = [case for case in cases if case['grievance_id'] in grievance_ids]
        cases = [
            case for case in cases
            if not case['sensitive'] and not case['identity_hiding']
            and not case['protected_disclosure_review']
        ]
        cases = _enrich_sla_cases(cases)
        clock=now()+timedelta(days=simulate_days_ahead)
        alerts=sla_watch(cases,as_of=clock)
        persisted=[]
        duplicates=0
        with connect(path, isolation_level=None) as con:
            with atomic_transaction(con):
                for alert in alerts:
                    gid=alert['grievance_id']
                    event_key=alert['alert_key']
                    notification_id='NOTIF-' + uuid.uuid4().hex[:8].upper()
                    inserted=con.execute(
                        '''INSERT INTO notifications (notification_id, grievance_id, channel, event_key, state, created_at)
                           VALUES (?, ?, ?, ?, ?, ?)
                           ON CONFLICT(grievance_id, channel, event_key) DO NOTHING''',
                        (notification_id, gid, 'sla_rescue', event_key, 'PENDING', timestamp())
                    ).rowcount
                    if inserted:
                        con.execute(
                            'INSERT INTO audit_events VALUES (?,?,?,?,?,?,?)',
                            (str(uuid.uuid4()), gid, 'SYSTEM_SLA', 'SLA_ESCALATION', 'SLA_PRE_BREACH',
                             redact(
                                 f"{alert['severity']} alert persisted; risk_score={alert['risk_score']}; "
                                 f"risk_reasons={','.join(alert['risk_reasons'])}; "
                                 f"hours_remaining={alert['hours_remaining']}; due_at={alert['due_at']}"
                             ),
                             timestamp())
                        )
                        persisted.append({**alert, 'notification_id': notification_id, 'persisted': True})
                    else:
                        duplicates += 1
                        existing=con.execute(
                            'SELECT notification_id, created_at FROM notifications WHERE grievance_id=? AND channel=? AND event_key=?',
                            (gid, 'sla_rescue', event_key)
                        ).fetchone()
                        persisted.append({**alert, 'notification_id': existing['notification_id'] if existing else None,
                                          'created_at': existing['created_at'] if existing else None, 'persisted': False})
        summary = {
            'scanned': len(cases),
            'preexisting_alerts': len(alerts),
            'persisted_count': len(alerts) - duplicates,
            'duplicate_count': duplicates,
            'as_of': clock.isoformat(),
            'simulated_clock': simulate_days_ahead > 0,
            'simulated_days_ahead': simulate_days_ahead,
            'analysis_mode': 'DETERMINISTIC_BASELINE_NOT_PREDICTIVE_AI',
            'model_trained': False,
            'alerts': persisted,
        }
        trace('sla_scan', {
            'component': 'sla_rescue',
            'scenario': 'persisted_scan',
            'scan_count': len(cases),
            'alert_count': len(alerts),
            'tool_status': 'completed',
            'mode': 'deterministic_uncalibrated_heuristic',
        })
        return summary

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        import asyncio
        ensure_demo_snapshot()
        app.state.db_path = path
        app.state.data_dir = source
        app.state.ingest = init_db(path,source)
        ensure_workflow_schema(path)
        ensure_auth_schema(path)
        ensure_authorization_schema(path)
        ensure_operations_schema(path)
        ensure_governance_schema(path)
        trust_certificates.configure(path)
        account_lifecycle.configure(path)
        app.state.handoff_review_threshold = int(os.getenv("NIVARAN_HANDOFF_REVIEW_THRESHOLD", "2"))
        if not 2 <= app.state.handoff_review_threshold <= 20:
            raise ValueError("NIVARAN_HANDOFF_REVIEW_THRESHOLD must be between 2 and 20")
        research_workflows.configure(path)
        saathi.configure(path)
        setu.configure(path)
        app.state.private_evidence_path = private_evidence.configure(path)
        app.state.resolution_requirements = prooflock_deadlines.load_requirements(path)
        from .agents.routine_dispatch import configure_service
        configure_service(path)
        app.state.verification_days = prooflock_deadlines.configure(path)
        stop = asyncio.Event()

        async def _sla_auto_scan_loop():
            # Proactive SLA scan: idempotent, lightweight DB-only, env-configurable.
            interval = int(os.getenv("NIVARAN_SLA_AUTO_SCAN_INTERVAL", "900"))
            if interval <= 0 or os.getenv("PYTEST_CURRENT_TEST"):
                return
            while not stop.is_set():
                try:
                    _run_sla_scan(0)
                    with connect(path, isolation_level=None) as con:
                        with atomic_transaction(con):
                            prooflock_deadlines.queue_due_reminders(
                                con,
                                timestamp(),
                                persist_citizen_notification,
                            )
                except (sqlite3.Error, OSError, RuntimeError, ValueError) as exc:
                    logger.error(
                        "scheduled_sla_scan_failed error_type=%s",
                        type(exc).__name__,
                    )
                try:
                    await asyncio.wait_for(stop.wait(), timeout=interval)
                except asyncio.TimeoutError:
                    pass

        task = asyncio.create_task(_sla_auto_scan_loop())
        try:
            yield
        finally:
            stop.set()
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
    app = FastAPI(title='NIVARAN: Auditable Grievance Officer (Starter)', lifespan=lifespan)
    from fastapi.exceptions import RequestValidationError
    from fastapi.exception_handlers import request_validation_exception_handler

    @app.exception_handler(RequestValidationError)
    async def safe_validation_error(request, exc):
        if request.url.path.startswith(("/api/auth/", "/api/setu/", "/api/saathi/")):
            return JSONResponse(status_code=422, content={"detail": "Invalid request fields"},
                                headers={"Cache-Control": "no-store"})
        if request.url.path.startswith(("/api/grievances", "/api/intake/", "/api/agent/")):
            errors = [
                {"type": item["type"], "loc": item["loc"], "msg": "Invalid request field"}
                for item in exc.errors()
            ]
            return JSONResponse(status_code=422, content={"detail": errors}, headers={"Cache-Control": "no-store"})
        return await request_validation_exception_handler(request, exc)

    app.add_middleware(IntakeBodyLimit)
    app.include_router(geography_router)
    app.include_router(auth_router)
    app.include_router(operations_router)
    app.include_router(private_evidence.router)
    app.include_router(setu.router)
    app.include_router(saathi.router)
    app.include_router(research_workflows.router)
    app.include_router(account_lifecycle.router)
    app.include_router(trust_certificates.router)
    app.include_router(governance_router)

    observed_routes = {
        '/api/intake/draft': ('intake', 'draft'),
        '/api/intake/clarify': ('intake', 'clarification'),
        '/api/voice/transcribe': ('voice_asr', 'transcription'),
        '/api/agent/run': ('agent_tool', 'execution'),
        '/api/agent/graph/run': ('agent_graph', 'workflow'),
        '/api/officer/insights': ('incident_sla', 'read_only_insights'),
        '/api/officer/sla/scan': ('sla_rescue', 'persisted_scan'),
    }

    @app.middleware('http')
    async def trace_m7_operations(request: Request, call_next):
        route = observed_routes.get(request.url.path)
        case_action = re.fullmatch(r"/api/grievances/(NIV-[A-F0-9]{10})/(confirm|feedback)", request.url.path)
        memory = re.fullmatch(r"/api/officer/case-memory/(NIV-[A-F0-9]{10})", request.url.path)
        if memory:
            route = ('retrieval', 'case_memory')
        if case_action and request.method == 'POST':
            route = ('policy', 'citizen_confirmation' if case_action[2] == 'confirm' else 'citizen_verdict')
        if route is None:
            return await call_next(request)
        started = time.perf_counter()
        with trace_context(case_action[1] if case_action else memory[1] if memory else None):
            response = await call_next(request)
            if case_action and case_action[2] == "feedback" and response.status_code >= 400:
                trace("prooflock_verdict", {"component": "policy", "http_status": response.status_code,
                                            "tool_status": "rejected"})
            component, scenario = route
            trace('http_operation', {
                'component': component,
                'scenario': scenario,
                'tool_name': getattr(request.state, 'observability_tool', None),
                'tool_status': f'HTTP_{response.status_code}',
                'http_status': response.status_code,
                'latency_ms': round((time.perf_counter() - started) * 1000, 2),
            })
        return response
    allowed = os.getenv(
        'NIVARAN_CORS_ORIGINS',
        'http://localhost:3000,http://127.0.0.1:3000,http://localhost:5174,http://127.0.0.1:5174,http://localhost:5175,http://127.0.0.1:5175',
    ).split(',')
    app.add_middleware(CORSMiddleware, allow_origins=allowed,allow_credentials=False,
                       allow_methods=['GET','POST','PATCH','DELETE','OPTIONS'],
                       allow_headers=['Content-Type','Authorization','X-Citizen-Token','X-Demo-Admin-Key','X-Auth-Bootstrap-Token'])

    def has_open_dispute(con, gid: str) -> bool:
        events = con.execute(
            'SELECT action, created_at FROM audit_events WHERE grievance_id=? ORDER BY created_at',
            (gid,)
        ).fetchall()
        for ev in events:
            if ev['action'] == 'DISPUTE':
                cleared = any(
                    e['action'] in ('CLEAR_DISPUTE', 'AUTO_CLOSE') and e['created_at'] > ev['created_at']
                    for e in events
                )
                if not cleared:
                    return True
        return False

    def has_pending_partial_resolution(con, gid: str) -> bool:
        events = con.execute(
            'SELECT action, created_at FROM audit_events WHERE grievance_id=? ORDER BY created_at',
            (gid,)
        ).fetchall()
        for event in events:
            if event['action'] != 'PARTIAL_RESOLUTION':
                continue
            review = next(
                (
                    item for item in events
                    if item['action'] == 'REVIEW_APPROVED'
                    and item['created_at'] > event['created_at']
                ),
                None,
            )
            if review is None or not any(
                item['action'] == 'WORK_COMPLETED'
                and item['created_at'] > review['created_at']
                for item in events
            ):
                return True
        return False

    def has_unresolved_citizen_report(con, gid: str) -> bool:
        # Audit events are the transition authority. A later CLEAR_DISPUTE or
        # AUTO_CLOSE event overrides an older dispute-record row.
        return has_open_dispute(con, gid) or has_pending_partial_resolution(con, gid)

    def case_for_authorization(con, gid: str):
        return con.execute(
            """SELECT g.*, c.sensitive, c.identity_hiding, c.auto_resolution_allowed,
                      c.responsible_department_id, a.owner_user_id, a.region_code,
                      a.district_code, a.subdistrict_code, a.locality_code
               FROM grievances g JOIN categories c
                 ON c.category_id=COALESCE(g.effective_category_id,g.category_id)
               LEFT JOIN grievance_authorization a ON a.grievance_id=g.grievance_id
               WHERE g.grievance_id=?""",
            (gid,),
        ).fetchone()

    def authorize_case_action(con, actor: Actor, gid: str, action: str):
        row = case_for_authorization(con, gid)
        if row is None:
            trace('authorization', {
                'component': 'authorization',
                'tool_name': action,
                'actor': actor.role,
                'authorization_outcome': 'not_found',
            })
            raise HTTPException(404, 'Grievance not found')
        try:
            require_case_access(actor, row, action)
        except HTTPException as exc:
            trace('authorization', {
                'component': 'authorization',
                'tool_name': action,
                'actor': actor.role,
                'authorization_outcome': 'denied',
                'tool_status': f'HTTP_{exc.status_code}',
            })
            raise
        trace('authorization', {
            'component': 'authorization',
            'tool_name': action,
            'actor': actor.role,
            'authorization_outcome': 'allowed',
        })
        return row

    def persist_citizen_notification(con, gid: str, event_key: str) -> None:
        con.execute(
            """INSERT INTO notifications(
                notification_id, grievance_id, channel, event_key, state, created_at
            ) VALUES (?, ?, 'citizen_portal', ?, 'PENDING', ?)
            ON CONFLICT(grievance_id, channel, event_key) DO NOTHING""",
            ('NOTIF-' + uuid.uuid4().hex[:8].upper(), gid, event_key, timestamp()),
        )

    def complete_work_order_record(con, order_id: str, actor: str, rule_code: str, reason: str):
        work = con.execute('SELECT * FROM work_orders WHERE work_order_id=?', (order_id,)).fetchone()
        if not work:
            raise HTTPException(404, 'Work order not found')
        gid = work['grievance_id']
        g = con.execute('SELECT grievance_id, status FROM grievances WHERE grievance_id=?', (gid,)).fetchone()
        if not g:
            raise HTTPException(404, 'Grievance not found')
        if has_open_dispute(con, gid):
            raise HTTPException(409, 'Open dispute must be cleared before work order completion')
        if work['state'] == 'COMPLETED':
            return {
                'work_order_id': order_id,
                'status': 'COMPLETED',
                'grievance_id': gid,
                'grievance_status': g['status'],
                'idempotent': True,
            }
        latest = con.execute("SELECT work_order_id FROM work_orders WHERE grievance_id=? ORDER BY created_at DESC,rowid DESC LIMIT 1",
                             (gid,)).fetchone()
        if latest[0] != order_id:
            raise HTTPException(409, "A newer work order supersedes this one")
        if g['status'] not in ('ASSIGNED', 'REOPENED', 'HUMAN_REVIEW', 'AWAITING_CITIZEN'):
            raise HTTPException(409, f"Cannot complete work order while grievance is {g['status']}")
        prooflock_deadlines.validate_completion(con, work, reason, app.state.resolution_requirements)
        completed_at = timestamp()
        updated = con.execute(
            '''UPDATE work_orders SET state='COMPLETED', officer_verified=1, completion_note=?, completed_at=?
               WHERE work_order_id=? AND state!='COMPLETED' ''',
            (reason, completed_at, order_id)
        ).rowcount
        if updated == 0:
            work2 = con.execute('SELECT * FROM work_orders WHERE work_order_id=?', (order_id,)).fetchone()
            g2 = con.execute('SELECT status FROM grievances WHERE grievance_id=?', (gid,)).fetchone()
            return {
                'work_order_id': order_id,
                'status': 'COMPLETED',
                'grievance_id': gid,
                'grievance_status': g2['status'] if g2 else g['status'],
                'idempotent': True,
            }
        con.execute(
            "UPDATE corrective_actions SET status='COMPLETED' WHERE work_order_id=? AND status='OPEN'",
            (order_id,),
        )
        prooflock_deadlines.record_assertion(
            con, order_id, actor, completed_at, app.state.verification_days
        )
        # Only advance grievance if it is in a completable workflow state.
        g_status = g['status']
        if g_status in ('ASSIGNED', 'REOPENED', 'HUMAN_REVIEW', 'AWAITING_CITIZEN'):
            con.execute("UPDATE grievances SET status='AWAITING_CITIZEN' WHERE grievance_id=? AND status NOT IN ('CLOSED','DRAFT')", (gid,))
            g_status = con.execute('SELECT status FROM grievances WHERE grievance_id=?', (gid,)).fetchone()['status']
        # Audit-event consistency: avoid duplicate completion audit for same work order.
        existing = con.execute(
            "SELECT 1 FROM audit_events WHERE grievance_id=? AND action='WORK_COMPLETED' AND reason=? ORDER BY created_at DESC LIMIT 1",
            (gid, f'work_order:{order_id}')
        ).fetchone()
        if not existing:
            con.execute('INSERT INTO audit_events VALUES (?,?,?,?,?,?,?)',
                        (str(uuid.uuid4()), gid, actor, 'WORK_COMPLETED', rule_code, redact(f'work_order:{order_id} {reason}'), completed_at))
        persist_citizen_notification(con, gid, f'work-order-completed:{order_id}')
        return {
            'work_order_id': order_id,
            'status': 'COMPLETED',
            'grievance_id': gid,
            'grievance_status': g_status,
            'idempotent': False,
        }

    def ensure_review_work_order(con, gid: str, department_id: str | None, corrective_required: bool):
        """Create or reuse an idempotent routing/corrective work order."""
        return ensure_review_work_order_record(
            con, gid, department_id, corrective_required
        )

    @app.get('/')
    def homepage():
        return FileResponse(FRONTEND_PATH)

    @app.get('/health')
    def health():
        """Truthful runtime capability report.

        These flags describe what is actually importable/configured in this
        process. They do not claim that a model has been loaded, that a graph
        run has executed, or that an external service is connected. Government
        delivery integrations remain synthetic/mock.
        """
        import importlib.util

        def available(name: str) -> bool:
            try:
                return importlib.util.find_spec(name) is not None
            except (ImportError, ModuleNotFoundError, ValueError):
                return False

        langgraph_available = available('langgraph') and available('app.agents.langgraph_orchestration')
        semantic_rag_available = available('sentence_transformers') and available('app.retrieval.embed')
        from .retrieval import embed
        configured_provider = os.getenv("NIVARAN_LLM_PROVIDER", "none").strip().lower()
        voice_asr_available = available('faster_whisper') and available('app.voice.transcribe')
        langfuse_configured = bool(os.getenv('LANGFUSE_PUBLIC_KEY') and os.getenv('LANGFUSE_SECRET_KEY'))
        trace_dir_configured = bool(os.getenv('NIVARAN_TRACE_DIR'))
        otlp_configured = bool(os.getenv('NIVARAN_OTLP_ENDPOINT'))
        try:
            from .db import get_schema_version
            with connect(path) as con:
                db_schema_version = get_schema_version(con)
        except Exception:
            db_schema_version = None

        return {
            'ok': True,
            'phase': 'FUNCTIONAL_BASELINE',
            'dataset_scope': 'SYNTHETIC_NANDED_DISTRICT',
            # External government delivery channels are intentionally mock.
            'mock_only': True,
            # Legacy field names retained for clients; values are real checks.
            'langgraph_connected': langgraph_available,
            'semantic_rag_connected': semantic_rag_available,
            'voice_asr_connected': voice_asr_available,
            'langfuse_connected': langfuse_configured,
            # Deterministic historical baseline; no trained SLA model exists.
            'sla_model_trained': False,
            'db_schema_version': db_schema_version,
            'geography': geography_health(),
            'capabilities': {
                'langgraph': {
                    'implemented': True,
                    'dependency_available': langgraph_available,
                    'mode': 'real_langgraph_execution' if langgraph_available else 'unavailable',
                },
                'advisory': {
                    'provider': configured_provider if configured_provider in ('local','sparse','none') else 'blocked',
                    'external_grievance_inference': False,
                },
                'semantic_rag': {
                    'enabled': embed.enabled(),
                    'loaded': embed._encoder is not None,
                    'implemented': True,
                    'dependency_available': semantic_rag_available,
                    'mode': 'multilingual_e5_with_lexical_fallback' if semantic_rag_available else 'lexical_fallback_only',
                },
                'voice_asr': {
                    'implemented': True,
                    'dependency_available': voice_asr_available,
                    'mode': 'faster_whisper' if voice_asr_available else 'manual_text_fallback',
                },
                'trust_trail': {
                    'implemented': True,
                    'mode': 'local_sanitized_trace' if trace_dir_configured else 'in_response_only',
                },
                'external_observability': {
                    'configured': bool(langfuse_configured or otlp_configured),
                    'mode': (
                        'otlp_http_configured'
                        if otlp_configured
                        else 'langfuse_env_configured'
                        if langfuse_configured
                        else 'not_configured'
                    ),
                },
                'sla': {
                    'mode': 'deterministic_historical_baseline',
                    'model_trained': False,
                },
            },
        }

    @app.get('/api/categories')
    def categories():
        with connect(path) as con:
            return [dict(r) for r in con.execute('SELECT category_id, category, subcategory, sensitive, identity_hiding FROM categories ORDER BY category_id')]

    @app.get('/api/departments')
    def departments():
        with connect(path) as con:
            return [dict(r) for r in con.execute('SELECT department_id,department_name,source,service_scope,jurisdiction_type,jurisdiction_mapping,contact_channel,mock_webhook_id FROM departments ORDER BY department_id')]

    def _emergency_assessment(description: str, language: str | None) -> dict:
        """Deterministic emergency guidance. It never dispatches services or claims response."""
        text = (description or '').strip().lower()
        english_terms = (
            'fire', 'unconscious', 'not breathing', 'bleeding heavily',
            'electric shock', 'exposed wire', 'live wire', 'gas leak',
            'heart attack', 'snake bite', 'building collapse', 'people trapped',
            'electrical wire', 'shocking people', 'dangling cable',
        )
        hindi_terms = ('आग', 'बेहोश', 'सांस नहीं', 'ज्यादा खून', 'करंट', 'गैस रिसाव', 'दिल का दौरा')
        marathi_terms = ('आग', 'बेशुद्ध', 'श्वास', 'जास्त रक्तस्त्राव', 'करंट', 'गॅस गळती', 'हृदय')
        terms = english_terms + hindi_terms + marathi_terms
        detected = any(term in text for term in terms)
        if not detected:
            return {
                'detected': False,
                'human_review_required': False,
                'guidance': None,
                'service_dispatch_claim': False,
            }

        safe_language = language if language in {'en', 'hi', 'mr'} else 'en'
        guidance = {
            'en': 'This may be an emergency. Contact your local emergency services immediately if anyone is in immediate danger. Stay away from hazards. This prototype does not dispatch services.',
            'hi': 'यह आपातस्थिति हो सकती है। तत्काल खतरा हो तो तुरंत स्थानीय आपातकालीन सेवाओं से संपर्क करें। खतरे से दूर रहें। यह प्रोटोटाइप सेवाएं भेज नहीं सकता।',
            'mr': 'हे आपत्कालीन परिस्थिती असू शकते. तत्काळ धोका असल्यास स्थानिक आपत्कालीन सेवांना लगेच संपर्क करा. धोक्यापासून दूर राहा. हा प्रोटोटाइप सेवा पाठवू शकत नाही.',
        }
        return {
            'detected': True,
            'human_review_required': True,
            'guidance': guidance[safe_language],
            'service_dispatch_claim': False,
            'protected_routing': True,
        }

    def _safe_retrieval_evidence(draft: dict) -> dict:
        """Return retrieval evidence summary without raw complaint text."""
        ctx = draft.get('retrieval_context') or {}
        results = []
        for r in (ctx.get('results') or []):
            results.append({
                'historical_grievance_id': r.get('historical_grievance_id'),
                'category_id': r.get('category_id'),
                'score': r.get('score'),
                'rrf_score': r.get('rrf_score'),
                'dense_score': r.get('dense_score'),
                'bm25_score': r.get('bm25_score'),
                'past_status': r.get('past_status', ''),
                'basis': r.get('basis', ''),
                'retrieval_explanation': r.get('retrieval_explanation'),
            })
        return {
            'mode': ctx.get('mode'),
            'is_semantic_rag': bool(ctx.get('is_semantic_rag')),
            'retrieval_status': ctx.get('retrieval_status'),
            'ranking_method': ctx.get('ranking_method'),
            'model': ctx.get('model'),
            'threshold': ctx.get('threshold'),
            'fallback_reason': ctx.get('fallback_reason'),
            'stats': ctx.get('stats', {}),
            'results': results,
        }

    def _graph_intake(
        description: str,
        language: str | None,
        broad_location: str | None,
        clarification: str = '',
    ) -> tuple[dict, dict]:
        """Execute the complaint graph server-side for a citizen intake request.

        The graph pauses before the citizen-confirmation boundary and never
        files anything: the token-verified confirm endpoint remains the only
        authorization boundary. This gives the citizen journey a real,
        actor-scoped LangGraph execution without exposing the admin graph API.
        """
        from .agents.langgraph_orchestration import run_graph
        result = run_graph(
            description,
            language=(language or 'en'),
            broad_location=(broad_location or ''),
            clarification_response=clarification,
            db_path=path,
        )
        draft = result.get('editable_draft') or {}
        if not draft:
            raise ValueError('graph produced no editable draft')
        execution = {
            'engine': 'langgraph',
            'real_execution': True,
            'thread_id': result.get('thread_id'),
            'paused_at': result.get('paused_at', []),
            'awaiting_confirmation': bool(result.get('awaiting_confirmation')),
            'needs_clarification': bool(result.get('needs_clarification')),
            'audit_nodes': [entry.get('node') for entry in (result.get('audit_trace') or [])],
            'submitted': False,
        }
        return draft, execution

    def _intake_response(draft: dict, *, request_id: str | None, broad_location: str | None, category_hint: str | None, language: str | None, graph_execution: dict | None = None) -> dict:
        # request_secret is accepted for idempotency alignment but never returned.
        candidate = draft.get('candidate_category_id')
        hint_applied = False
        hint_flags = None
        if category_hint and not draft.get('is_protected'):
            hint = str(category_hint).strip().upper()
            master_path = os.path.join(os.environ.get('NIVARAN_DATA_DIR', DEFAULT_DATA_DIR), 'grievance_category_master.csv')
            try:
                import csv
                with open(master_path, newline='', encoding='utf-8-sig') as fp:
                    for row in csv.DictReader(fp):
                        if str(row.get('category_id') or '').strip().upper() == hint:
                            candidate = hint
                            hint_applied = True
                            hint_flags = row
                            break
            except (OSError, csv.Error, UnicodeDecodeError):
                hint_applied = False
        if hint_flags:
            draft = dict(draft)
            sensitive = str(hint_flags.get('sensitive') or '').strip().lower() == 'true'
            identity_hiding = str(hint_flags.get('identity_hiding') or '').strip().lower() == 'true'
            draft['is_protected'] = bool(
                draft.get('is_protected') or sensitive or identity_hiding
            )
            if draft['is_protected']:
                draft['abstention_reason'] = 'SENSITIVE_HUMAN_ONLY'
            elif not draft.get('open_questions'):
                draft['abstention_reason'] = None
        editable = {
            'description': draft.get('normalized_description', ''),
            'category_id': candidate,
            'broad_location': (broad_location or '').strip(),
            'language': (language or '').strip(),
        }
        missing_fields = []
        if not editable['broad_location']:
            missing_fields.append('broad_location')
            if not draft.get('is_protected'):
                prompt = {'hi': 'घटना किस इलाके में हुई?', 'mr': 'घटना कोणत्या परिसरात घडली?'}.get(
                    language, 'Which locality did this happen in?')
                draft = {**draft, 'open_questions': list(dict.fromkeys([*draft.get('open_questions', []), prompt]))}
        if not candidate:
            missing_fields.append('category_id')
        llm_advisory = draft.get('llm_advisory') or {}
        retrieval_evidence = _safe_retrieval_evidence(draft)
        safe_language = language.strip().lower() if language and language.strip().lower() in {'en', 'hi', 'mr'} else None
        emergency = _emergency_assessment(editable.get('description', ''), safe_language)
        trace('intake_recommendation', {
            'component': 'intake',
            'scenario': 'editable_recommendation',
            'category_id': candidate,
            'retrieved_case_ids': [
                item.get('historical_grievance_id')
                for item in retrieval_evidence['results']
            ],
            'retrieval_status': retrieval_evidence.get('retrieval_status'),
            'retrieval_mode': retrieval_evidence.get('mode'),
            'ranking_method': retrieval_evidence.get('ranking_method'),
            'result_count': len(retrieval_evidence['results']),
            'detected_language': safe_language,
            'real_call': bool(llm_advisory.get('real_call', False)),
            'fallback_used': llm_advisory.get('mode') not in {'llm_inference', 'cached_advisory', 'local_classifier'},
            'severity': 'emergency' if emergency['detected'] else 'routine',
        })
        return {
            'status': 'DRAFT_RECOMMENDATION',
            'submitted': False,
            'request_id': request_id,
            'source_mode': draft.get('source_mode'),
            'structured_extraction': {
                'normalized_description': draft.get('normalized_description', ''),
                'extracted_facts': draft.get('extracted_facts', []),
                'urgency': bool(draft.get('urgency')),
                'severity': bool(draft.get('severity')),
                'affected_population': draft.get('affected_population', []),
                'advisory_sentiment': bool(draft.get('advisory_sentiment')),
                'is_protected': bool(draft.get('is_protected')),
            },
            'category_suggestion': {
                'category_id': candidate,
                'confidence': draft.get('candidate_confidence'),
                'abstention_reason': draft.get('abstention_reason'),
                'category_hint_received': category_hint,
                'category_hint_applied': hint_applied,
            },
            'missing_fields': missing_fields,
            'open_questions': draft.get('open_questions', []),
            'editable_draft': editable,
            'emergency_assessment': emergency,
            'retrieval_evidence': retrieval_evidence,
            'graph_execution': graph_execution,
            'llm_advisory': {
                'mode': llm_advisory.get('mode', 'disabled'),
                'real_call': bool(llm_advisory.get('real_call', False)),
                'provider': llm_advisory.get('provider'),
                'model_id': llm_advisory.get('model_id'),
                'latency_ms': llm_advisory.get('latency_ms'),
                'category_output_status': llm_advisory.get('category_output_status'),
                'structured': llm_advisory.get('structured', {}),
                'error': llm_advisory.get('error'),
                'advisory_only': True,
            },
        }

    @app.post('/api/intake/draft')
    def intake_draft(body: IntakeDraftBody):
        from .intake.service import IntakeInput, IntakeService
        # request_secret is accepted for idempotency alignment/ownership; never echoed or logged.
        _ = (body.request_secret or '').strip() or None
        description = (body.description or '').strip()
        if not description:
            raise HTTPException(422, 'description required')
        try:
            draft, graph_execution = _graph_intake(
                description, body.language, body.broad_location
            )
        except Exception as exc:
            service = IntakeService(data_dir=os.environ.get('NIVARAN_DATA_DIR', DEFAULT_DATA_DIR))
            draft = service.build_structured_draft(IntakeInput(raw_description=description, language_hints=body.language))
            graph_execution = {
                'engine': 'direct_intake_fallback',
                'real_execution': False,
                'fallback_reason': type(exc).__name__,
                'submitted': False,
            }
        resp = _intake_response(draft, request_id=(body.request_id or '').strip() or None,
                                broad_location=body.broad_location, category_hint=body.category_id,
                                language=body.language, graph_execution=graph_execution)
        return resp

    @app.post('/api/intake/clarify')
    def intake_clarify(body: IntakeClarifyBody):
        from .intake.service import IntakeInput, IntakeService
        _ = (body.request_secret or '').strip() or None
        description = (body.description or '').strip()
        clarification = (body.clarification_response or '').strip()
        if not description or not clarification:
            raise HTTPException(422, 'description and clarification_response required')
        try:
            draft, graph_execution = _graph_intake(
                description, body.language, body.broad_location, clarification
            )
        except Exception as exc:
            combined = f"{description}\n\nClarification: {clarification}"
            service = IntakeService(data_dir=os.environ.get('NIVARAN_DATA_DIR', DEFAULT_DATA_DIR))
            draft = service.build_structured_draft(IntakeInput(raw_description=combined, language_hints=body.language, clarification=clarification))
            graph_execution = {
                'engine': 'direct_intake_fallback',
                'real_execution': False,
                'fallback_reason': type(exc).__name__,
                'submitted': False,
            }
        resp = _intake_response(draft, request_id=(body.request_id or '').strip() or None,
                                broad_location=body.broad_location, category_hint=body.category_id,
                                language=body.language, graph_execution=graph_execution)
        resp['clarification_applied'] = True
        return resp

    @app.post('/api/voice/transcribe')
    async def voice_transcribe(
        audio: UploadFile = File(...),
        consent: bool = Form(...),
        language: str = Form('auto'),
    ):
        """Transcribe prerecorded audio to editable text. No auto-submission, no fabricated transcript."""
        if consent is not True:
            raise HTTPException(422, 'Explicit consent is required before transcription')
        lang = (language or 'auto').strip().lower()
        if lang not in {'en', 'hi', 'mr', 'auto'}:
            raise HTTPException(422, 'language must be one of: en, hi, mr, auto')

        filename = (audio.filename or '').lower()
        allowed_ext = {'.wav', '.mp3', '.m4a', '.webm', '.ogg', '.flac'}
        ext = Path(filename).suffix
        if ext not in allowed_ext:
            raise HTTPException(422, f'Unsupported audio format. Allowed: {", ".join(sorted(allowed_ext))}')

        max_bytes = 10 * 1024 * 1024  # 10 MB
        max_seconds = 120.0
        data = await audio.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise HTTPException(413, 'Audio file too large (max 10MB)')
        if len(data) == 0:
            raise HTTPException(422, 'Empty audio upload')

        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
                tmp.write(data)
                tmp_path = tmp.name

            # Duration enforcement
            duration_seconds = None
            if ext == '.wav':
                try:
                    with wave.open(tmp_path, 'rb') as wf:
                        frames = wf.getnframes()
                        rate = wf.getframerate() or 1
                        duration_seconds = frames / float(rate)
                except Exception:
                    duration_seconds = None
            if duration_seconds is None:
                try:
                    import mutagen  # optional
                    m = mutagen.File(tmp_path)
                    if m is not None and getattr(m, 'info', None) and getattr(m.info, 'length', None):
                        duration_seconds = float(m.info.length)
                except Exception:
                    duration_seconds = None
            if duration_seconds is None:
                # Conservative enforcement when duration cannot be verified.
                # Reject files larger than a reasonable upper bound for 120s compressed audio.
                conservative_bytes = 5 * 1024 * 1024
                if len(data) > conservative_bytes:
                    trace('voice_transcription', {
                        'component': 'voice_asr',
                        'scenario': 'transcription',
                        'tool_status': 'duration_unverifiable',
                        'fallback_used': True,
                        'real_call': False,
                        'language_hint': lang,
                        'consent': True,
                    })
                    return {
                        'status': 'ERROR',
                        'real_call': False,
                        'transcript': '',
                        'editable_transcript': '',
                        'detected_language': None,
                        'language_hint': lang,
                        'needs_review': True,
                        'error': 'DURATION_UNVERIFIABLE',
                        'message': 'Audio duration could not be verified; provide a WAV file or a smaller audio file under 5MB.',
                    }
            if duration_seconds is not None and duration_seconds > max_seconds:
                raise HTTPException(422, f'Audio too long (max {int(max_seconds)} seconds)')

            from .voice.transcribe import VoiceTranscriber
            transcriber = VoiceTranscriber(model_size=os.environ.get('NIVARAN_WHISPER_MODEL', 'small'))
            asr_language = None if lang == 'auto' else lang
            inference_started = time.perf_counter()
            result = transcriber.transcribe(tmp_path, language=asr_language)
            detected_language = (
                result.detected_language
                if result.detected_language in {'en', 'hi', 'mr'} else None
            )
            trace('voice_transcription', {
                'component': 'voice_asr',
                'scenario': 'transcription',
                'tool_status': result.status,
                'mode': result.source,
                'real_call': bool(result.real_call),
                'fallback_used': not bool(result.real_call),
                'detected_language': detected_language,
                'language_hint': lang,
                'consent': True,
                'latency_ms': round((time.perf_counter() - inference_started) * 1000, 2),
            })

            transcript = result.transcript or ''
            # Never fabricate transcript
            if not result.real_call:
                transcript = ''

            status = result.status
            if status == 'OK' and not transcript.strip():
                status = 'EMPTY_AUDIO'

            return {
                'status': status,
                'real_call': bool(result.real_call),
                'transcript': transcript,
                'editable_transcript': transcript,
                'detected_language': result.detected_language,
                'language_hint': lang,
                'needs_review': True,
                'error': result.error,
                'source': result.source,
                'duration_seconds': round(duration_seconds, 2) if duration_seconds is not None else None,
                'submitted': False,
                'message': (
                    'Transcript is editable and requires citizen review before any submission.'
                    if transcript else
                    'No transcript fabricated. Please type or edit the complaint manually.'
                ),
            }
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError as exc:
                    logger.error("voice_temp_cleanup_failed error_type=%s", type(exc).__name__)

    @app.post('/api/agent/converse')
    async def agent_converse(
        actor: Actor = Depends(get_actor),
        description: str = Body(..., min_length=1, max_length=4000),
        language: str = Body('en'),
        broad_location: str = Body('Nanded', max_length=120),
    ):
        """Advisory LLM conversation for grievance understanding.

        Uses the configured NIVARAN LLM adapter (real inference when available).
        LLM output is advisory only - never overrides policy, never authorizes actions,
        never auto-submits. Deterministic policy remains authoritative.
        """
        from .llm import AdvisoryProvider, get_llm_adapter
        adapter: AdvisoryProvider = get_llm_adapter()
        llm_result = adapter.analyze_grievance(description, language=language, broad_location=broad_location)

        # Deterministic policy assessment (always enforced, LLM advisory never overrides)
        policy_result = {"deterministic": True, "mode": "deterministic_policy_enforced"}
        suggested = (llm_result.structured or {}).get("category_id")
        if suggested:
            try:
                pol = evaluate_category_policy(suggested, data_dir=source)
            except (OSError, ValueError) as exc:
                raise HTTPException(503, 'Category policy could not be verified') from exc
            policy_result.update({
                "category_id": suggested,
                "is_protected": bool(pol['sensitive'] or pol['identity_hiding']),
                "human_review_required": bool(
                    pol['sensitive'] or pol['identity_hiding']
                ),
                "auto_resolution_allowed": bool(pol['auto_resolution_allowed']),
                "sla_days": pol['sla_days'],
            })

        return {
            'ok': True,
            'llm_advisory': {
                'mode': 'invalid_output_fallback' if llm_result.real_call and not llm_result.ok else llm_result.mode,
                'real_call': llm_result.real_call,
                'provider': llm_result.provider,
                'model_id': llm_result.model_id,
                'latency_ms': llm_result.latency_ms,
                'structured': llm_result.structured,
                'error': llm_result.error,
                'advisory_only': True,
            },
            'llm_mode': 'invalid_output_fallback' if llm_result.real_call and not llm_result.ok else llm_result.mode,
            'policy_decision': policy_result,
            'description': redact(description)[:100] + ('...' if len(redact(description)) > 100 else ''),
            'language': language,
            'broad_location': broad_location,
            'source': 'agent_converse',
            'verification': {'submitted': False, 'advisory_only': True},
        }

    @app.post('/api/grievances')
    def draft(
        payload: NewComplaint,
        actor: Actor | None = Depends(get_optional_actor),
    ):
        return draft_record(payload, actor)

    def protected_disclosure_policy(con, description, category_id):
        master_rows = [dict(row) for row in con.execute(
            """SELECT category_id, category, subcategory, sensitive, identity_hiding,
                      auto_resolution_allowed FROM categories"""
        )]
        decision = analyze_protected_disclosure(description, master_rows)
        return (
            decision["effective_category_id"] or category_id,
            decision["requires_restricted_review"],
        )


    def draft_record(payload, actor, existing=None, helper_id=None):
        from fastapi.responses import JSONResponse
        if actor is not None and actor.role != 'citizen':
            raise HTTPException(403, 'Only citizens may submit grievance drafts')
        incident_scope, geography_issue = _resolve_incident_scope(payload)
        request_id = (payload.request_id or '').strip() or None
        request_secret = (payload.request_secret or '').strip() or None
        norm_desc = payload.description.strip()
        norm_loc = payload.broad_location.strip()
        if not norm_loc:
            raise HTTPException(422, 'broad_location required')
        workflow_thread_id = (payload.workflow_thread_id or '').strip() or None
        if workflow_thread_id:
            from .agents.langgraph_orchestration import validate_workflow_thread
            if not validate_workflow_thread(
                workflow_thread_id,
                description=norm_desc,
                broad_location=norm_loc,
                db_path=path,
            ):
                raise HTTPException(
                    409,
                    'Workflow thread is unavailable, mismatched, or not awaiting confirmation',
                )
        secret_hash = sha256(request_secret.encode()).hexdigest() if request_secret else None

        def _draft_payload_match(con, row) -> bool:
            location = con.execute(
                """SELECT region_code, district_code, subdistrict_code, locality_code
                   FROM grievance_authorization WHERE grievance_id=?""",
                (row['grievance_id'],),
            ).fetchone()
            stored_scope = {
                key: str(location[key])
                for key in ('region_code', 'district_code', 'subdistrict_code', 'locality_code')
                if location and location[key] is not None
            }
            return (
                (row['description_private'] or '') == norm_desc
                and (row['category_id'] or '') == payload.category_id
                and (row['broad_location'] or '') == norm_loc
                and (row['workflow_thread_id'] or '') == (workflow_thread_id or '')
                and stored_scope == (incident_scope or {})
            )

        def _draft_response(
            gid: str,
            token: str,
            status_code: int = 201,
            replayed: bool = False,
            selected_category_id: str | None = None,
            effective_category_id: str | None = None,
            protected_review: bool = False,
        ):
            body = {'grievance_id': gid, 'citizen_token': token, 'status': 'DRAFT',
                    'next_step': 'Citizen confirmation required before routing.', 'replayed': replayed,
                    'category_id': selected_category_id,
                    'effective_category_id': effective_category_id or selected_category_id,
                    'protected_disclosure_review': protected_review,
                    'jurisdiction_status': 'RESOLVED' if incident_scope else 'UNRESOLVED',
                    'review_reason': geography_issue or (
                        None if incident_scope else 'INCIDENT_LOCATION_REQUIRED_FOR_ROUTING'
                    )}
            return JSONResponse(status_code=status_code, content=body)

        def _replay_existing(con, existing):
            owner = con.execute(
                "SELECT owner_user_id FROM grievance_authorization WHERE grievance_id=?",
                (existing['grievance_id'],),
            ).fetchone()
            if owner and owner['owner_user_id'] is not None:
                if actor is None or actor.user_id != owner['owner_user_id']:
                    raise HTTPException(403, 'Draft belongs to another citizen account')
            if not _draft_payload_match(con, existing):
                raise HTTPException(409, 'request_id conflicts with a different draft payload')
            if existing['status'] != 'DRAFT':
                raise HTTPException(409, 'Draft already submitted; use existing grievance tracking')
            stored_hash = existing['draft_request_secret_hash'] if 'draft_request_secret_hash' in existing.keys() else None
            if stored_hash:
                if not request_secret or not hmac.compare_digest(stored_hash, sha256(request_secret.encode()).hexdigest()):
                    raise HTTPException(403, 'Draft replay requires the original request secret')
                token = secrets.token_urlsafe(24)
                con.execute('UPDATE grievances SET token_sha256=? WHERE grievance_id=?',
                            (sha256(token.encode()).hexdigest(), existing['grievance_id']))
                log(con, existing['grievance_id'], 'CITIZEN', 'DRAFT_REPLAYED', 'IDEMPOTENT_RETRY',
                    'Identical draft replayed with verified request secret; issued recovery token.')
                return _draft_response(
                    existing['grievance_id'],
                    token,
                    status_code=200,
                    replayed=True,
                    selected_category_id=existing['category_id'],
                    effective_category_id=existing['effective_category_id'],
                    protected_review=bool(existing['protected_disclosure_review']),
                )
            raise HTTPException(409, 'Draft replay requires request_secret; start a new draft request if the original response was lost')

        with (nullcontext(existing) if existing is not None else connect(path, isolation_level=None)) as con:
            with (nullcontext() if existing is not None else atomic_transaction(con)):
                c = con.execute('SELECT category_id FROM categories WHERE category_id=?', (payload.category_id,)).fetchone()
                if not c:
                    raise HTTPException(422, 'Unknown category. Choose a category from the loaded master.')

                if request_id:
                    existing = con.execute(
                        '''SELECT grievance_id, token_sha256, draft_request_secret_hash,
                                  description_private, category_id, effective_category_id,
                                  protected_disclosure_review, broad_location, status,
                                  workflow_thread_id FROM grievances WHERE draft_request_id=?''',
                        (request_id,)
                    ).fetchone()
                    if existing:
                        return _replay_existing(con, existing)
                if workflow_thread_id and con.execute(
                    'SELECT 1 FROM grievances WHERE workflow_thread_id=?',
                    (workflow_thread_id,),
                ).fetchone():
                    raise HTTPException(409, 'Workflow thread is already linked to a grievance')

                effective_category_id, protected_review = protected_disclosure_policy(
                    con, norm_desc, payload.category_id
                )
                gid = 'NIV-' + uuid.uuid4().hex[:10].upper()
                token = secrets.token_urlsafe(24)
                try:
                    con.execute('''INSERT INTO grievances(
                        grievance_id,token_sha256,draft_request_id,draft_request_secret_hash,
                        description_private,description_redacted,category_id,effective_category_id,
                        protected_disclosure_review,category_source,category_confidence,
                        broad_location,status,workflow_thread_id,created_at
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                        (gid, sha256(token.encode()).hexdigest(), request_id, secret_hash,
                         norm_desc, redact(norm_desc), payload.category_id, effective_category_id,
                         int(protected_review), 'CITIZEN_SELECTED', None, norm_loc, 'DRAFT',
                         workflow_thread_id, timestamp()))
                except sqlite3.IntegrityError:
                    if not request_id:
                        raise
                    existing = con.execute(
                        '''SELECT grievance_id, token_sha256, draft_request_secret_hash,
                                  description_private, category_id, effective_category_id,
                                  protected_disclosure_review, broad_location, status,
                                  workflow_thread_id FROM grievances WHERE draft_request_id=?''',
                        (request_id,)
                    ).fetchone()
                    if not existing:
                        raise
                    return _replay_existing(con, existing)

                save_grievance_authorization(
                    con,
                    gid,
                    actor.user_id if actor else None,
                    incident_scope,
                    timestamp(),
                )
                draft_actor = f'USER:{helper_id}' if helper_id else (f'USER:{actor.user_id}' if actor else 'CITIZEN')
                log(con, gid, draft_actor, 'DRAFT_CREATED', 'SAATHI_CONSENT' if helper_id else 'CITIZEN_SELECTED',
                    'Helper prepared a draft under citizen consent.' if helper_id else 'Citizen selected the category.')
                if geography_issue:
                    log(
                        con, gid, 'POLICY_ENGINE', 'GEOGRAPHY_REVIEW',
                        geography_issue,
                        'Incident geography is not eligible for routine routing; citizen draft was retained.',
                    )
        return _draft_response(
            gid, token, status_code=201,
            selected_category_id=payload.category_id,
            effective_category_id=effective_category_id,
            protected_review=protected_review,
        )

    @app.patch('/api/grievances/{gid}')
    def update_citizen_draft(
        gid: str,
        payload: DraftUpdateBody,
        response: Response,
        x_citizen_token: str | None = Header(None),
        actor: Actor | None = Depends(get_optional_actor),
    ):
        return update_citizen_draft_record(gid, payload, response, x_citizen_token, actor)

    def update_citizen_draft_record(gid, payload, response, x_citizen_token, actor, existing=None, helper_id=None):
        validate_gid(gid)
        if not payload.model_fields_set:
            raise HTTPException(422, 'At least one editable field is required')
        supplied = payload.model_fields_set
        for required_field in ('description', 'category_id', 'broad_location'):
            if required_field in supplied and getattr(payload, required_field) is None:
                raise HTTPException(422, f'{required_field} cannot be null')

        with (nullcontext(existing) if existing is not None else connect(path, isolation_level=None)) as con:
            with (nullcontext() if existing is not None else atomic_transaction(con)):
                row = con.execute(
                    """SELECT g.*, a.owner_user_id, a.region_code, a.district_code,
                              a.subdistrict_code, a.locality_code
                       FROM grievances g LEFT JOIN grievance_authorization a
                         ON a.grievance_id=g.grievance_id
                       WHERE g.grievance_id=?""",
                    (gid,),
                ).fetchone()
                if row is None:
                    if actor is None:
                        verify_token(None, x_citizen_token or '', grievance_id=gid, db_path=app.state.db_path, con=con)
                    raise HTTPException(404, 'Grievance not found')
                legacy_tracking = require_citizen_case(
                    actor, row, bool(x_citizen_token)
                )
                if legacy_tracking:
                    verify_token(row, x_citizen_token or '', grievance_id=gid, db_path=app.state.db_path, con=con)

                current_scope = case_scope_from_row(row)
                unresolved_human_review = (
                    row['status'] == 'HUMAN_REVIEW' and current_scope is None
                )
                if row['status'] != 'DRAFT' and not unresolved_human_review:
                    raise HTTPException(409, 'Only drafts or unresolved-jurisdiction cases may be edited')
                if unresolved_human_review and supplied - {
                    'broad_location', 'district_code', 'subdistrict_code', 'locality_code'
                }:
                    raise HTTPException(
                        409,
                        'Confirmed unresolved cases may only update incident location',
                    )

                description = payload.description if 'description' in supplied else row['description_private']
                category_id = payload.category_id if 'category_id' in supplied else row['category_id']
                broad_location = payload.broad_location if 'broad_location' in supplied else row['broad_location']
                if 'category_id' in supplied and not con.execute(
                    'SELECT 1 FROM categories WHERE category_id=?', (category_id,)
                ).fetchone():
                    raise HTTPException(422, 'Unknown category. Choose a category from the loaded master.')
                effective_category_id, protected_review = protected_disclosure_policy(
                    con, description, category_id
                )
                geography_payload = {
                    'district_code': (
                        payload.district_code if 'district_code' in supplied else row['district_code']
                    ),
                    'subdistrict_code': (
                        payload.subdistrict_code if 'subdistrict_code' in supplied else row['subdistrict_code']
                    ),
                    'locality_code': (
                        payload.locality_code if 'locality_code' in supplied else row['locality_code']
                    ),
                }
                new_scope, geography_issue = _resolve_incident_scope(geography_payload)
                changed = (
                    description != row['description_private']
                    or category_id != row['category_id']
                    or effective_category_id != (
                        row['effective_category_id'] or row['category_id']
                    )
                    or protected_review != bool(row['protected_disclosure_review'])
                    or broad_location != row['broad_location']
                    or new_scope != current_scope
                )
                if changed:
                    con.execute(
                        """UPDATE grievances SET description_private=?, description_redacted=?,
                           category_id=?, effective_category_id=?, protected_disclosure_review=?,
                           broad_location=? WHERE grievance_id=?""",
                        (
                            description, redact(description), category_id,
                            effective_category_id, int(protected_review), broad_location, gid,
                        ),
                    )
                    scope_values = new_scope or {}
                    con.execute(
                        """INSERT INTO grievance_authorization(
                           grievance_id, owner_user_id, region_code, district_code,
                           subdistrict_code, locality_code, updated_at
                           ) VALUES (?, ?, ?, ?, ?, ?, ?)
                           ON CONFLICT(grievance_id) DO UPDATE SET
                           owner_user_id=excluded.owner_user_id,
                           region_code=excluded.region_code,
                           district_code=excluded.district_code,
                           subdistrict_code=excluded.subdistrict_code,
                           locality_code=excluded.locality_code,
                           updated_at=excluded.updated_at""",
                        (
                            gid,
                            row['owner_user_id'],
                            scope_values.get('region_code'),
                            scope_values.get('district_code'),
                            scope_values.get('subdistrict_code'),
                            scope_values.get('locality_code'),
                            timestamp(),
                        ),
                    )
                    log(
                        con,
                        gid,
                        f'USER:{helper_id}' if helper_id else (f'USER:{actor.user_id}' if actor else 'CITIZEN'),
                        'DRAFT_UPDATED' if row['status'] == 'DRAFT' else 'INCIDENT_LOCATION_UPDATED',
                        'SAATHI_CONSENT' if helper_id else 'CITIZEN_EDIT',
                        'Authorized helper clarified the draft.' if helper_id else 'Citizen updated an editable draft field.',
                    )
                    if geography_issue:
                        log(
                            con, gid, 'POLICY_ENGINE', 'GEOGRAPHY_REVIEW',
                            geography_issue,
                            'Edited incident geography is not eligible for routine routing; draft was retained.',
                        )
                    if unresolved_human_review and new_scope:
                        persist_citizen_notification(con, gid, 'jurisdiction-resolved-by-citizen')
                result_status = row['status']
                _set_private_response(response)
                return {
                    'grievance_id': gid,
                    'status': result_status,
                    'changed': changed,
                    'category_id': category_id,
                    'effective_category_id': effective_category_id,
                    'protected_disclosure_review': protected_review,
                    'jurisdiction_status': 'RESOLVED' if new_scope else 'UNRESOLVED',
                    'review_reason': geography_issue or (
                        None if new_scope else 'INCIDENT_LOCATION_REQUIRED_FOR_ROUTING'
                    ),
                    'confirmation_required': result_status == 'DRAFT',
                }

    @app.post('/api/grievances/{gid}/confirm')
    def confirm(
        gid: str,
        body: ConfirmationBody,
        actor: Actor | None = Depends(get_optional_actor),
    ):
        return confirm_record(gid, body, actor)

    def confirm_record(gid, body, actor, existing=None):
        if actor is None and not body.citizen_token:
            raise HTTPException(422, 'citizen_token is required for anonymous confirmation')
        validate_gid(gid)
        with (nullcontext(existing) if existing is not None else connect(path, isolation_level=None)) as con:
            with (nullcontext() if existing is not None else atomic_transaction(con)):
                row=con.execute('''SELECT g.*, c.sensitive,c.identity_hiding,c.auto_resolution_allowed,
                                           c.sla_days,c.default_priority,c.policy_note,
                                           c.responsible_department_id
                                   ,a.owner_user_id,a.region_code,a.district_code,a.subdistrict_code,a.locality_code
                                   FROM grievances g JOIN categories c
                                     ON c.category_id=COALESCE(g.effective_category_id,g.category_id)
                                   LEFT JOIN grievance_authorization a ON a.grievance_id=g.grievance_id
                                   WHERE g.grievance_id=?''',(gid,)).fetchone()
                if not row:
                    if actor is None:
                        verify_token(None, body.citizen_token, grievance_id=gid, db_path=app.state.db_path, con=con)
                    raise HTTPException(404, 'Grievance not found')
                legacy_tracking = require_citizen_case(actor, row, bool(body.citizen_token))
                if legacy_tracking:
                    verify_token(row,body.citizen_token, grievance_id=gid, db_path=app.state.db_path, con=con)
                if row['status']!='DRAFT':
                    raise HTTPException(409,'This ticket is already confirmed')
                effective_category_id, protected_review = protected_disclosure_policy(
                    con, row['description_private'], row['category_id']
                )
                effective_policy = con.execute(
                    """SELECT sensitive, identity_hiding, auto_resolution_allowed,
                              sla_days, default_priority, policy_note,
                              responsible_department_id
                       FROM categories WHERE category_id=?""",
                    (effective_category_id,),
                ).fetchone()
                if effective_policy is None:
                    raise HTTPException(503, 'Effective category policy could not be verified')
                decision=requires_human_review(
                    CategoryPolicy(
                        effective_category_id,
                        bool(effective_policy['sensitive']),
                        bool(effective_policy['identity_hiding']),
                        bool(effective_policy['auto_resolution_allowed']),
                    ),
                    row['category_confidence'],
                    citizen_category_confirmed=row['category_source'] == 'CITIZEN_SELECTED',
                )
                stored_scope = case_scope_from_row(row)
                validated_scope = None
                geography_issue = None
                if stored_scope:
                    try:
                        validated_scope = resolve_geographic_scope(**stored_scope)
                    except HTTPException as exc:
                        if exc.status_code == 422:
                            geography_issue = (
                                "QUARANTINED_GEOGRAPHY"
                                if exc.detail == "QUARANTINED_GEOGRAPHY"
                                else "INVALID_OR_MISMATCHED_GEOGRAPHY"
                            )
                        elif exc.status_code == 503:
                            geography_issue = "GEOGRAPHY_REFERENCE_UNAVAILABLE"
                        else:
                            raise
                else:
                    previous_geography_review = con.execute(
                        """SELECT rule_code FROM audit_events
                           WHERE grievance_id=? AND action='GEOGRAPHY_REVIEW'
                           ORDER BY created_at DESC, rowid DESC LIMIT 1""",
                        (gid,),
                    ).fetchone()
                    if previous_geography_review:
                        geography_issue = previous_geography_review["rule_code"]
                unresolved_jurisdiction = validated_scope is None
                master_rows = [dict(entry) for entry in con.execute(
                    """SELECT category_id, category, subcategory, sensitive, identity_hiding,
                              auto_resolution_allowed FROM categories"""
                )]
                protected_decision = analyze_protected_disclosure(
                    row["description_private"], master_rows
                )
                insufficient, sufficiency_reason = evaluate_sufficiency(
                    description=row["description_private"],
                    broad_location=row["broad_location"],
                    protected_decision=protected_decision,
                )
                human_review_required = bool(
                    decision.human_review or protected_review or unresolved_jurisdiction
                    or insufficient
                )
                status='HUMAN_REVIEW' if human_review_required else 'ASSIGNED'
                policy_rule = (
                    'SENSITIVE_HUMAN_ONLY'
                    if decision.human_review or protected_review else
                    sufficiency_reason
                    if insufficient else
                    'QUARANTINED_GEOGRAPHY_REVIEW'
                    if geography_issue == 'QUARANTINED_GEOGRAPHY' else
                    'UNRESOLVED_JURISDICTION_REVIEW'
                    if unresolved_jurisdiction else decision.rule
                )
                policy = snapshot_category_policy(
                    con,
                    gid,
                    effective_category_id,
                    validated_scope,
                    {
                        'sla_days': effective_policy['sla_days'],
                        'default_priority': effective_policy['default_priority'],
                        'policy_note': effective_policy['policy_note'],
                        'responsible_department_id': effective_policy['responsible_department_id'],
                        'sensitive': effective_policy['sensitive'],
                        'identity_hiding': effective_policy['identity_hiding'],
                        'auto_resolution_allowed': effective_policy['auto_resolution_allowed'],
                    },
                )
                due=(now()+timedelta(days=policy['sla_days'])).isoformat()
                con.execute(
                    '''UPDATE grievances SET effective_category_id=?,
                       protected_disclosure_review=?, status=?, department_id=?,
                       confirmed_at=?,due_at=? WHERE grievance_id=?''',
                    (
                        effective_category_id, int(protected_review), status,
                        effective_policy['responsible_department_id'], timestamp(), due, gid,
                    ),
                )
                simulated = False
                if not human_review_required:
                    try:
                        resolve_geographic_scope(**validated_scope)
                    except HTTPException as exc:
                        if exc.status_code in {422, 503}:
                            raise HTTPException(
                                409,
                                "Incident geography changed before routing; retry confirmation for human review",
                            ) from exc
                        raise
                    if effective_policy['auto_resolution_allowed']:
                        from .agents.routine_dispatch import dispatch
                        service = None
                        if existing is None and getattr(body, 'simulate_routing_correction', False):
                            service = (app.state.verification_days, app.state.resolution_requirements)
                        created, dispatch_engine = dispatch(con, gid, validated_scope, service)
                        if service and con.execute("SELECT 1 FROM grievances WHERE grievance_id=? AND status='AWAITING_CITIZEN'", (gid,)).fetchone():
                            status = 'AWAITING_CITIZEN'
                            simulated = True
                            log(con, gid, 'AI_SYSTEM', 'WORK_COMPLETED', 'SIMULATED_ROUTING_VERIFIED',
                                'Simulated queue correction verified. No physical repair. Awaiting citizen verdict.')
                        if created:
                            log(con, gid, 'AI_SYSTEM', 'ROUTINE_DISPATCH', 'WORK_ORDER_VERIFIED',
                                'Local work order created and checked against confirmed scope and department.')
                    else:
                        con.execute('''INSERT OR IGNORE INTO work_orders(work_order_id,grievance_id,department_id,state,idempotency_key,created_at)
                                VALUES (?,?,?,?,?,?)''',
                                (str(uuid.uuid4()),gid,effective_policy['responsible_department_id'],'CREATED',f'initial-route:{gid}',timestamp()))
                log(con,gid,'POLICY_ENGINE','POLICY_GATE',policy_rule,
                    'Incident geography is not eligible for routine routing; restricted review required.'
                    if geography_issue else
                    'Incident jurisdiction is unresolved; explicit human review required.'
                    if unresolved_jurisdiction else decision.reason)
                log(
                    con, gid, 'SYSTEM_ROUTER', 'POLICY_SNAPSHOT',
                    'SCOPED_POLICY_VERSION' if policy['policy_version_id'] else 'CATEGORY_MASTER_BASELINE',
                    f"Confirmation captured SLA {policy['sla_days']} days; "
                    f"policy_version_id={policy['policy_version_id'] or 'BASELINE'}.",
                )
                log(con,gid,'SYSTEM_ROUTER','ASSIGN_OR_ESCALATE',policy_rule,
                    'Human review requested.' if human_review_required else (
                        'Incident jurisdiction unresolved; no staff assignment or work order created.'
                        if unresolved_jurisdiction else
                        f"Mock assignment to {effective_policy['responsible_department_id']} created."
                    ))
                if not human_review_required:
                    work_order_id = con.execute(
                        "SELECT work_order_id FROM work_orders WHERE grievance_id=?",
                        (gid,),
                    ).fetchone()['work_order_id']
                    webhook_id = con.execute(
                        "SELECT mock_webhook_id FROM departments WHERE department_id=?",
                        (effective_policy['responsible_department_id'],),
                    ).fetchone()['mock_webhook_id']
                    event_key = f'mock-webhook-dispatched:{work_order_id}'
                    con.execute(
                        """INSERT INTO notifications(
                            notification_id, grievance_id, channel, event_key, state, created_at
                           ) VALUES (?, ?, 'mock_government_dispatch', ?, 'SIMULATED_DELIVERED', ?)
                           ON CONFLICT(grievance_id, channel, event_key) DO NOTHING""",
                        ('NOTIF-' + uuid.uuid4().hex[:8].upper(), gid, event_key, timestamp()),
                    )
                    log(
                        con, gid, 'SYSTEM_ROUTER', 'MOCK_WEBHOOK_EXECUTED',
                        'SIMULATED_DISPATCH',
                        f"No external delivery occurred; mock_webhook_id={webhook_id} "
                        f"work_order_id={work_order_id}",
                    )
                persist_citizen_notification(con, gid, 'case-confirmed')
                if simulated:
                    persist_citizen_notification(con, gid, f'work-order-completed:{work_order_id}')
            result = {
                'grievance_id':gid,'status':status,'policy_rule':policy_rule,'due_at':due,
                'category_id': row['category_id'],
                'effective_category_id': effective_category_id,
                'protected_disclosure_review': protected_review,
                'department_id':effective_policy['responsible_department_id'],
                'policy_version_id':policy['policy_version_id'],
                'sla_days':policy['sla_days'],
                'jurisdiction_status':'UNRESOLVED' if unresolved_jurisdiction else 'RESOLVED',
                'review_reason': geography_issue or (
                    sufficiency_reason if insufficient else
                    'UNRESOLVED_JURISDICTION' if unresolved_jurisdiction else
                    decision.rule if decision.human_review else
                    'PROTECTED_DISCLOSURE_REVIEW' if protected_review else None
                ),
                'work_order_created': bool(not human_review_required),
            }
        if not human_review_required and effective_policy['auto_resolution_allowed'] and existing is None:
            if simulated:
                result['simulated_service'] = 'SIMULATED_ROUTING_VERIFIED'
                trace('service_verification', {'synthetic': True, 'tool_name': 'routing_correction', 'tool_status': 'verified'})
            trace('routine_dispatch', {
                'component': 'policy', 'actor': 'AI_SYSTEM', 'tool_name': 'initial_work_order',
                'tool_status': 'verified', 'authorization_outcome': 'allowed', 'mode': dispatch_engine,
            })
        trace('policy_evaluation', {
            'component': 'policy',
            'scenario': 'citizen_confirmation',
            'category_id': effective_category_id,
            'sensitive': bool(effective_policy['sensitive']),
            'identity_hiding': bool(effective_policy['identity_hiding']),
            'auto_resolution_allowed': bool(effective_policy['auto_resolution_allowed']),
            'protected_disclosure_review': protected_review,
            'policy_decision': status,
            'policy_reason': policy_rule,
            'status_after': status,
        })
        if row['workflow_thread_id']:
            from .agents.langgraph_orchestration import (
                WorkflowAccessDenied,
                WorkflowConflict,
                WorkflowNotFound,
                confirmation_event as make_confirmation_event,
                run_graph,
            )
            operation = {
                'grievance_id':gid,
                'category_id':row['category_id'],
                'effective_category_id':effective_category_id,
                'protected_disclosure_review':protected_review,
                'status':status,
                'policy_rule':policy_rule,
                'work_order_created':result['work_order_created'],
                'simulated_service':result.get('simulated_service'),
                'policy_snapshot':{
                    'category_id':effective_category_id,
                    'sensitive':bool(effective_policy['sensitive']),
                    'identity_hiding':bool(effective_policy['identity_hiding']),
                    'auto_resolution_allowed':bool(effective_policy['auto_resolution_allowed']),
                },
            }
            try:
                graph_result = run_graph(
                    row['description_private'],
                    broad_location=row['broad_location'],
                    confirmation_event=make_confirmation_event(
                        confirmed=True,
                        authenticated=True,
                        actor=f'USER:{actor.user_id}' if actor else 'LEGACY_TRACKING',
                    ),
                    thread_id=row['workflow_thread_id'],
                    actor_user_id=actor.user_id if actor else None,
                    db_path=path,
                    confirmed_operation=operation,
                )
            except (
                sqlite3.Error,
                OSError,
                RuntimeError,
                ValueError,
                WorkflowAccessDenied,
                WorkflowConflict,
                WorkflowNotFound,
            ) as exc:
                result['workflow_execution'] = {
                    'status':'RETRY_REQUIRED',
                    'error_code':type(exc).__name__,
                }
            else:
                result['workflow_execution'] = {
                    'status':'COMPLETED' if graph_result.get('resumed') else 'NOT_COMPLETED',
                    'thread_id':graph_result.get('thread_id'),
                    'trace_id':graph_result.get('trace_id'),
                    'audit_nodes':[entry.get('node') for entry in graph_result.get('audit_trace', [])],
                }
        return result

    def citizen_case_rows(con, user_id: int, *, status_filter: str | None = None,
                          limit: int = 20, offset: int = 0) -> list[dict]:
        query = """SELECT g.grievance_id, g.description_private AS description, g.category_id,
                          g.broad_location, g.status, g.created_at, g.confirmed_at,
                          g.due_at, g.closed_at, g.department_id,
                          a.region_code, a.district_code, a.subdistrict_code,
                          a.locality_code
                   FROM grievances g JOIN grievance_authorization a
                     ON a.grievance_id=g.grievance_id
                   WHERE a.owner_user_id=?"""
        params: list = [user_id]
        if status_filter:
            query += " AND g.status=?"
            params.append(status_filter)
        query += " ORDER BY g.created_at DESC, g.grievance_id DESC LIMIT ? OFFSET ?"
        params.extend((limit, offset))
        return [dict(row) for row in con.execute(query, params).fetchall()]

    def setu_mutate(con, actor, op, row):
        if set(op.fields) - set(DraftUpdateBody.model_fields):
            raise HTTPException(422, "Unsupported draft fields")
        if op.action == "create":
            result = draft_record(NewComplaint.model_validate(op.fields), actor, con)
            return json.loads(result.body)["grievance_id"]
        gid = row["gid"]
        if op.action == "edit":
            if con.execute("SELECT status FROM grievances WHERE grievance_id=?", (gid,)).fetchone()[0] != "DRAFT":
                raise HTTPException(409, "Draft already confirmed")
            update_citizen_draft_record(gid, DraftUpdateBody.model_validate(op.fields), Response(), None, actor, con)
        else:
            if not op.citizen_confirmed or op.fields:
                raise HTTPException(422, "Explicit citizen confirmation required")
            confirm_record(gid, TokenBody(), actor, con)
        return gid

    def assisted_draft(con, consent, change):
        from pydantic import ValidationError
        allowed = set(DraftUpdateBody.model_fields) if change.action == "create" else {"description"}
        if set(change.fields) - allowed:
            raise HTTPException(422, "Fields outside consent")
        gid = consent["gid"]
        category = change.fields.get("category_id")
        description = change.fields.get("description", "")
        if gid:
            case = con.execute(
                "SELECT category_id,status,description_private FROM grievances WHERE grievance_id=?",
                (gid,),
            ).fetchone()
            if not case or case["status"] != "DRAFT":
                raise HTTPException(409, "Draft no longer editable")
            category = case["category_id"]
            if not description:
                description = case["description_private"]
        policy = con.execute("SELECT sensitive,identity_hiding FROM categories WHERE category_id=?", (category,)).fetchone()
        if not policy or any(policy):
            raise HTTPException(403, "This category requires direct citizen reporting")
        _, protected_review = protected_disclosure_policy(con, description, category)
        if protected_review:
            raise HTTPException(403, "Protected disclosures require direct citizen reporting")
        owner = Actor(consent["owner"], "", "citizen", None, None, frozenset(), 0)
        try:
            if not gid:
                response = draft_record(NewComplaint.model_validate(change.fields), owner, con, consent["helper"])
                return json.loads(response.body)["grievance_id"]
            update_citizen_draft_record(gid, DraftUpdateBody.model_validate(change.fields), Response(), None, owner, con, consent["helper"])
        except ValidationError:
            raise HTTPException(422, "Invalid draft fields")
        return gid

    app.state.assisted_draft = assisted_draft
    app.state.setu_mutate = setu_mutate

    @app.get('/api/grievances/search')
    def search_grievances(
        response: Response,
        actor: Actor = Depends(get_actor),
        q: str | None = Query(default=None, max_length=120),
        grievance_id: str | None = Query(default=None, max_length=32),
        category_id: str | None = Query(default=None, max_length=32),
        status: str | None = Query(default=None, max_length=32),
        department_id: str | None = Query(default=None, max_length=64),
        district_code: str | None = Query(default=None, max_length=16),
        subdistrict_code: str | None = Query(default=None, max_length=16),
        locality_code: str | None = Query(default=None, max_length=64),
        date_from: str | None = Query(default=None, max_length=32),
        date_to: str | None = Query(default=None, max_length=32),
        priority: str | None = Query(default=None, max_length=16),
        page: int = Query(default=1, ge=1),
        limit: int = Query(default=20, ge=1, le=100),
    ):
        """Database-backed, caller-scoped grievance search."""
        with connect(path) as con:
            rows = visible_case_rows(con, actor, 'read')
            needle = q.casefold().strip() if q else ''
            filtered = []
            for row in rows:
                protected = bool(
                    row['sensitive'] or row['identity_hiding']
                    or row['protected_disclosure_review']
                )
                if protected and (district_code or subdistrict_code or locality_code):
                    continue
                if grievance_id and row['grievance_id'].casefold() != grievance_id.casefold():
                    continue
                if category_id and row['category_id'] != category_id:
                    continue
                if status and row['status'] != status:
                    continue
                if department_id and row['department_id'] != department_id:
                    continue
                if district_code and row.get('district_code') != district_code:
                    continue
                if subdistrict_code and row.get('subdistrict_code') != subdistrict_code:
                    continue
                if locality_code and row.get('locality_code') != locality_code:
                    continue
                if date_from and str(row['created_at']) < date_from:
                    continue
                if date_to and str(row['created_at']) > date_to:
                    continue
                if priority and str(row.get('priority') or '').casefold() != priority.casefold():
                    continue
                if needle:
                    description = '' if protected else str(row.get('description_redacted') or '')
                    haystack = ' '.join((
                        row['grievance_id'], row['category_id'],
                        '' if protected else str(row.get('broad_location') or ''), description,
                    ))
                    if needle not in haystack.casefold():
                        continue
                filtered.append(row)
            filtered.sort(key=lambda row: str(row['created_at']), reverse=True)
            total = len(filtered)
            start = (page - 1) * limit
            page_rows = filtered[start:start + limit]
            cases = []
            for row in page_rows:
                protected = bool(
                    row['sensitive'] or row['identity_hiding']
                    or row['protected_disclosure_review']
                )
                cases.append({
                    'grievance_id': row['grievance_id'],
                    'category_id': row['category_id'],
                    'status': row['status'],
                    'department_id': row['department_id'],
                    'district_code': None if protected else row.get('district_code'),
                    'subdistrict_code': None if protected else row.get('subdistrict_code'),
                    'locality_code': None if protected else row.get('locality_code'),
                    'broad_location': None if protected else row.get('broad_location'),
                    'description': None if protected else row.get('description_redacted'),
                    'priority': row.get('priority'),
                    'created_at': row['created_at'],
                    'due_at': row.get('due_at'),
                })
        _set_private_response(response)
        return {
            'cases': cases,
            'pagination': {
                'page': page, 'limit': limit, 'total': total,
                'returned': len(cases), 'pages': (total + limit - 1) // limit,
            },
        }

    @app.get('/api/citizen/grievances')
    def citizen_grievance_history(
        response: Response,
        actor: Actor = Depends(get_actor),
        status: str | None = Query(None, max_length=32),
        page: int = Query(1, ge=1),
        limit: int = Query(20, ge=1, le=100),
    ):
        require_roles(actor, 'citizen')
        status_filter = status.upper() if status else None
        allowed_statuses = {
            'DRAFT', 'ASSIGNED', 'HUMAN_REVIEW', 'REOPENED',
            'AWAITING_CITIZEN', 'PARTIALLY_RESOLVED', 'CLOSED',
        }
        if status_filter and status_filter not in allowed_statuses:
            raise HTTPException(422, 'Unsupported grievance status filter')
        with connect(path) as con:
            total_query = """SELECT COUNT(*) FROM grievances g
                             JOIN grievance_authorization a
                               ON a.grievance_id=g.grievance_id
                             WHERE a.owner_user_id=?"""
            params = [actor.user_id]
            if status_filter:
                total_query += " AND g.status=?"
                params.append(status_filter)
            total = con.execute(total_query, params).fetchone()[0]
            cases = citizen_case_rows(
                con,
                actor.user_id,
                status_filter=status_filter,
                limit=limit,
                offset=(page - 1) * limit,
            )
        _set_private_response(response)
        return {
            'cases': cases,
            'pagination': {
                'page': page,
                'limit': limit,
                'total': total,
                'returned': len(cases),
                'pages': (total + limit - 1) // limit,
            },
        }

    @app.get('/api/citizen/dashboard')
    def citizen_dashboard(
        response: Response,
        actor: Actor = Depends(get_actor),
    ):
        require_roles(actor, 'citizen')
        with connect(path) as con:
            counts = {
                row['status']: row['count']
                for row in con.execute(
                    """SELECT g.status, COUNT(*) AS count FROM grievances g
                       JOIN grievance_authorization a
                         ON a.grievance_id=g.grievance_id
                       WHERE a.owner_user_id=? GROUP BY g.status""",
                    (actor.user_id,),
                )
            }
            recent = citizen_case_rows(con, actor.user_id, limit=5)
            notification_count = con.execute(
                """SELECT COUNT(*) FROM notifications n
                   JOIN grievance_authorization a
                     ON a.grievance_id=n.grievance_id
                   WHERE a.owner_user_id=? AND n.channel='citizen_portal'""",
                (actor.user_id,),
            ).fetchone()[0]
        _set_private_response(response)
        return {
            'user_id': actor.user_id,
            'total_grievances': sum(counts.values()),
            'status_counts': counts,
            'citizen_notifications': notification_count,
            'recent_grievances': recent,
        }

    @app.get('/api/grievances/{gid}')
    def tracking(
        gid: str,
        response: Response,
        x_citizen_token: str | None = Header(None),
        actor: Actor | None = Depends(get_optional_actor),
    ):
        validate_gid(gid)
        with connect(path) as con:
            row=con.execute(
                """SELECT g.*, a.owner_user_id, a.region_code, a.district_code,
                          a.subdistrict_code, a.locality_code
                   FROM grievances g
                   LEFT JOIN grievance_authorization a ON a.grievance_id=g.grievance_id
                   WHERE g.grievance_id=?""",
                (gid,),
            ).fetchone()
            if not row:
                if actor is None:
                    verify_token(None, x_citizen_token or '', grievance_id=gid, db_path=app.state.db_path, con=con)
                raise HTTPException(404, 'Grievance not found')
            legacy_tracking = require_citizen_case(
                actor, row, bool(x_citizen_token)
            )
            if legacy_tracking:
                verify_token(row,x_citizen_token or '', grievance_id=gid, db_path=app.state.db_path, con=con)
            info=dict(row)
            info.pop('token_sha256',None)
            info.pop('draft_request_secret_hash', None)
            private_description = info.pop('description_private', None)
            info.pop('owner_user_id',None)
            if actor is not None and row['owner_user_id'] == actor.user_id:
                info['description'] = private_description
            scope = case_scope_from_row(row)
            info['jurisdiction_status'] = 'RESOLVED' if scope else 'UNRESOLVED'
            review_event = None
            if row['status'] == 'HUMAN_REVIEW':
                review_event = con.execute(
                    """SELECT rule_code FROM audit_events
                       WHERE grievance_id=? AND action IN ('GEOGRAPHY_REVIEW', 'POLICY_GATE')
                       ORDER BY created_at DESC, rowid DESC LIMIT 1""",
                    (gid,),
                ).fetchone()
            info['review_reason'] = (
                review_event['rule_code'] if review_event else 'HUMAN_REVIEW_REQUIRED'
            ) if row['status'] == 'HUMAN_REVIEW' else (
                'UNRESOLVED_JURISDICTION' if not scope and row['status'] != 'DRAFT' else None
            )
            info['audit']=[dict(x) for x in con.execute('SELECT action,rule_code,reason,created_at FROM audit_events WHERE grievance_id=? ORDER BY created_at',(gid,))]
            info['work_orders'] = [
                dict(item)
                for item in con.execute(
                    """SELECT work_order_id, state, created_at, completed_at
                       FROM work_orders WHERE grievance_id=?
                       ORDER BY created_at, rowid""",
                    (gid,),
                )
            ]
            info['resolution_status'] = (
                'CITIZEN_CONFIRMED' if row['status'] == 'CLOSED' else
                'PARTIALLY_RESOLVED' if row['status'] == 'PARTIALLY_RESOLVED' else
                'DISPUTED' if row['status'] == 'REOPENED' else
                'AWAITING_HUMAN_REVIEW' if row['status'] == 'HUMAN_REVIEW' else
                'IN_PROGRESS' if row['status'] != 'DRAFT' else 'DRAFT'
            )
            _set_private_response(response)
            deadline = con.execute("""SELECT v.work_order_id,v.due_at FROM work_orders w
                LEFT JOIN prooflock_verification_v1 v USING(work_order_id)
                WHERE w.grievance_id=? ORDER BY w.created_at DESC,w.rowid DESC LIMIT 1""", (gid,)).fetchone()
            if actor is not None and actor.role == 'citizen' and row['owner_user_id'] == actor.user_id:
                info['repair_evidence'] = [dict(item) for item in con.execute(
                    """SELECT evidence_id, work_order_id, evidence_type, caption, created_at
                       FROM work_order_evidence WHERE grievance_id=? ORDER BY created_at, rowid""", (gid,)
                )]
                info['repair_files'] = [dict(item) for item in con.execute(
                    """SELECT r.evidence_id, r.version, r.work_order_id FROM private_evidence_refs_v1 r
                       JOIN users u ON u.user_id=r.owner
                       WHERE r.grievance_id=? AND r.work_order_id IS NOT NULL AND u.role IN ('officer','regional_admin')
                       ORDER BY r.rowid""", (gid,)
                )]
            info["resolution_contract"] = {
                "category_id": row["category_id"],
                "department_id": row["department_id"],
                "required_evidence_types": prooflock_deadlines.effective_types(con, gid, row["category_id"], app.state.resolution_requirements),
                "officer_assertion_required": True, "citizen_verification_required": True,
                "latest_assertion": dict(deadline) if deadline and deadline["work_order_id"] else None,
            }
            return info

    @app.post('/api/grievances/{gid}/evidence', status_code=201)
    def submit_citizen_evidence(
        gid: str,
        payload: CitizenEvidenceBody,
        response: Response,
        x_citizen_token: str | None = Header(None),
        actor: Actor | None = Depends(get_optional_actor),
    ):
        validate_gid(gid)
        caption = payload.caption.strip()
        idempotency_key = payload.idempotency_key.strip()
        if not caption or len(idempotency_key) < 8:
            raise HTTPException(422, 'Evidence caption and idempotency key must be non-empty')
        content_hash = sha256(
            f'{payload.evidence_type}\0{caption}'.encode('utf-8')
        ).hexdigest()
        with connect(path, isolation_level=None) as con:
            with atomic_transaction(con):
                row = con.execute(
                    """SELECT g.grievance_id, g.status, a.owner_user_id
                       FROM grievances g LEFT JOIN grievance_authorization a
                         ON a.grievance_id=g.grievance_id
                       WHERE g.grievance_id=?""",
                    (gid,),
                ).fetchone()
                if row is None:
                    if actor is None:
                        verify_token(None, x_citizen_token or '', grievance_id=gid, db_path=app.state.db_path, con=con)
                    raise HTTPException(404, 'Grievance not found')
                legacy_tracking = require_citizen_case(
                    actor, row, bool(x_citizen_token)
                )
                if legacy_tracking:
                    verify_token(row, x_citizen_token or '', grievance_id=gid, db_path=app.state.db_path, con=con)
                if row['status'] in {'DRAFT', 'CLOSED'}:
                    raise HTTPException(
                        409,
                        'Evidence can only be added to a confirmed, open grievance',
                    )
                existing = con.execute(
                    """SELECT evidence_id, evidence_type, caption, created_at,
                              content_sha256 FROM citizen_evidence
                       WHERE grievance_id=? AND idempotency_key=?""",
                    (gid, idempotency_key),
                ).fetchone()
                if existing:
                    if existing['content_sha256'] != content_hash:
                        raise HTTPException(409, 'Evidence idempotency key conflicts with existing content')
                    _set_private_response(response)
                    return JSONResponse(status_code=200, content={
                        'evidence_id': existing['evidence_id'],
                        'grievance_id': gid,
                        'evidence_type': existing['evidence_type'],
                        'caption': existing['caption'],
                        'created_at': existing['created_at'],
                        'idempotent': True,
                    })
                evidence_id = 'EVD-' + uuid.uuid4().hex[:16].upper()
                created_at = timestamp()
                con.execute(
                    """INSERT INTO citizen_evidence(
                        evidence_id, grievance_id, idempotency_key, evidence_type,
                        caption, content_sha256, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        evidence_id,
                        gid,
                        idempotency_key,
                        payload.evidence_type,
                        caption,
                        content_hash,
                        created_at,
                    ),
                )
                log(
                    con,
                    gid,
                    f'USER:{actor.user_id}' if actor else 'CITIZEN',
                    'CITIZEN_EVIDENCE_ADDED',
                    'CITIZEN_EVIDENCE',
                    'Citizen evidence metadata recorded.',
                )
                persist_citizen_notification(con, gid, f'evidence-submitted:{evidence_id}')
        _set_private_response(response)
        return {
            'evidence_id': evidence_id,
            'grievance_id': gid,
            'evidence_type': payload.evidence_type,
            'caption': caption,
            'created_at': created_at,
            'idempotent': False,
        }

    @app.get('/api/grievances/{gid}/evidence')
    def list_citizen_evidence(
        gid: str,
        response: Response,
        x_citizen_token: str | None = Header(None),
        actor: Actor | None = Depends(get_optional_actor),
    ):
        validate_gid(gid)
        with connect(path) as con:
            row = con.execute(
                """SELECT g.grievance_id, a.owner_user_id FROM grievances g
                   LEFT JOIN grievance_authorization a
                     ON a.grievance_id=g.grievance_id
                   WHERE g.grievance_id=?""",
                (gid,),
            ).fetchone()
            if row is None:
                if actor is None:
                    verify_token(None, x_citizen_token or '', grievance_id=gid, db_path=app.state.db_path, con=con)
                raise HTTPException(404, 'Grievance not found')
            legacy_tracking = require_citizen_case(
                actor, row, bool(x_citizen_token)
            )
            if legacy_tracking:
                verify_token(row, x_citizen_token or '', grievance_id=gid, db_path=app.state.db_path, con=con)
            evidence = [
                dict(item)
                for item in con.execute(
                    """SELECT evidence_id, evidence_type, caption, created_at
                       FROM citizen_evidence WHERE grievance_id=?
                       ORDER BY created_at, evidence_id""",
                    (gid,),
                )
            ]
        _set_private_response(response)
        return {'grievance_id': gid, 'evidence': evidence}

    @app.post('/api/grievances/{gid}/feedback')
    def feedback(
        gid: str,
        body: FeedbackBody,
        actor: Actor | None = Depends(get_optional_actor),
    ):
        result = feedback_record(gid, body, actor)
        trace("prooflock_verdict", {
            "component": "policy", "tool_status": "processed",
            "policy_reason": result.get("policy_rule") or result.get("resolution_status"),
            "status_after": result.get("status"),
        })
        return result

    def feedback_record(gid, body, actor):
        if actor is None and not body.citizen_token:
            raise HTTPException(422, 'citizen_token is required for anonymous feedback')
        validate_gid(gid)
        if body.resolution is None:
            if body.fixed is None:
                raise HTTPException(422, 'fixed or resolution is required')
            resolution = 'resolved' if body.fixed else 'not_resolved'
        else:
            resolution = body.resolution
            if body.fixed is not None:
                expected_fixed = resolution == 'resolved'
                if body.fixed != expected_fixed:
                    raise HTTPException(422, 'fixed conflicts with resolution')
        with connect(path, isolation_level=None) as con:
            with atomic_transaction(con):
                row=con.execute('''SELECT g.*,c.sensitive,c.identity_hiding,c.auto_resolution_allowed,
                    a.owner_user_id FROM grievances g JOIN categories c
                    ON c.category_id=COALESCE(g.effective_category_id,g.category_id)
                    LEFT JOIN grievance_authorization a ON a.grievance_id=g.grievance_id
                    WHERE g.grievance_id=?''',(gid,)).fetchone()
                if not row:
                    if actor is None:
                        verify_token(None, body.citizen_token, grievance_id=gid, db_path=app.state.db_path, con=con)
                    raise HTTPException(404, 'Grievance not found')
                legacy_tracking = require_citizen_case(actor, row, bool(body.citizen_token))
                if legacy_tracking:
                    verify_token(row,body.citizen_token, grievance_id=gid, db_path=app.state.db_path, con=con)
                if row['status']=='DRAFT':
                    raise HTTPException(409,'Confirm complaint first')
                if row['status']=='CLOSED':
                    raise HTTPException(409,'Already closed. A separate appeal workflow is needed.')
                work=con.execute('SELECT * FROM work_orders WHERE grievance_id=? ORDER BY created_at DESC,rowid DESC LIMIT 1',(gid,)).fetchone()
                if body.work_order_id and (not work or work['work_order_id'] != body.work_order_id):
                    raise HTTPException(409, 'Feedback refers to a superseded work order')
                if resolution == 'resolved' and (body.dispute_reason or body.evidence_ids):
                    raise HTTPException(422, 'Dispute details require a partial or unresolved verdict')
                if resolution in {'not_resolved', 'partial'}:
                    refs = sorted(set(body.evidence_ids))
                    for ref in refs:
                        caption = con.execute(
                            'SELECT 1 FROM citizen_evidence WHERE grievance_id=? AND evidence_id=?',
                            (gid, ref),
                        ).fetchone() if len(ref) <= 128 else None
                        binary = con.execute(
                            """SELECT 1 FROM private_evidence_refs_v1 WHERE grievance_id=? AND owner=?
                               AND evidence_id || ':' || version=?""", (gid, row["owner_user_id"], ref)
                        ).fetchone() if len(ref) <= 128 else None
                        if not caption and not binary:
                            raise HTTPException(422, 'Invalid supporting evidence reference')
                    metadata = json.dumps({
                        'work_order_id': work['work_order_id'] if work else None,
                        'dispute_reason': body.dispute_reason or 'other', 'evidence_ids': refs,
                    }, sort_keys=True)
                    previous = con.execute(
                        """SELECT dispute_id,action,note,evidence_json FROM dispute_records
                           WHERE grievance_id=? ORDER BY rowid DESC LIMIT 1""", (gid,)
                    ).fetchone()
                    expected_action = 'PARTIAL_RESOLUTION' if resolution == 'partial' else 'DISPUTE'
                    if (previous and previous['action'] == expected_action and
                            previous['evidence_json'] == metadata and previous['note'] == body.note):
                        return {'grievance_id': gid, 'status': row['status'], 'auto_closed': False,
                                'resolution_status': 'PARTIALLY_RESOLVED' if resolution == 'partial' else 'DISPUTED',
                                'dispute_id': previous['dispute_id'], 'idempotent': True}
                    if work:
                        con.execute("DELETE FROM prooflock_verdict_v1 WHERE work_order_id=?", (work["work_order_id"],))
                    dispute_id = 'DSP-' + uuid.uuid4().hex[:12].upper()
                    partial = resolution == 'partial'
                    next_status = 'PARTIALLY_RESOLVED' if partial else 'REOPENED'
                    action = 'PARTIAL_RESOLUTION' if partial else 'DISPUTE'
                    rule = 'CITIZEN_PARTIAL_RESOLUTION' if partial else 'CITIZEN_DISPUTE'
                    message = (
                        'Citizen reports partial resolution; corrective human review required.'
                        if partial else
                        'Citizen says the grievance is not fixed; assigned to follow-up queue.'
                    )
                    con.execute(
                        "UPDATE grievances SET status=?, citizen_feedback=? WHERE grievance_id=?",
                        (next_status, body.note, gid),
                    )
                    log(con,gid,'CITIZEN',action,rule,message)
                    con.execute(
                        'INSERT INTO dispute_records (dispute_id, grievance_id, actor, action, note, evidence_json, created_at) VALUES (?,?,?,?,?,?,?)',
                        (dispute_id, gid, 'CITIZEN', action, body.note or '', metadata, timestamp())
                    )
                    failed_cycles = con.execute(
                        """SELECT COUNT(DISTINCT json_extract(evidence_json,'$.work_order_id'))
                           FROM dispute_records WHERE grievance_id=? AND action IN ('DISPUTE','PARTIAL_RESOLUTION')""",
                        (gid,),
                    ).fetchone()[0]
                    if failed_cycles >= 2 and work:
                        key = 'repeat-resolution-failure:' + work['work_order_id']
                        inserted = con.execute(
                            """INSERT INTO notifications(notification_id,grievance_id,channel,event_key,state,created_at)
                               VALUES (?,?,'sla_rescue',?,'PENDING',?)
                               ON CONFLICT(grievance_id,channel,event_key) DO NOTHING""",
                            ('NOTIF-' + uuid.uuid4().hex, gid, key, timestamp()),
                        ).rowcount
                        if inserted:
                            log(con, gid, 'POLICY_ENGINE', 'REPEATED_RESOLUTION_FAILURE',
                                'HUMAN_ESCALATION', 'Citizen disputed multiple work-order cycles.')
                    persist_citizen_notification(con, gid, f'{action.lower()}:{dispute_id}')
                    return {
                        'grievance_id': gid,
                        'status': next_status,
                        'resolution_status': 'PARTIALLY_RESOLVED' if partial else 'DISPUTED',
                        'auto_closed': False,
                        'reason': message,
                        'dispute_id': dispute_id,
                    }
                from .agents.routine_dispatch import verified_service
                evidence=ClosureEvidence(simulated_routing_verified=verified_service(con, work),
                                         work_order_completed=bool(work and work['state']=='COMPLETED'),
                                         officer_completion_verified=bool(work and work['officer_verified']),
                                         citizen_confirmed_fixed=True,
                                         has_unresolved_dispute=has_unresolved_citizen_report(con, gid))
                if work and evidence.work_order_completed and (evidence.officer_completion_verified or evidence.simulated_routing_verified) and not evidence.has_unresolved_dispute:
                    con.execute("INSERT OR IGNORE INTO prooflock_verdict_v1 VALUES(?,?)", (work["work_order_id"], timestamp()))
                if (
                    row['protected_disclosure_review']
                    and not row['sensitive']
                    and not row['identity_hiding']
                ):
                    decision = Decision(
                        False,
                        'PROTECTED_DISCLOSURE_REVIEW',
                        'Protected disclosure requires restricted human review.',
                        True,
                        bool(row['identity_hiding']),
                    )
                else:
                    decision=evaluate_auto_close(
                        policy_from(row),
                        evidence,
                        row['category_confidence'],
                        citizen_category_confirmed=bool(row['confirmed_at']),
                    )
                if decision.allowed:
                    con.execute('UPDATE grievances SET status=?,closed_at=? WHERE grievance_id=?',('CLOSED',timestamp(),gid))
                    log(con,gid,'POLICY_ENGINE','AUTO_CLOSE',decision.rule,decision.reason)
                    persist_citizen_notification(con, gid, 'resolution-citizen-confirmed')
                    return {'status':'CLOSED','auto_closed':True,'policy_rule':decision.rule}
                status='HUMAN_REVIEW' if decision.human_review else row['status']
                con.execute('UPDATE grievances SET status=? WHERE grievance_id=?',(status,gid))
                log(con,gid,'POLICY_ENGINE','AUTO_CLOSE_DENIED',decision.rule,decision.reason)
                if decision.human_review:
                    persist_citizen_notification(con, gid, 'resolution-human-review-required')
                return {'status':status,'auto_closed':False,'policy_rule':decision.rule,'reason':decision.reason}

    @app.post('/api/officer/grievances/{gid}/approve-verified-resolution')
    def approve_verified_resolution(gid: str, body: ProtectedClosureBody, actor: Actor = Depends(get_actor)):
        validate_gid(gid)
        if len(body.reason.strip()) < 10:
            raise HTTPException(422, "A meaningful review reason is required")
        with connect(path, isolation_level=None) as con, atomic_transaction(con):
            row = authorize_case_action(con, actor, gid, "review")
            if not (
                row["sensitive"] or row["identity_hiding"]
                or row["protected_disclosure_review"]
            ):
                raise HTTPException(409, "Protected-review closure requires a protected grievance")
            work = con.execute("""SELECT w.work_order_id,w.state,w.officer_verified,v.verified_at
                FROM work_orders w LEFT JOIN prooflock_verdict_v1 v USING(work_order_id)
                WHERE w.grievance_id=? ORDER BY w.created_at DESC,w.rowid DESC LIMIT 1""",(gid,)).fetchone()
            if (not work or work["work_order_id"] != body.work_order_id or work["state"] != "COMPLETED"
                    or not work["officer_verified"] or not work["verified_at"] or has_unresolved_citizen_report(con, gid)):
                raise HTTPException(409, "Current completed work and citizen verification required")
            if row["status"] == "CLOSED":
                return {"status": "CLOSED", "auto_closed": False, "idempotent": True}
            if row["status"] != "HUMAN_REVIEW":
                raise HTTPException(409, "Human review is required")
            con.execute("UPDATE grievances SET status='CLOSED',closed_at=? WHERE grievance_id=?", (timestamp(),gid))
            log(con,gid,f'USER:{actor.user_id}',"HUMAN_APPROVED_CLOSURE","VERIFIED_PROTECTED_RESOLUTION",body.reason.strip())
            persist_citizen_notification(con, gid, "human-approved-resolution")
            return {"status": "CLOSED", "auto_closed": False, "idempotent": False}

    @app.get('/api/officer/queue')
    def officer_queue(
        actor: Actor = Depends(get_actor),
        search: str | None = Query(default=None, max_length=120),
        status: str | None = Query(default=None, max_length=32),
        category_id: str | None = Query(default=None, max_length=32),
        department_id: str | None = Query(default=None, max_length=64),
        overdue: bool | None = Query(default=None),
        page: int = Query(default=1, ge=1),
        limit: int = Query(default=25, ge=1, le=100),
    ):
        require_roles(actor, 'officer', 'regional_admin', 'auditor')
        valid_statuses = {
            'DRAFT', 'HUMAN_REVIEW', 'ASSIGNED', 'AWAITING_CITIZEN',
            'PARTIALLY_RESOLVED', 'REOPENED', 'CLOSED',
        }
        if status and status not in valid_statuses:
            raise HTTPException(422, 'Unsupported grievance status filter')
        with connect(path) as con:
            visible_by_id = {
                row['grievance_id']: row
                for row in visible_case_rows(con, actor, 'read')
            }
            review_visible = visible_case_rows(con, actor, 'review.read')
            review_ids = {row['grievance_id'] for row in review_visible}
            visible_by_id.update(
                (row['grievance_id'], row) for row in review_visible
            )
            visible = list(visible_by_id.values())
            if status:
                visible = [row for row in visible if row['status'] == status]
            if category_id:
                visible = [
                    row for row in visible
                    if (row['effective_category_id'] or row['category_id']) == category_id
                ]
            if department_id:
                visible = [row for row in visible if row['department_id'] == department_id]
            if overdue is not None:
                current = now()
                visible = [
                    row for row in visible
                    if (
                        bool(row['due_at'])
                        and datetime.fromisoformat(row['due_at'].replace('Z', '+00:00')) < current
                        and row['status'] not in {'DRAFT', 'CLOSED'}
                    ) == overdue
                ]
            if search:
                needle = search.casefold().strip()
                visible = [
                    row for row in visible
                    if needle in str(row['grievance_id']).casefold()
                    or needle in str(row['category_id']).casefold()
                    or needle in str(
                        row['effective_category_id'] or row['category_id']
                    ).casefold()
                    or (not (
                            row['sensitive'] or row['identity_hiding']
                            or row['protected_disclosure_review']
                        )
                        and needle in str(row['broad_location']).casefold())
                    or needle in str(row['status']).casefold()
                    or (
                        not row['sensitive'] and not row['identity_hiding']
                        and not row['protected_disclosure_review']
                        and needle in str(row['description_redacted']).casefold()
                    )
                ]
            visible.sort(key=lambda row: row['created_at'] or '', reverse=True)
            total = len(visible)
            visible = visible[(page - 1) * limit:page * limit]
            cases = [
                {
                    'grievance_id': row['grievance_id'],
                    'description_redacted': (
                        (
                            '[IDENTITY-PROTECTED]' if row['identity_hiding']
                            else '[PROTECTED]' if row['protected_disclosure_review']
                            else row['description_redacted']
                        )
                        if row['grievance_id'] in review_ids else
                        '[PROTECTED]' if row['sensitive'] or row['identity_hiding'] or row['protected_disclosure_review'] else
                        row['description_redacted']
                    ),
                    'category_id': row['category_id'],
                    'effective_category_id': (
                        row['effective_category_id'] or row['category_id']
                    ),
                    'broad_location': (
                        row['broad_location']
                        if not (
                            row['sensitive'] or row['identity_hiding']
                            or row['protected_disclosure_review']
                        )
                        else '[IDENTITY-PROTECTED]'
                        if row['identity_hiding']
                        else '[PROTECTED]'
                    ),
                    'status': row['status'],
                    'department_id': row['department_id'],
                    'created_at': row['created_at'],
                    'due_at': row['due_at'],
                    'sensitive': row['sensitive'],
                    'identity_hiding': row['identity_hiding'],
                    'protected_disclosure_review': row['protected_disclosure_review'],
                }
                for row in visible
            ]
            ids = [row['grievance_id'] for row in visible]
            if ids:
                placeholders = ','.join('?' for _ in ids)
                orders = [dict(row) for row in con.execute(
                    f'''SELECT work_order_id, grievance_id, department_id, state,
                               assigned_to_user_id, completion_note, officer_verified, completed_at, created_at
                        FROM work_orders WHERE grievance_id IN ({placeholders})
                        ORDER BY created_at DESC''',
                    ids,
                )]
                for order in orders:
                    assignee = order.pop('assigned_to_user_id')
                    if actor.role in ('officer', 'regional_admin'):
                        order['is_assigned'] = assignee is not None
                        order['is_assigned_to_me'] = assignee == actor.user_id
                    case = visible_by_id[order['grievance_id']]
                    if (
                        case['sensitive'] or case['identity_hiding']
                        or case['protected_disclosure_review']
                    ):
                        order.pop('completion_note', None)
            else:
                orders = []
            return {
                'cases': cases,
                'work_orders': orders,
                'pagination': {'page': page, 'limit': limit, 'total': total},
                'filters': {
                    'search': search,
                    'status': status,
                    'category_id': category_id,
                    'department_id': department_id,
                    'overdue': overdue,
                },
            }

    @app.post('/api/officer/work-orders/{order_id}/complete')
    def complete_work(
        order_id: str,
        body: CompletionBody,
        actor: Actor = Depends(get_actor),
    ):
        validate_order_id(order_id)
        with connect(path, isolation_level=None) as con:
            with atomic_transaction(con):
                work = con.execute(
                    'SELECT grievance_id, assigned_to_user_id FROM work_orders WHERE work_order_id=?',
                    (order_id,),
                ).fetchone()
                if not work:
                    raise HTTPException(404, 'Work order not found')
                if (
                    actor.role == 'officer'
                    and work['assigned_to_user_id'] is not None
                    and work['assigned_to_user_id'] != actor.user_id
                ):
                    raise HTTPException(403, 'Work order is assigned to another officer')
                authorize_case_action(
                    con, actor, work['grievance_id'], 'work_order.complete'
                )
                return complete_work_order_record(
                    con, order_id, f'USER:{actor.user_id}', 'OFFICER_COMPLETION',
                    body.completion_note
                )

    @app.post('/api/officer/grievances/{gid}/review')
    def officer_review_decision(
        gid: str,
        body: ReviewDecisionBody,
        actor: Actor = Depends(get_actor),
    ):
        """Authorized human-review transition (B5). Sensitive cases remain human-only and never auto-closed."""
        validate_gid(gid)
        with connect(path, isolation_level=None) as con:
            with atomic_transaction(con):
                row = authorize_case_action(con, actor, gid, 'review')
                if row['status'] == 'CLOSED':
                    raise HTTPException(409, 'Closed grievances cannot be reviewed')
                if row['status'] == 'DRAFT':
                    raise HTTPException(409, 'Confirm grievance before officer review')

                # Idempotent: if already assigned and has work order for approve
                existing_wo = con.execute(
                    'SELECT work_order_id, state FROM work_orders WHERE grievance_id=? ORDER BY created_at DESC LIMIT 1',
                    (gid,)
                ).fetchone()

                if body.decision == 'approve':
                    if row['status'] not in (
                        'HUMAN_REVIEW', 'ASSIGNED', 'REOPENED',
                        'AWAITING_CITIZEN', 'PARTIALLY_RESOLVED',
                    ):
                        raise HTTPException(409, f"Cannot approve review from status {row['status']}")
                    if row['status'] == 'REOPENED' and has_open_dispute(con, gid):
                        cleared_at = timestamp()
                        con.execute(
                            "INSERT INTO audit_events VALUES (?,?,?,?,?,?,?)",
                            (str(uuid.uuid4()), gid, f'USER:{actor.user_id}', 'CLEAR_DISPUTE',
                             'HUMAN_DISPUTE_CLEARANCE', 'Human-authorized dispute clearance', cleared_at),
                        )
                        con.execute(
                            "INSERT INTO dispute_records(dispute_id,grievance_id,actor,action,note,evidence_json,created_at)"
                            " VALUES(?,?,?,?,?,?,?)",
                            (str(uuid.uuid4()), gid, f'USER:{actor.user_id}', 'CLEAR_DISPUTE',
                             'Human-authorized dispute clearance', '{}', cleared_at),
                        )
                    # Create the routing order, or a fresh corrective order after
                    # a citizen dispute was cleared. Prior evidence is preserved.
                    existing_wo, corrective = ensure_review_work_order(
                        con, gid, row['responsible_department_id'],
                        corrective_required=(
                            row['status'] in ('REOPENED', 'PARTIALLY_RESOLVED')
                            or has_unresolved_citizen_report(con, gid)
                        ),
                    )
                    # Transition to ASSIGNED if in HUMAN_REVIEW or REOPENED
                    new_status = row['status']
                    if row['status'] in ('HUMAN_REVIEW', 'REOPENED'):
                        con.execute('UPDATE grievances SET status=? WHERE grievance_id=?', ('ASSIGNED', gid))
                        new_status = 'ASSIGNED'
                    elif row['status'] == 'PARTIALLY_RESOLVED':
                        con.execute('UPDATE grievances SET status=? WHERE grievance_id=?', ('ASSIGNED', gid))
                        new_status = 'ASSIGNED'
                    if corrective and existing_wo:
                        log(con, gid, f'USER:{actor.user_id}', 'CORRECTIVE_WORK_ORDER', 'DISPUTE_RECOVERY',
                            f"Corrective work order {existing_wo['work_order_id']} created after citizen dispute clearance.")
                    log(con, gid, f'USER:{actor.user_id}', 'REVIEW_APPROVED', 'HUMAN_REVIEW_APPROVED',
                        f"Reviewer approved: {body.reason}")
                    persist_citizen_notification(
                        con,
                        gid,
                        f"review-approved:{existing_wo['work_order_id'] if existing_wo else gid}",
                    )
                    return {
                        'grievance_id': gid,
                        'status': new_status,
                        'decision': 'approve',
                        'reviewer': actor.username,
                        'work_order_id': existing_wo['work_order_id'] if existing_wo else None,
                        'corrective_work_order': corrective,
                        'human_review_preserved': bool(
                            row['sensitive'] or row['identity_hiding']
                            or row['protected_disclosure_review']
                        ),
                        'auto_close_allowed': False if (
                            row['sensitive'] or row['identity_hiding']
                            or row['protected_disclosure_review']
                        ) else bool(row['auto_resolution_allowed']),
                    }

                if body.decision in ('reject', 'escalate'):
                    # Keep in HUMAN_REVIEW but record decision
                    if row['status'] != 'HUMAN_REVIEW':
                        # allow recording but don't force invalid transition
                        pass
                    action = 'REVIEW_REJECTED' if body.decision == 'reject' else 'REVIEW_ESCALATED'
                    rule = 'HUMAN_REVIEW_REJECTED' if body.decision == 'reject' else 'HUMAN_REVIEW_ESCALATED'
                    log(con, gid, f'USER:{actor.user_id}', action, rule, body.reason)
                    return {
                        'grievance_id': gid,
                        'status': row['status'],
                        'decision': body.decision,
                        'reviewer': actor.username,
                        'work_order_id': existing_wo['work_order_id'] if existing_wo else None,
                    }
                raise HTTPException(422, 'Unsupported review decision')

    @app.get('/api/officer/grievances/{gid}/review')
    def protected_review_context(
        gid: str,
        response: Response,
        actor: Actor = Depends(get_actor),
    ):
        validate_gid(gid)
        with connect(path) as con:
            row = authorize_case_action(con, actor, gid, 'review.read')
            if not (
                row['sensitive'] or row['identity_hiding']
                or row['protected_disclosure_review']
            ):
                raise HTTPException(404, 'Protected review case not found')
            work_orders = [
                dict(item)
                for item in con.execute(
                    """SELECT work_order_id, state, created_at, completed_at
                       FROM work_orders WHERE grievance_id=?
                       ORDER BY created_at, rowid""",
                    (gid,),
                )
            ]
            dispute_open = has_unresolved_citizen_report(con, gid)
        _set_private_response(response)
        return {
            'grievance_id': gid,
            'status': row['status'],
            'category_id': row['category_id'],
            'description_redacted': (
                '[IDENTITY-PROTECTED]' if row['identity_hiding']
                else '[PROTECTED]' if row['protected_disclosure_review']
                else row['description_redacted']
            ),
            'district_code': row['district_code'],
            'identity_hidden': bool(row['identity_hiding']),
            'sensitive': bool(row['sensitive']),
            'auto_close_allowed': False,
            'open_dispute': dispute_open,
            'work_orders': work_orders,
        }

    @app.get('/api/officer/audit')
    def officer_audit(actor: Actor = Depends(get_actor)):
        require_roles(actor, 'officer', 'regional_admin', 'auditor')
        with connect(path) as con:
            cases = {
                row['grievance_id']: row
                for row in visible_case_rows(con, actor, 'audit.read')
            }
            ids = set(cases)
            if not ids:
                return []
            placeholders = ','.join('?' for _ in ids)
            events = [dict(row) for row in con.execute(
                f'''SELECT * FROM audit_events WHERE grievance_id IN ({placeholders})
                    ORDER BY created_at DESC LIMIT 200''',
                sorted(ids),
            )]
        for event in events:
            case = cases[event['grievance_id']]
            if (
                case['sensitive'] or case['identity_hiding']
                or case['protected_disclosure_review']
            ):
                event['actor'] = '[REDACTED_PROTECTED_AUDIT_ACTOR]'
                event['reason'] = '[REDACTED_PROTECTED_AUDIT_REASON]'
        return events

    @app.get('/api/officer/insights')
    def officer_insights(
        actor: Actor = Depends(get_actor),
        simulate_days_ahead: int = Query(default=0, ge=0, le=15),
    ):
        # Candidate groups and SLA watch, with an explicit virtual clock for demo.
        require_roles(actor, 'officer', 'regional_admin', 'auditor')
        with connect(path) as con:
            visible = visible_case_rows(con, actor, 'insights.read')
        cases = [
            {
                **{
                    key: row[key]
                    for key in (
                        'grievance_id', 'category_id', 'broad_location', 'department_id', 'status',
                        'created_at', 'due_at', 'sensitive', 'identity_hiding',
                            'description_redacted', 'protected_disclosure_review',
                    )
                },
                'geographic_scope': {
                    key: str(row[key])
                    for key in (
                        'region_code', 'district_code', 'subdistrict_code', 'locality_code'
                    )
                    if row[key] is not None
                },
            }
            for row in visible
            if not row['sensitive'] and not row['identity_hiding']
            and not row['protected_disclosure_review']
        ]
        cases = _enrich_sla_cases(cases)
        clock=now()+timedelta(days=simulate_days_ahead)
        incident_result = incident_analysis(cases)
        sla_alerts = sla_watch(cases, as_of=clock)
        trace('incident_analysis', {
            'component': 'incident',
            'scenario': 'review_only_candidates',
            'candidate_count': len(incident_result['candidates']),
            'retrieval_status': incident_result.get('analysis_mode'),
            'mode': incident_result.get('analysis_mode'),
            'fallback_used': incident_result.get('semantic_available') is False,
        })
        trace('sla_insights', {
            'component': 'sla_rescue',
            'scenario': 'read_only_insights',
            'scan_count': len(cases),
            'alert_count': len(sla_alerts),
            'mode': 'deterministic_uncalibrated_heuristic',
        })
        return {
            'incident_candidates': incident_result['candidates'],
            'incident_analysis': {
                key: value for key, value in incident_result.items() if key != 'candidates'
            },
            'sla_alerts': sla_alerts,
            'analysis_mode': 'DETERMINISTIC_BASELINE_NOT_PREDICTIVE_AI',
            'simulated_clock': simulate_days_ahead > 0,
            'simulated_days_ahead': simulate_days_ahead,
        }

    @app.post('/api/officer/sla/scan')
    def officer_sla_scan(
        actor: Actor = Depends(get_actor),
        simulate_days_ahead: int = Query(default=0, ge=0, le=15),
    ):
        """Persist deterministic pre-breach SLA escalations.

        The scan is idempotent per (grievance, channel, alert_key): repeated
        scans return the existing notification instead of duplicating it.
        This is a historical-baseline indicator, not a trained prediction.
        """
        require_roles(actor, 'regional_admin')
        with connect(path) as con:
            allowed_ids = {
                row['grievance_id']
                for row in visible_case_rows(con, actor, 'sla.scan')
                if not row['sensitive'] and not row['identity_hiding']
            }
        return _run_sla_scan(simulate_days_ahead, allowed_ids)

    @app.post('/api/agent/run')
    def agent_run(
        request: Request,
        actor: Actor | None = Depends(get_optional_actor),
        action: str = Body(...),
        payload: dict = Body({}),
        citizen_token: str | None = Body(None),
    ):
        """Safe agent execution backend integration.

        Validates caller, action, and parameters before performing any
        backend operations. All actions go through policy checks and
        audit logging. No action bypasses authorization or directly
        modifies restricted records.

        Supported actions (extend as needed):
          - 'confirm_complaint': Confirm a grievance (citizen token required)
          - 'submit_feedback': Submit feedback on a confirmed grievance
          - 'complete_work_order': Mark a work order as completed (admin only)
          - 'get_case_status': Retrieve case status and audit info

        Returns consistent success/error responses.
        """
        known_actions = {
            'confirm_complaint',
            'submit_feedback',
            'complete_work_order',
            'get_case_status',
            'clear_dispute',
            'approve_review',
        }
        request.state.observability_tool = action if action in known_actions else 'unknown'
        if actor is None and not (payload.get('citizen_token') or citizen_token):
            raise HTTPException(401, 'Authentication or authorized legacy tracking credentials required')

        # Action dispatch with policy checks
        if action == 'confirm_complaint':
            gid = payload.get('grievance_id')
            token = payload.get('citizen_token') or citizen_token
            if not gid or not token:
                raise HTTPException(422,'grievance_id and citizen_token required')
            result = confirm_record(
                gid,
                TokenBody(citizen_token=token),
                actor,
            )
            return {**result, 'agent_approved': True}

        elif action == 'submit_feedback':
            gid = payload.get('grievance_id')
            token = payload.get('citizen_token') or citizen_token
            if not gid:
                raise HTTPException(422, 'grievance_id required')
            try:
                verdict = FeedbackBody.model_validate({
                    **{key: payload[key] for key in FeedbackBody.model_fields if key in payload},
                    'citizen_token': token,
                })
            except ValueError:
                raise HTTPException(422, 'Invalid feedback fields')
            return feedback(gid, verdict, actor)

        elif action == 'complete_work_order':
            oid = payload.get('order_id')
            note = (payload.get('completion_note') or '').strip()
            if not oid:
                raise HTTPException(422, 'order_id required')
            if len(note) < 15:
                raise HTTPException(422, 'completion_note must be at least 15 characters')
            validate_order_id(oid)
            if actor is None:
                raise HTTPException(401, 'Authentication required')
            with connect(app.state.db_path, isolation_level=None) as con:
                with atomic_transaction(con):
                    work = con.execute(
                        'SELECT grievance_id, assigned_to_user_id FROM work_orders WHERE work_order_id=?',
                        (oid,),
                    ).fetchone()
                    if not work:
                        raise HTTPException(404, 'Work order not found')
                    if (
                        actor.role == 'officer'
                        and work['assigned_to_user_id'] is not None
                        and work['assigned_to_user_id'] != actor.user_id
                    ):
                        raise HTTPException(403, 'Work order is assigned to another officer')
                    authorize_case_action(
                        con, actor, work['grievance_id'], 'work_order.complete'
                    )
                    return complete_work_order_record(
                        con, oid, f'USER:{actor.user_id}', 'AGENT_COMPLETED', note
                    )

        elif action == 'get_case_status':
            gid = payload.get('grievance_id')
            if not gid:
                raise HTTPException(422,'grievance_id required')
            validate_gid(gid)
            if actor is None:
                raise HTTPException(401, 'Authentication required')
            with connect(app.state.db_path) as con:
                row = authorize_case_action(con, actor, gid, 'case_memory.read')
                if (
                    row['sensitive'] or row['identity_hiding']
                    or row['protected_disclosure_review']
                ):
                    raise HTTPException(403,'Protected case: do not expose through general case-memory endpoint')
            retrieval = retrieval_search(
                row['description_redacted'],
                k=5,
                data_dir=source,
                category_id=row['category_id'],
                allowed_locations=[row['broad_location']] if row['broad_location'] else [],
            )
            return {
                'grievance_id': gid,
                'retrieval_mode': (
                    'SEMANTIC_RAG' if retrieval['is_semantic_rag']
                    else 'LEXICAL_BASELINE_NOT_VECTOR_RAG'
                ),
                'retrieval_status': retrieval['retrieval_status'],
                'ranking_method': retrieval['ranking_method'],
                'fallback_reason': retrieval['fallback_reason'],
                'supporting_cases': [
                    {
                        key: item.get(key)
                        for key in (
                            'historical_grievance_id', 'category_id', 'score', 'rrf_score',
                            'dense_score', 'bm25_score', 'past_status', 'basis',
                            'retrieval_explanation',
                        )
                    }
                    for item in retrieval['results']
                ],
            }

        elif action == 'clear_dispute':
            gid = payload.get('grievance_id')
            if not gid:
                raise HTTPException(422, 'grievance_id required')
            validate_gid(gid)
            if actor is None:
                raise HTTPException(401, 'Authentication required')
            with connect(app.state.db_path, isolation_level=None) as con:
                with atomic_transaction(con):
                    authorize_case_action(con, actor, gid, 'dispute.clear')
                    events = con.execute(
                        'SELECT action, created_at FROM audit_events WHERE grievance_id=? ORDER BY created_at',
                        (gid,)
                    ).fetchall()
                    open_dispute = False
                    for ev in events:
                        if ev['action'] == 'DISPUTE':
                            cleared = any(
                                e['action'] in ('CLEAR_DISPUTE', 'AUTO_CLOSE') and e['created_at'] > ev['created_at']
                                for e in events
                            )
                            if not cleared:
                                open_dispute = True
                    if not open_dispute:
                        had_dispute = any(e['action'] == 'DISPUTE' for e in events)
                        if not had_dispute:
                            raise HTTPException(404, 'No open dispute found for this grievance')
                        raise HTTPException(409, 'Dispute already cleared')
                    dispute_id = 'DSP-' + uuid.uuid4().hex[:12].upper()
                    cleared_at = timestamp()
                    con.execute(
                        'INSERT INTO audit_events (event_id, grievance_id, actor, action, rule_code, reason, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
                        (str(uuid.uuid4()), gid, f'USER:{actor.user_id}', 'CLEAR_DISPUTE', 'HUMAN_DISPUTE_CLEARANCE', 'Human-authorized dispute clearance', cleared_at)
                    )
                    con.execute(
                        'INSERT INTO dispute_records (dispute_id, grievance_id, actor, action, note, evidence_json, created_at) VALUES (?,?,?,?,?,?,?)',
                        (dispute_id, gid, f'USER:{actor.user_id}', 'CLEAR_DISPUTE', 'Human-authorized dispute clearance', '{}', cleared_at)
                    )
            return {'grievance_id': gid, 'dispute_cleared': True, 'cleared_at': cleared_at, 'dispute_id': dispute_id, 'status_preserved': True, 'message': 'Dispute cleared; grievance remains for authorized review/resolution'}

        elif action == 'approve_review':
            gid = payload.get('grievance_id')
            reason = payload.get('reason', 'Agent-approved review')
            if not gid:
                raise HTTPException(422, 'grievance_id required')
            validate_gid(gid)
            if actor is None:
                raise HTTPException(401, 'Authentication required')
            with connect(app.state.db_path, isolation_level=None) as con:
                with atomic_transaction(con):
                    row = authorize_case_action(con, actor, gid, 'review')
                    if row['status'] in ('CLOSED', 'DRAFT'):
                        raise HTTPException(409, f"Cannot approve review from status {row['status']}")
                    if row['status'] == 'REOPENED' and has_open_dispute(con, gid):
                        cleared_at = timestamp()
                        con.execute(
                            "INSERT INTO audit_events VALUES (?,?,?,?,?,?,?)",
                            (str(uuid.uuid4()), gid, f'USER:{actor.user_id}', 'CLEAR_DISPUTE',
                             'HUMAN_DISPUTE_CLEARANCE', 'Human-authorized dispute clearance', cleared_at),
                        )
                        con.execute(
                            "INSERT INTO dispute_records(dispute_id,grievance_id,actor,action,note,evidence_json,created_at)"
                            " VALUES(?,?,?,?,?,?,?)",
                            (str(uuid.uuid4()), gid, f'USER:{actor.user_id}', 'CLEAR_DISPUTE',
                             'Human-authorized dispute clearance', '{}', cleared_at),
                        )
                    existing_wo, corrective = ensure_review_work_order(
                        con, gid, row['responsible_department_id'],
                        corrective_required=row['status'] == 'REOPENED',
                    )
                    new_status = row['status']
                    if row['status'] in ('HUMAN_REVIEW', 'REOPENED'):
                        con.execute('UPDATE grievances SET status=? WHERE grievance_id=?', ('ASSIGNED', gid))
                        new_status = 'ASSIGNED'
                    if corrective and existing_wo:
                        log(con, gid, f'USER:{actor.user_id}', 'CORRECTIVE_WORK_ORDER', 'DISPUTE_RECOVERY',
                            f"Corrective work order {existing_wo['work_order_id']} created after citizen dispute clearance.")
                    log(con, gid, f'USER:{actor.user_id}', 'REVIEW_APPROVED', 'HUMAN_REVIEW_APPROVED', reason)
                    return {'grievance_id': gid, 'status': new_status, 'decision': 'approve', 'reviewer': actor.username,
                            'work_order_id': existing_wo['work_order_id'] if existing_wo else None,
                            'corrective_work_order': corrective}

        else:
            raise HTTPException(400,f'Unknown agent action: {action}')

    @app.post('/api/agent/graph/run')
    def agent_graph_run(
        actor: Actor = Depends(get_actor),
        description: str = Body(..., min_length=1, max_length=4000),
        language: str = Body('en'),
        broad_location: str = Body('Nanded', max_length=120),
        clarification_response: str = Body(''),
        confirmation_event: dict | None = Body(None),
        thread_id: str | None = Body(None, max_length=128),
    ):
        """Run the real LangGraph complaint workflow for authenticated staff."""
        require_roles(actor, 'officer', 'regional_admin')
        from .agents.langgraph_orchestration import (
            WorkflowAccessDenied,
            WorkflowConflict,
            WorkflowNotFound,
            run_graph as run_complaint_graph,
        )
        event = confirmation_event if isinstance(confirmation_event, dict) else None
        if event and event.get('confirmed') is True:
            raise HTTPException(403, 'Citizen confirmation requires the token-verified grievance confirm endpoint')
        try:
            result = run_complaint_graph(
                description=description,
                language=language or 'en',
                broad_location=broad_location or 'Nanded',
                clarification_response=clarification_response or '',
                confirmation_event=event,
                thread_id=thread_id,
                actor_user_id=actor.user_id,
                db_path=path,
            )
        except WorkflowAccessDenied as exc:
            raise HTTPException(403, str(exc)) from exc
        except WorkflowNotFound as exc:
            raise HTTPException(404, str(exc)) from exc
        except WorkflowConflict as exc:
            raise HTTPException(409, str(exc)) from exc
        return {
            'status': 'OK',
            'real_call': bool((result.get('final_state') or {}).get('action_result', {}).get('real_call', False)),
            'thread_id': result.get('thread_id'),
            'trace_id': result.get('trace_id'),
            'trace_saved': result.get('trace_saved', False),
            'resumed': result.get('resumed', False),
            'restored': result.get('restored', False),
            'awaiting_confirmation': result.get('awaiting_confirmation', False),
            'needs_clarification': result.get('needs_clarification', False),
            'confirmation_rejected': result.get('confirmation_rejected', False),
            'confirmation_reason': result.get('confirmation_reason'),
            'final_state': result.get('final_state', {}),
            'audit_trace': result.get('audit_trace', []),
        }

    @app.get('/api/officer/case-memory/{gid}')
    def officer_case_memory(gid: str, actor: Actor = Depends(get_actor)):
        # Privacy-filtered case memory: semantic retrieval when available, lexical fallback.
        validate_gid(gid)
        data_dir = source
        with connect(app.state.db_path) as con:
            grievance = case_for_authorization(con, gid)
            if not grievance:
                raise HTTPException(404,'Case not found')
            require_case_access(actor, grievance, 'case_memory.read')
            if grievance['sensitive'] or grievance['identity_hiding'] or grievance['protected_disclosure_review']:
                raise HTTPException(403,'Protected case: do not expose through general case-memory endpoint')
            # Protected IDs for defensive result filtering (never expose protected records).
            protected_ids = {
                r['grievance_id'] for r in con.execute(
                    'SELECT grievance_id FROM history_cases WHERE sensitive=1 OR identity_hiding=1'
                ).fetchall()
            }

        query_text = (grievance['description_redacted'] or '').strip()
        search_result = retrieval_search(
            query_text,
            k=5,
            data_dir=data_dir,
            category_id=grievance['category_id'],
            allowed_locations=[grievance['broad_location']] if grievance['broad_location'] else [],
        )

        # Defensive: exclude any protected/sensitive records from result exposure.
        raw_results = [r for r in (search_result.get('results') or []) if r.get('historical_grievance_id') not in protected_ids]

        # Backward-compatible supporting_cases shape (no raw complaint text).
        supporting_cases = []
        for r in raw_results:
            supporting_cases.append({
                'historical_grievance_id': r.get('historical_grievance_id'),
                'category_id': r.get('category_id'),
                'score': r.get('score'),
                'rrf_score': r.get('rrf_score'),
                'dense_score': r.get('dense_score'),
                'bm25_score': r.get('bm25_score'),
                'past_status': r.get('past_status', ''),
                'resolution_signals': r.get('resolution_signals', []),
                'basis': r.get('basis', ''),
                'retrieval_explanation': r.get('retrieval_explanation'),
            })

        mode = search_result.get('mode', 'lexical_fallback')
        is_semantic = bool(search_result.get('is_semantic_rag'))
        retrieval_mode = 'SEMANTIC_RAG' if is_semantic else 'LEXICAL_BASELINE_NOT_VECTOR_RAG'
        return {
            'grievance_id': gid,
            'retrieval_mode': retrieval_mode,
            'mode': mode,
            'is_semantic_rag': is_semantic,
            'ranking_method': search_result.get('ranking_method'),
            'retrieval_status': search_result.get('retrieval_status'),
            'model': search_result.get('model'),
            'threshold': search_result.get('threshold'),
            'fallback_reason': search_result.get('fallback_reason'),
            'stats': search_result.get('stats', {}),
            'supporting_cases': supporting_cases,
        }

    # ---------------------------------------------------------------------------
    # Incident-group management (expansion tables from schema.sql).
    # ---------------------------------------------------------------------------

    @app.post('/api/incident-groups', status_code=201)
    def create_incident_group(
        actor: Actor = Depends(get_actor),
        incident_id: str = Body(...),
        rationale: str = Body(...),
    ):
        """Create a new incident group for grouping related complaints."""
        require_roles(actor, 'officer', 'regional_admin')
        if not incident_id or not rationale:
            raise HTTPException(422,'incident_id and rationale required')
        with connect(app.state.db_path, isolation_level=None) as con:
            with atomic_transaction(con):
                existing = con.execute(
                    'SELECT incident_id FROM incident_groups WHERE incident_id=?', (incident_id,)
                ).fetchone()
                if existing:
                    raise HTTPException(409,'Incident group already exists')
                con.execute(
                    'INSERT INTO incident_groups (incident_id, status, rationale, created_at)'
                    ' VALUES (?, ?, ?, ?)',
                    (incident_id, 'OPEN', rationale, timestamp())
                )
                con.execute(
                    """INSERT INTO incident_group_authorization(
                        incident_id, created_by_user_id
                    ) VALUES (?, ?)""",
                    (incident_id, actor.user_id),
                )
        return {
            'incident_id': incident_id,
            'status': 'OPEN',
            'rationale': rationale,
            'created_at': timestamp(),
        }

    @app.get('/api/incident-groups/{incident_id}')
    def get_incident_group(
        incident_id: str,
        actor: Actor = Depends(get_actor),
    ):
        """Retrieve an incident group and its member grievances."""
        require_roles(actor, 'officer', 'regional_admin', 'auditor')
        with connect(app.state.db_path) as con:
            require_group_access(con, actor, incident_id, mutate=False)
            group = con.execute(
                'SELECT incident_id, status, rationale, created_at FROM incident_groups WHERE incident_id=?',
                (incident_id,),
            ).fetchone()
            if not group:
                raise HTTPException(404,'Incident group not found')
            members = con.execute(
                '''SELECT g.grievance_id, g.description_redacted, g.status,
                          g.broad_location, c.category_id, c.sensitive, c.identity_hiding,
                          g.protected_disclosure_review
                   FROM grievances g
                    JOIN incident_members m ON g.grievance_id = m.grievance_id
                    JOIN categories c
                      ON c.category_id=COALESCE(g.effective_category_id,g.category_id)
                   WHERE m.incident_id = ?''',
                (incident_id,),
            ).fetchall()
            review_ids = {
                row['grievance_id']
                for row in visible_case_rows(con, actor, 'review.read')
            }
        return {
            'incident_id': group['incident_id'],
            'status': group['status'],
            'rationale': group['rationale'],
            'created_at': group['created_at'],
            'members': [
                {
                    **dict(member),
                    'description_redacted': (
                        '[IDENTITY-PROTECTED]' if member['identity_hiding']
                        else '[PROTECTED]'
                    ) if (
                        (
                            member['sensitive'] or member['identity_hiding']
                            or member['protected_disclosure_review']
                        )
                        and member['grievance_id'] not in review_ids
                    ) else member['description_redacted'],
                    'broad_location': (
                        member['broad_location']
                        if not (
                            member['sensitive'] or member['identity_hiding']
                            or member['protected_disclosure_review']
                        )
                        or member['grievance_id'] in review_ids
                        else '[IDENTITY-PROTECTED]'
                        if member['identity_hiding']
                        else '[PROTECTED]'
                    ),
                }
                for member in members
            ],
        }

    @app.post('/api/incident-members', status_code=201)
    def add_incident_member(
        actor: Actor = Depends(get_actor),
        incident_id: str = Body(...),
        grievance_id: str = Body(...),
    ):
        """Add a grievance to an incident group."""
        require_roles(actor, 'officer', 'regional_admin')
        validate_gid(grievance_id)
        with connect(app.state.db_path, isolation_level=None) as con:
            with atomic_transaction(con):
                # Verify incident group exists
                group = con.execute(
                    'SELECT incident_id FROM incident_groups WHERE incident_id=?', (incident_id,)
                ).fetchone()
                if not group:
                    raise HTTPException(404,'Incident group not found')
                require_group_access(con, actor, incident_id, mutate=True)
                grievance = authorize_case_action(
                    con, actor, grievance_id, 'incident.manage'
                )
                # Add member (composite PK: incident_id + grievance_id)
                if grievance['status'] == 'DRAFT':
                    raise HTTPException(409, 'Citizen confirmation required before incident grouping')
                con.execute(
                    'INSERT OR IGNORE INTO incident_members (incident_id, grievance_id)'
                    ' VALUES (?, ?)',
                    (incident_id, grievance_id)
                )
        return {
            'incident_id': incident_id,
            'grievance_id': grievance_id,
            'added': True,
        }

    @app.post('/api/incident-groups/approve', status_code=201)
    def approve_incident_candidate(
        body: IncidentApproveBody,
        actor: Actor = Depends(get_actor),
    ):
        """Authorized officer approval of a proposed incident group.

        Individual grievances are never merged or deleted: the group is a
        coordination layer, and every member keeps its own ID and workflow.
        """
        require_roles(actor, 'officer', 'regional_admin')
        grievance_ids = list(dict.fromkeys(body.grievance_ids))
        if len(grievance_ids) < 2:
            raise HTTPException(422, 'At least two distinct grievances are required')
        for gid in grievance_ids:
            validate_gid(gid)
        with connect(app.state.db_path, isolation_level=None) as con:
            with atomic_transaction(con):
                placeholders = ','.join('?' for _ in grievance_ids)
                rows = con.execute(
                    f'''SELECT g.*, c.sensitive, c.identity_hiding, c.auto_resolution_allowed,
                              c.responsible_department_id, a.owner_user_id, a.region_code,
                              a.district_code, a.subdistrict_code, a.locality_code
                       FROM grievances g JOIN categories c
                         ON c.category_id=COALESCE(g.effective_category_id,g.category_id)
                       LEFT JOIN grievance_authorization a ON a.grievance_id=g.grievance_id
                       WHERE g.grievance_id IN ({placeholders})''',
                    grievance_ids,
                ).fetchall()
                by_id = {r['grievance_id']: r for r in rows}
                missing = [gid for gid in grievance_ids if gid not in by_id]
                if missing:
                    raise HTTPException(404, f'Grievance not found: {missing[0]}')
                for gid in grievance_ids:
                    row = by_id[gid]
                    require_case_access(actor, row, 'incident.manage')
                    if (
                        row['sensitive'] or row['identity_hiding']
                        or row['protected_disclosure_review']
                    ):
                        raise HTTPException(403, f'Protected grievance cannot be placed in an incident group: {gid}')
                    if row['status'] == 'DRAFT':
                        raise HTTPException(409, f'Draft grievance cannot be placed in an incident group: {gid}')
                    if row['category_id'] != body.category_id:
                        raise HTTPException(422, 'All members must share the candidate category')
                    if str(row['broad_location']).strip().casefold() != body.broad_location.strip().casefold():
                        raise HTTPException(422, 'All members must share the candidate broad location')
                    first_scope = case_scope_from_row(by_id[grievance_ids[0]])
                    if case_scope_from_row(row) != first_scope:
                        raise HTTPException(422, 'All members must share the same validated incident location')
                incident_id = body.incident_id or ('INC-' + uuid.uuid4().hex[:12].upper())
                if con.execute('SELECT 1 FROM incident_groups WHERE incident_id=?', (incident_id,)).fetchone():
                    raise HTTPException(409, 'Incident group already exists')
                con.execute(
                    'INSERT INTO incident_groups (incident_id, status, rationale, created_at) VALUES (?,?,?,?)',
                    (incident_id, 'OPEN', body.rationale, timestamp()),
                )
                con.execute(
                    """INSERT INTO incident_group_authorization(
                        incident_id, created_by_user_id
                    ) VALUES (?, ?)""",
                    (incident_id, actor.user_id),
                )
                for gid in grievance_ids:
                    con.execute(
                        'INSERT INTO incident_members (incident_id, grievance_id) VALUES (?,?)',
                        (incident_id, gid),
                    )
                    log(con, gid, f'USER:{actor.user_id}', 'INCIDENT_MEMBER_ADDED', 'OFFICER_APPROVED_INCIDENT_GROUP',
                        f'Incident group approved: {incident_id}')
        return {
            'incident_id': incident_id,
            'status': 'OPEN',
            'rationale': body.rationale,
            'category_id': body.category_id,
            'broad_location': body.broad_location,
            'members': [{'grievance_id': gid, 'status': by_id[gid]['status']} for gid in grievance_ids],
            'merged': False,
            'individual_identities_preserved': True,
        }

    @app.delete('/api/incident-members/{incident_id}/{grievance_id}')
    def split_incident_member(
        incident_id: str,
        grievance_id: str,
        actor: Actor = Depends(get_actor),
    ):
        """Split one grievance out of an incident group without altering the grievance."""
        require_roles(actor, 'officer', 'regional_admin')
        validate_gid(grievance_id)
        with connect(app.state.db_path, isolation_level=None) as con:
            with atomic_transaction(con):
                group = con.execute(
                    'SELECT incident_id FROM incident_groups WHERE incident_id=?', (incident_id,)
                ).fetchone()
                if not group:
                    raise HTTPException(404, 'Incident group not found')
                require_group_access(con, actor, incident_id, mutate=True)
                removed = con.execute(
                    'DELETE FROM incident_members WHERE incident_id=? AND grievance_id=?',
                    (incident_id, grievance_id),
                ).rowcount
                if not removed:
                    raise HTTPException(404, 'Grievance is not a member of this incident group')
                remaining = con.execute(
                    'SELECT COUNT(*) AS n FROM incident_members WHERE incident_id=?', (incident_id,)
                ).fetchone()['n']
                log(con, grievance_id, f'USER:{actor.user_id}', 'INCIDENT_MEMBER_SPLIT', 'OFFICER_SPLIT_INCIDENT_GROUP',
                    f'Split from incident group: {incident_id}')
        return {
            'incident_id': incident_id,
            'grievance_id': grievance_id,
            'removed': True,
            'members_remaining': remaining,
            'grievance_preserved': True,
        }

    # ---------------------------------------------------------------------------
    # Notifications outbox (expansion tables from schema.sql).
    # ---------------------------------------------------------------------------

    @app.post('/api/notifications', status_code=201)
    def create_notification(
        actor: Actor = Depends(get_actor),
        grievance_id: str = Body(...),
        channel: str = Body(...),
        state: str = Body('pending'),
        event_key: str = Body(''),
    ):
        """Create a notification for a grievance with event-level idempotency.

        Same (grievance_id, channel, event_key) returns the existing row (200).
        Distinct event_keys allow legitimate subsequent notifications.
        """
        require_roles(actor, 'regional_admin')
        validate_gid(grievance_id)
        event_key = (event_key or '').strip() or f"legacy:{uuid.uuid4().hex}"
        notification_id = 'NOTIF-' + uuid.uuid4().hex[:8].upper()
        now_ts = timestamp()
        with connect(app.state.db_path, isolation_level=None) as con:
            with atomic_transaction(con):
                grievance = authorize_case_action(
                    con, actor, grievance_id, 'notification.create'
                )
                # Idempotent insert: same logical event returns existing
                if grievance['status'] == 'DRAFT':
                    raise HTTPException(409, 'Citizen confirmation required before notification')
                existing = con.execute(
                    'SELECT notification_id, grievance_id, channel, event_key, state, created_at FROM notifications WHERE grievance_id=? AND channel=? AND event_key=?',
                    (grievance_id, channel, event_key)
                ).fetchone()
                if existing:
                    from fastapi.responses import JSONResponse
                    return JSONResponse(status_code=200, content={
                        'notification_id': existing['notification_id'],
                        'grievance_id': existing['grievance_id'],
                        'channel': existing['channel'],
                        'event_key': existing['event_key'],
                        'state': existing['state'],
                        'created_at': existing['created_at'],
                        'deduplicated': True,
                    })
                con.execute(
                    'INSERT INTO notifications (notification_id, grievance_id, channel, event_key, state, created_at) VALUES (?, ?, ?, ?, ?, ?)',
                    (notification_id, grievance_id, channel, event_key, state, now_ts)
                )
        return {
            'notification_id': notification_id,
            'grievance_id': grievance_id,
            'channel': channel,
            'event_key': event_key,
            'state': state,
            'created_at': now_ts,
            'deduplicated': False,
        }

    @app.get('/api/notifications')
    def list_notifications(
        response: Response,
        actor: Actor = Depends(get_actor),
        channel: str | None = Query(None),
        state: str | None = Query(None),
    ):
        """List only notifications attached to the caller's authorized cases."""
        require_roles(actor, 'citizen', 'officer', 'regional_admin', 'auditor')
        with connect(app.state.db_path) as con:
            allowed_ids = {
                row['grievance_id']
                for row in visible_case_rows(con, actor, 'read')
            }
            if not allowed_ids:
                _set_private_response(response)
                return {'notifications': []}
            placeholders = ','.join('?' for _ in allowed_ids)
            query = (
                'SELECT notification_id, grievance_id, channel, event_key, state, created_at '
                f'FROM notifications WHERE grievance_id IN ({placeholders})'
            )
            params = sorted(allowed_ids)
            if actor.role == 'citizen':
                query += " AND channel='citizen_portal'"
            elif actor.role in ('officer', 'regional_admin'):
                query += " AND channel!='citizen_portal'"
            if channel:
                query += ' AND channel = ?'
                params.append(channel)
            if state:
                query += ' AND state = ?'
                params.append(state)
            query += ' ORDER BY created_at DESC'
            notifications = con.execute(query, params).fetchall()
        _set_private_response(response)
        return {
            'notifications': [dict(n) for n in notifications],
        }

    @app.get('/api/incident-members/{incident_id}')
    def list_incident_members(
        incident_id: str,
        actor: Actor = Depends(get_actor),
    ):
        """List all grievances in an incident group."""
        require_roles(actor, 'officer', 'regional_admin', 'auditor')
        with connect(app.state.db_path) as con:
            require_group_access(con, actor, incident_id, mutate=False)
            members = con.execute(
                '''SELECT g.grievance_id, g.description_redacted, g.status,
                          g.broad_location, g.created_at,
                          c.category_id, c.sensitive, c.identity_hiding,
                          g.protected_disclosure_review
                   FROM grievances g
                    JOIN incident_members m ON g.grievance_id = m.grievance_id
                    JOIN categories c
                      ON c.category_id=COALESCE(g.effective_category_id,g.category_id)
                   WHERE m.incident_id = ?''',
                (incident_id,),
            ).fetchall()
            review_ids = {
                row['grievance_id']
                for row in visible_case_rows(con, actor, 'review.read')
            }
        if not members:
            raise HTTPException(404,'No members found for incident group')
        return {
            'incident_id': incident_id,
            'members': [
                {
                    **dict(member),
                    'description_redacted': (
                        '[IDENTITY-PROTECTED]' if member['identity_hiding']
                        else '[PROTECTED]'
                    ) if (
                        (
                            member['sensitive'] or member['identity_hiding']
                            or member['protected_disclosure_review']
                        )
                        and member['grievance_id'] not in review_ids
                    ) else member['description_redacted'],
                    'broad_location': (
                        member['broad_location']
                        if not (
                            member['sensitive'] or member['identity_hiding']
                            or member['protected_disclosure_review']
                        )
                        or member['grievance_id'] in review_ids
                        else '[IDENTITY-PROTECTED]'
                        if member['identity_hiding']
                        else '[PROTECTED]'
                    ),
                }
                for member in members
            ],
        }

    return app

app=create_app()
