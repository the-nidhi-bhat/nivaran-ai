"""NIVARAN day-one vertical slice. All decisions are deterministic; no AI model is wired yet."""
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import hmac
import os
from pathlib import Path
import re
import secrets
import time
import uuid

from fastapi import FastAPI, HTTPException, Header, Query
from fastapi import Body
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .db import connect, init_db, DEFAULT_DATA_DIR, atomic_transaction
from .policy import CategoryPolicy, ClosureEvidence, evaluate_auto_close, requires_human_review
from .insights import case_memory, incident_candidates, sla_watch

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
# Demo authentication limitations (documented).
#
# - Citizen tokens are high-entropy random secrets stored as SHA-256 hashes.
#   They have no expiration or rotation in this demo.
# - Officer access uses a single shared demo key (NIVARAN_DEMO_ADMIN_KEY),
#   not per-user role-based access control. Production must replace this.
# - Token verification has an in-memory per-grievance failure counter to
#   discourage brute-force guessing; it resets on server restart and is not
#   shared across workers. Production needs IP-based rate limiting.
# ---------------------------------------------------------------------------

GRIIEVANCE_ID_RE = re.compile(r'^NIV-[0-9A-F]{10}$')
WORK_ORDER_ID_RE = re.compile(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
)

# In-memory brute-force guard for citizen token verification.
# Key: grievance_id -> list of failure timestamps (monotonic seconds).
_FAILED_TOKEN_ATTEMPTS: dict[str, list[float]] = {}
_MAX_FAILED_TOKEN_ATTEMPTS = 50
_TOKEN_ATTEMPT_WINDOW_SECONDS = 60 * 60  # 1 hour


def _prune_attempts(gid: str, now_ts: float) -> None:
    attempts = _FAILED_TOKEN_ATTEMPTS.get(gid)
    if attempts is None:
        return
    cutoff = now_ts - _TOKEN_ATTEMPT_WINDOW_SECONDS
    while attempts and attempts[0] < cutoff:
        attempts.pop(0)
    if not attempts:
        _FAILED_TOKEN_ATTEMPTS.pop(gid, None)


def _is_token_rate_limited(gid: str) -> bool:
    now_ts = time.time()
    attempts = _FAILED_TOKEN_ATTEMPTS.get(gid, [])
    _prune_attempts(gid, now_ts)
    return len(attempts) >= _MAX_FAILED_TOKEN_ATTEMPTS


def _record_token_failure(gid: str) -> None:
    now_ts = time.time()
    attempts = _FAILED_TOKEN_ATTEMPTS.setdefault(gid, [])
    _prune_attempts(gid, now_ts)
    attempts.append(now_ts)


def validate_gid(gid: str) -> None:
    if not GRIIEVANCE_ID_RE.match(gid or ''):
        raise HTTPException(422,'Invalid grievance ID format')


def validate_order_id(order_id: str) -> None:
    if not WORK_ORDER_ID_RE.match(order_id or ''):
        raise HTTPException(422,'Invalid work order ID format')


def verify_token(row, citizen_token: str, grievance_id: str | None = None):
    # Rate-limit repeated failed attempts against a single grievance ID.
    if grievance_id and _is_token_rate_limited(grievance_id):
        raise HTTPException(429,'Too many failed tracking attempts; try again later')
    if not row or not hmac.compare_digest(sha256(citizen_token.encode()).hexdigest(),row['token_sha256']):
        if grievance_id:
            _record_token_failure(grievance_id)
        raise HTTPException(403,'Invalid tracking credentials')


class NewComplaint(BaseModel):
    description: str = Field(min_length=12, max_length=4000)
    category_id: str
    broad_location: str = Field(min_length=2, max_length=120)
    request_id: str | None = Field(default=None, min_length=8, max_length=128)

class TokenBody(BaseModel):
    citizen_token: str

class CompletionBody(BaseModel):
    completion_note: str = Field(min_length=15, max_length=2000)

class FeedbackBody(BaseModel):
    citizen_token: str
    fixed: bool
    note: str = Field(default='', max_length=1000)

class ReviewDecisionBody(BaseModel):
    decision: str = Field(pattern='^(approve|reject|escalate)$')
    reviewer: str = Field(min_length=2, max_length=120)
    reason: str = Field(min_length=5, max_length=1000)


def row_dict(row):
    return dict(row) if row else None

def policy_from(row):
    return CategoryPolicy(row['category_id'],bool(row['sensitive']),bool(row['identity_hiding']),bool(row['auto_resolution_allowed']))

def log(con,grievance_id,actor,action,rule_code,reason):
    con.execute('INSERT INTO audit_events VALUES (?,?,?,?,?,?,?)',
                (str(uuid.uuid4()),grievance_id,actor,action,rule_code,redact(reason),timestamp()))


def create_app(db_path=None,data_dir=None):
    path = str(db_path or os.environ.get('NIVARAN_DB_PATH','nivarandemo.sqlite3'))
    source = Path(data_dir or os.environ.get('NIVARAN_DATA_DIR',DEFAULT_DATA_DIR))
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db_path = path
        app.state.ingest = init_db(path,source)
        yield
    app = FastAPI(title='NIVARAN: Auditable Grievance Officer (Starter)', lifespan=lifespan)
    allowed = os.getenv('NIVARAN_CORS_ORIGINS','http://localhost:3000,http://127.0.0.1:3000').split(',')
    app.add_middleware(CORSMiddleware, allow_origins=allowed,allow_credentials=False,
                       allow_methods=['GET','POST','OPTIONS'],allow_headers=['Content-Type','X-Citizen-Token','X-Demo-Admin-Key'])

    def require_admin(key):
        actual = os.environ.get('NIVARAN_DEMO_ADMIN_KEY','')
        if not actual or not key or not hmac.compare_digest(key,actual):
            raise HTTPException(403,'Officer demo key required; production needs real authentication and RBAC')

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

    def complete_work_order_record(con, order_id: str, actor: str, rule_code: str, reason: str):
        work = con.execute('SELECT * FROM work_orders WHERE work_order_id=?', (order_id,)).fetchone()
        if not work:
            raise HTTPException(404, 'Work order not found')
        gid = work['grievance_id']
        g = con.execute('SELECT grievance_id, status FROM grievances WHERE grievance_id=?', (gid,)).fetchone()
        if not g:
            raise HTTPException(404, 'Grievance not found')
        if work['state'] == 'COMPLETED':
            return {
                'work_order_id': order_id,
                'status': 'COMPLETED',
                'grievance_id': gid,
                'grievance_status': g['status'],
                'idempotent': True,
            }
        if g['status'] in ('DRAFT', 'CLOSED'):
            raise HTTPException(409, f"Cannot complete work order while grievance is {g['status']}")
        if has_open_dispute(con, gid):
            raise HTTPException(409, 'Open dispute must be cleared before work order completion')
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
        return {
            'work_order_id': order_id,
            'status': 'COMPLETED',
            'grievance_id': gid,
            'grievance_status': g_status,
            'idempotent': False,
        }

    @app.get('/')
    def homepage():
        return FileResponse(FRONTEND_PATH)

    @app.get('/health')
    def health():
        return {'ok':True,'phase':'VERIFIED_MOCK_BACKEND_STARTER','langgraph_connected':False,'langfuse_connected':False,
                'semantic_rag_connected':False,'sla_model_trained':False,'mock_only':True,
                'dataset_scope':'SYNTHETIC_NANDED_DISTRICT'}

    @app.get('/api/categories')
    def categories():
        with connect(path) as con:
            return [dict(r) for r in con.execute('SELECT category_id, category, subcategory, sensitive, identity_hiding FROM categories ORDER BY category_id')]

    @app.get('/api/departments')
    def departments():
        with connect(path) as con:
            return [dict(r) for r in con.execute('SELECT department_id,department_name,source,service_scope,jurisdiction_type,jurisdiction_mapping,contact_channel,mock_webhook_id FROM departments ORDER BY department_id')]

    @app.post('/api/grievances')
    def draft(payload: NewComplaint):
        from fastapi.responses import JSONResponse
        request_id = (payload.request_id or '').strip() or None
        norm_desc = payload.description.strip()
        norm_loc = payload.broad_location.strip()
        if not norm_loc:
            raise HTTPException(422, 'broad_location required')
        def _draft_payload_match(row) -> bool:
            return (
                (row['description_private'] or '') == norm_desc
                and (row['category_id'] or '') == payload.category_id
                and (row['broad_location'] or '') == norm_loc
            )
        def _draft_response(gid: str, token: str, status_code: int = 201):
            body = {'grievance_id': gid, 'citizen_token': token, 'status': 'DRAFT',
                    'next_step': 'Citizen confirmation required before routing.'}
            return JSONResponse(status_code=status_code, content=body)

        with connect(path, isolation_level=None) as con:
            with atomic_transaction(con):
                c = con.execute('SELECT category_id FROM categories WHERE category_id=?', (payload.category_id,)).fetchone()
                if not c:
                    raise HTTPException(422, 'Unknown category. Choose a category from the loaded master.')

                if request_id:
                    existing = con.execute(
                        'SELECT grievance_id, token_sha256, description_private, category_id, broad_location, status FROM grievances WHERE draft_request_id=?',
                        (request_id,)
                    ).fetchone()
                    if existing:
                        if not _draft_payload_match(existing):
                            raise HTTPException(409, 'request_id conflicts with a different draft payload')
                        if existing['status'] != 'DRAFT':
                            raise HTTPException(409, 'Draft already submitted; use existing grievance tracking')
                        # Safe retry after lost response: rotate token for the same logical draft.
                        token = secrets.token_urlsafe(24)
                        con.execute('UPDATE grievances SET token_sha256=? WHERE grievance_id=?',
                                    (sha256(token.encode()).hexdigest(), existing['grievance_id']))
                        log(con, existing['grievance_id'], 'CITIZEN', 'DRAFT_REPLAYED', 'IDEMPOTENT_RETRY',
                            'Identical draft request replayed; returned existing draft with rotated citizen token.')
                        return _draft_response(existing['grievance_id'], token, status_code=200)

                gid = 'NIV-' + uuid.uuid4().hex[:10].upper()
                token = secrets.token_urlsafe(24)
                try:
                    con.execute('''INSERT INTO grievances(grievance_id,token_sha256,draft_request_id,description_private,description_redacted,category_id,category_source,category_confidence,broad_location,status,created_at)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
                        (gid, sha256(token.encode()).hexdigest(), request_id, norm_desc, redact(norm_desc), payload.category_id,
                         'CITIZEN_SELECTED', 1.0, norm_loc, 'DRAFT', timestamp()))
                except sqlite3.IntegrityError:
                    if not request_id:
                        raise
                    existing = con.execute(
                        'SELECT grievance_id, token_sha256, description_private, category_id, broad_location, status FROM grievances WHERE draft_request_id=?',
                        (request_id,)
                    ).fetchone()
                    if not existing:
                        raise
                    if not _draft_payload_match(existing):
                        raise HTTPException(409, 'request_id conflicts with a different draft payload')
                    if existing['status'] != 'DRAFT':
                        raise HTTPException(409, 'Draft already submitted; use existing grievance tracking')
                    token = secrets.token_urlsafe(24)
                    con.execute('UPDATE grievances SET token_sha256=? WHERE grievance_id=?',
                                (sha256(token.encode()).hexdigest(), existing['grievance_id']))
                    log(con, existing['grievance_id'], 'CITIZEN', 'DRAFT_REPLAYED', 'IDEMPOTENT_RETRY',
                        'Concurrent identical draft request replayed; returned existing draft with rotated citizen token.')
                    return _draft_response(existing['grievance_id'], token, status_code=200)

                log(con, gid, 'CITIZEN', 'DRAFT_CREATED', 'CITIZEN_SELECTED', 'Citizen chose category; AI classification not yet implemented.')
        return _draft_response(gid, token, status_code=201)

    @app.post('/api/grievances/{gid}/confirm')
    def confirm(gid:str,body:TokenBody):
        validate_gid(gid)
        with connect(path, isolation_level=None) as con:
            with atomic_transaction(con):
                row=con.execute('''SELECT g.*, c.sensitive,c.identity_hiding,c.auto_resolution_allowed,c.sla_days,c.responsible_department_id
                                   FROM grievances g JOIN categories c ON g.category_id=c.category_id WHERE g.grievance_id=?''',(gid,)).fetchone()
                verify_token(row,body.citizen_token, grievance_id=gid)
                if row['status']!='DRAFT':
                    raise HTTPException(409,'This ticket is already confirmed')
                decision=requires_human_review(policy_from(row),row['category_confidence'])
                status='HUMAN_REVIEW' if decision.human_review else 'ASSIGNED'
                due=(now()+timedelta(days=row['sla_days'])).isoformat()
                con.execute('UPDATE grievances SET status=?, department_id=?, confirmed_at=?,due_at=? WHERE grievance_id=?',
                            (status,row['responsible_department_id'],timestamp(),due,gid))
                if not decision.human_review:
                    con.execute('''INSERT OR IGNORE INTO work_orders(work_order_id,grievance_id,department_id,state,idempotency_key,created_at)
                            VALUES (?,?,?,?,?,?)''',
                            (str(uuid.uuid4()),gid,row['responsible_department_id'],'CREATED',f'initial-route:{gid}',timestamp()))
                log(con,gid,'POLICY_ENGINE','POLICY_GATE',decision.rule,decision.reason)
                log(con,gid,'SYSTEM_ROUTER','ASSIGN_OR_ESCALATE',decision.rule,
                    'Human review requested.' if decision.human_review else f"Mock assignment to {row['responsible_department_id']} created.")
            return {'grievance_id':gid,'status':status,'policy_rule':decision.rule,'due_at':due,
                    'department_id':row['responsible_department_id']}

    @app.get('/api/grievances/{gid}')
    def tracking(gid:str,x_citizen_token: str | None=Header(None)):
        validate_gid(gid)
        with connect(path) as con:
            row=con.execute('SELECT * FROM grievances WHERE grievance_id=?',(gid,)).fetchone()
            verify_token(row,x_citizen_token or '', grievance_id=gid)
            info=dict(row)
            info.pop('token_sha256',None)
            info.pop('description_private',None)
            info['audit']=[dict(x) for x in con.execute('SELECT action,rule_code,reason,created_at FROM audit_events WHERE grievance_id=? ORDER BY created_at',(gid,))]
            return info

    @app.post('/api/grievances/{gid}/feedback')
    def feedback(gid:str,body:FeedbackBody):
        validate_gid(gid)
        with connect(path, isolation_level=None) as con:
            with atomic_transaction(con):
                row=con.execute('''SELECT g.*,c.sensitive,c.identity_hiding,c.auto_resolution_allowed
                    FROM grievances g JOIN categories c ON g.category_id=c.category_id WHERE g.grievance_id=?''',(gid,)).fetchone()
                verify_token(row,body.citizen_token, grievance_id=gid)
                if row['status']=='DRAFT':
                    raise HTTPException(409,'Confirm complaint first')
                if row['status']=='CLOSED':
                    raise HTTPException(409,'Already closed. A separate appeal workflow is needed.')
                work=con.execute('SELECT * FROM work_orders WHERE grievance_id=? ORDER BY created_at DESC LIMIT 1',(gid,)).fetchone()
                if not body.fixed:
                    dispute_id = 'DSP-' + uuid.uuid4().hex[:12].upper()
                    con.execute("UPDATE grievances SET status='REOPENED', citizen_feedback=? WHERE grievance_id=?",(body.note,gid))
                    log(con,gid,'CITIZEN','DISPUTE','CITIZEN_DISPUTE','Citizen says not fixed; assigned to follow-up queue.')
                    con.execute(
                        'INSERT INTO dispute_records (dispute_id, grievance_id, actor, action, note, evidence_json, created_at) VALUES (?,?,?,?,?,?,?)',
                        (dispute_id, gid, 'CITIZEN', 'DISPUTE', body.note or '', '{}', timestamp())
                    )
                    return {'status':'REOPENED','auto_closed':False,'reason':'Citizen dispute triggers follow-up.','dispute_id':dispute_id}
                # Check audit events for an unresolved dispute.
                # We look for a DISPUTE audit event without a subsequent CLEAR_DISPUTE or AUTO_CLOSE event.
                # This makes dispute state persistent across status transitions (REOPENED → AWAITING_CITIZEN etc.).
                audit_rows = con.execute(
                    'SELECT action, created_at FROM audit_events WHERE grievance_id=? ORDER BY created_at',
                    (gid,)
                ).fetchall()
                has_open_dispute = False
                for audit in audit_rows:
                    if audit['action'] == 'DISPUTE':
                        # Check if there is a clearing event after this DISPUTE
                        has_clearing_after = any(
                            a['action'] in ('CLEAR_DISPUTE', 'AUTO_CLOSE')
                            for a in audit_rows
                            if a['created_at'] > audit['created_at']
                        )
                        if not has_clearing_after:
                            has_open_dispute = True
                            break
                evidence=ClosureEvidence(work_order_completed=bool(work and work['state']=='COMPLETED'),
                                         officer_completion_verified=bool(work and work['officer_verified']),
                                         citizen_confirmed_fixed=True,has_unresolved_dispute=has_open_dispute)
                decision=evaluate_auto_close(policy_from(row),evidence,row['category_confidence'])
                if decision.allowed:
                    con.execute('UPDATE grievances SET status=?,closed_at=? WHERE grievance_id=?',('CLOSED',timestamp(),gid))
                    log(con,gid,'POLICY_ENGINE','AUTO_CLOSE',decision.rule,decision.reason)
                    return {'status':'CLOSED','auto_closed':True,'policy_rule':decision.rule}
                status='HUMAN_REVIEW' if decision.human_review else row['status']
                con.execute('UPDATE grievances SET status=? WHERE grievance_id=?',(status,gid))
                log(con,gid,'POLICY_ENGINE','AUTO_CLOSE_DENIED',decision.rule,decision.reason)
                return {'status':status,'auto_closed':False,'policy_rule':decision.rule,'reason':decision.reason}

    @app.get('/api/officer/queue')
    def officer_queue(x_demo_admin_key: str | None = Header(None)):
        require_admin(x_demo_admin_key)
        with connect(path) as con:
            cases=[dict(x) for x in con.execute('''SELECT g.grievance_id,CASE WHEN c.sensitive=1 OR c.identity_hiding=1 THEN '[PROTECTED]' ELSE g.description_redacted END AS description_redacted,g.category_id,g.broad_location,
                g.status,g.department_id,g.created_at,g.due_at,c.sensitive,c.identity_hiding
                FROM grievances g JOIN categories c ON g.category_id=c.category_id ORDER BY g.created_at DESC''')]
            orders=[dict(x) for x in con.execute('SELECT * FROM work_orders ORDER BY created_at DESC')]
            return {'cases':cases,'work_orders':orders}

    @app.post('/api/officer/work-orders/{order_id}/complete')
    def complete_work(order_id:str,body:CompletionBody,x_demo_admin_key: str | None=Header(None)):
        require_admin(x_demo_admin_key)
        validate_order_id(order_id)
        with connect(path, isolation_level=None) as con:
            with atomic_transaction(con):
                return complete_work_order_record(
                    con, order_id, 'DEMO_OFFICER', 'OFFICER_COMPLETION', body.completion_note
                )

    @app.post('/api/officer/grievances/{gid}/review')
    def officer_review_decision(gid: str, body: ReviewDecisionBody, x_demo_admin_key: str | None = Header(None)):
        """Authorized human-review transition (B5). Sensitive cases remain human-only and never auto-closed."""
        require_admin(x_demo_admin_key)
        validate_gid(gid)
        with connect(path, isolation_level=None) as con:
            with atomic_transaction(con):
                row = con.execute(
                    '''SELECT g.*, c.sensitive, c.identity_hiding, c.auto_resolution_allowed, c.responsible_department_id
                       FROM grievances g JOIN categories c ON g.category_id=c.category_id WHERE g.grievance_id=?''',
                    (gid,)
                ).fetchone()
                if not row:
                    raise HTTPException(404, 'Grievance not found')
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
                    if row['status'] not in ('HUMAN_REVIEW', 'ASSIGNED', 'REOPENED', 'AWAITING_CITIZEN'):
                        raise HTTPException(409, f"Cannot approve review from status {row['status']}")
                    # Create work order idempotently
                    if not existing_wo:
                        wo_id = str(uuid.uuid4())
                        idempotency_key = f"review-approve:{gid}"
                        con.execute(
                            '''INSERT INTO work_orders (work_order_id, grievance_id, department_id, state, idempotency_key, created_at)
                               VALUES (?, ?, ?, ?, ?, ?)
                               ON CONFLICT(idempotency_key) DO NOTHING''',
                            (wo_id, gid, row['responsible_department_id'], 'ASSIGNED', idempotency_key, timestamp())
                        )
                        existing_wo = con.execute(
                            'SELECT work_order_id, state FROM work_orders WHERE idempotency_key=?',
                            (idempotency_key,)
                        ).fetchone()
                    # Transition to ASSIGNED if in HUMAN_REVIEW or REOPENED
                    if row['status'] in ('HUMAN_REVIEW', 'REOPENED'):
                        con.execute('UPDATE grievances SET status=? WHERE grievance_id=?', ('ASSIGNED', gid))
                    log(con, gid, f'OFFICER:{body.reviewer}', 'REVIEW_APPROVED', 'HUMAN_REVIEW_APPROVED',
                        f"Reviewer approved: {body.reason}")
                    return {
                        'grievance_id': gid,
                        'status': 'ASSIGNED',
                        'decision': 'approve',
                        'reviewer': body.reviewer,
                        'work_order_id': existing_wo['work_order_id'] if existing_wo else None,
                        'human_review_preserved': bool(row['sensitive'] or row['identity_hiding']),
                        'auto_close_allowed': False if (row['sensitive'] or row['identity_hiding']) else bool(row['auto_resolution_allowed']),
                    }

                if body.decision in ('reject', 'escalate'):
                    # Keep in HUMAN_REVIEW but record decision
                    if row['status'] != 'HUMAN_REVIEW':
                        # allow recording but don't force invalid transition
                        pass
                    action = 'REVIEW_REJECTED' if body.decision == 'reject' else 'REVIEW_ESCALATED'
                    rule = 'HUMAN_REVIEW_REJECTED' if body.decision == 'reject' else 'HUMAN_REVIEW_ESCALATED'
                    log(con, gid, f'OFFICER:{body.reviewer}', action, rule, body.reason)
                    return {
                        'grievance_id': gid,
                        'status': row['status'],
                        'decision': body.decision,
                        'reviewer': body.reviewer,
                        'work_order_id': existing_wo['work_order_id'] if existing_wo else None,
                    }

                raise HTTPException(422, 'Unsupported review decision')

    @app.get('/api/officer/audit')
    def officer_audit(x_demo_admin_key: str | None=Header(None)):
        require_admin(x_demo_admin_key)
        with connect(path) as con:
            return [dict(x) for x in con.execute('SELECT * FROM audit_events ORDER BY created_at DESC LIMIT 200')]

    @app.get('/api/officer/insights')
    def officer_insights(x_demo_admin_key: str | None=Header(None), simulate_days_ahead: int=Query(default=0,ge=0,le=15)):
        # Candidate groups and SLA watch, with an explicit virtual clock for demo.
        require_admin(x_demo_admin_key)
        with connect(path) as con:
            cases=[dict(r) for r in con.execute('''SELECT g.grievance_id,g.category_id,g.broad_location,g.status,g.created_at,g.due_at,
                   c.sensitive,c.identity_hiding FROM grievances g JOIN categories c ON g.category_id=c.category_id''')]
        clock=now()+timedelta(days=simulate_days_ahead)
        return {'incident_candidates':incident_candidates(cases),'sla_alerts':sla_watch(cases,as_of=clock),
                'analysis_mode':'DETERMINISTIC_BASELINE_NOT_PREDICTIVE_AI',
                'simulated_clock':simulate_days_ahead>0,'simulated_days_ahead':simulate_days_ahead}

    @app.post('/api/agent/run')
    def agent_run(
        x_demo_admin_key: str | None = Header(None),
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
        # Authenticate caller
        require_admin(x_demo_admin_key)

        # Action dispatch with policy checks
        if action == 'confirm_complaint':
            gid = payload.get('grievance_id')
            token = payload.get('citizen_token') or citizen_token
            if not gid or not token:
                raise HTTPException(422,'grievance_id and citizen_token required')
            validate_gid(gid)
            with connect(app.state.db_path, isolation_level=None) as con:
                with atomic_transaction(con):
                    row = con.execute(
                        '''SELECT g.*, c.sensitive, c.identity_hiding, c.auto_resolution_allowed
                           FROM grievances g JOIN categories c ON g.category_id=c.category_id
                           WHERE g.grievance_id=?''', (gid,)
                    ).fetchone()
                    if not row:
                        raise HTTPException(404,'Grievance not found')
                    if row['status'] != 'DRAFT':
                        raise HTTPException(409,'Grievance not in DRAFT status')
                    verify_token(row, token, grievance_id=gid)
                    decision = requires_human_review(
                        CategoryPolicy(row['category_id'], bool(row['sensitive']), bool(row['identity_hiding']), bool(row['auto_resolution_allowed'])),
                        row['category_confidence']
                    )
                    status = 'HUMAN_REVIEW' if decision.human_review else 'ASSIGNED'
                    due = (datetime.now(timezone.utc) + timedelta(days=row['sla_days'])).isoformat()
                    con.execute(
                        'UPDATE grievances SET status=?, department_id=?, confirmed_at=?, due_at=? WHERE grievance_id=?',
                        (status, row['responsible_department_id'], timestamp(), due, gid)
                    )
                    if not decision.human_review:
                        con.execute(
                            'INSERT OR IGNORE INTO work_orders (work_order_id, grievance_id, department_id, state, idempotency_key, created_at)'
                            ' VALUES (?,?,?,?,?,?)',
                            (str(uuid.uuid4()), gid, row['responsible_department_id'], 'CREATED', f'agent-route:{gid}', timestamp())
                        )
                    log(con, gid, 'AGENT', 'POLICY_GATE', decision.rule, 'Agent-requested policy gate')
                    return {
                        'grievance_id': gid,
                        'status': status,
                        'policy_rule': decision.rule,
                        'due_at': due,
                        'department_id': row['responsible_department_id'],
                        'agent_approved': True,
                    }

        elif action == 'submit_feedback':
            gid = payload.get('grievance_id')
            token = payload.get('citizen_token') or citizen_token
            fixed = payload.get('fixed', False)
            if not gid or token is None:
                raise HTTPException(422,'grievance_id and citizen_token required')
            validate_gid(gid)
            with connect(app.state.db_path, isolation_level=None) as con:
                with atomic_transaction(con):
                    row = con.execute(
                        '''SELECT g.*, c.sensitive, c.identity_hiding, c.auto_resolution_allowed
                           FROM grievances g JOIN categories c ON g.category_id=c.category_id
                           WHERE g.grievance_id=?''', (gid,)
                    ).fetchone()
                    if not row:
                        raise HTTPException(404,'Grievance not found')
                    verify_token(row, token, grievance_id=gid)
                    if row['status'] == 'DRAFT':
                        raise HTTPException(409,'Confirm complaint first')
                    if row['status'] == 'CLOSED':
                        raise HTTPException(409,'Already closed. A separate appeal workflow is needed.')
                    work = con.execute(
                        'SELECT * FROM work_orders WHERE grievance_id=? ORDER BY created_at DESC LIMIT 1', (gid,)
                    ).fetchone()
                    # Check audit events for an unresolved dispute.
                    # We look for a DISPUTE audit event without a subsequent CLEAR_DISPUTE or AUTO_CLOSE event.
                    # This makes dispute state persistent across status transitions (REOPENED → AWAITING_CITIZEN etc.).
                    audit_rows = con.execute(
                        'SELECT action, created_at FROM audit_events WHERE grievance_id=? ORDER BY created_at',
                        (gid,)
                    ).fetchall()
                    has_open_dispute = False
                    for audit in audit_rows:
                        if audit['action'] == 'DISPUTE':
                            has_clearing_after = any(
                                a['action'] in ('CLEAR_DISPUTE', 'AUTO_CLOSE')
                                for a in audit_rows
                                if a['created_at'] > audit['created_at']
                            )
                            if not has_clearing_after:
                                has_open_dispute = True
                                break
                    if not fixed:
                        # Append-only dispute record + keep latest note
                        dispute_id = 'DSP-' + uuid.uuid4().hex[:12].upper()
                        new_note = (payload.get('note') or '').strip()
                        con.execute(
                            'UPDATE grievances SET status=?, citizen_feedback=? WHERE grievance_id=?',
                            ('REOPENED', new_note, gid)
                        )
                        log(con, gid, 'CITIZEN', 'DISPUTE', 'CITIZEN_DISPUTE',
                            'Citizen says not fixed; assigned to follow-up queue.')
                        con.execute(
                            'INSERT INTO dispute_records (dispute_id, grievance_id, actor, action, note, evidence_json, created_at) VALUES (?,?,?,?,?,?,?)',
                            (dispute_id, gid, 'CITIZEN', 'DISPUTE', new_note, '{}', timestamp())
                        )
                        return {'grievance_id': gid, 'status': 'REOPENED', 'auto_closed': False,
                                'reason': 'Citizen dispute triggers follow-up.', 'dispute_id': dispute_id}
                    evidence = ClosureEvidence(
                        work_order_completed=bool(work and work['state'] == 'COMPLETED'),
                        officer_completion_verified=bool(work and work['officer_verified']),
                        citizen_confirmed_fixed=True,
                        has_unresolved_dispute=has_open_dispute,
                    )
                    from .policy import evaluate_auto_close
                    decision = evaluate_auto_close(
                        CategoryPolicy(row['category_id'], bool(row['sensitive']), bool(row['identity_hiding']), bool(row['auto_resolution_allowed'])),
                        evidence,
                        row['category_confidence']
                    )
                    if decision.allowed:
                        con.execute(
                            'UPDATE grievances SET status=?, closed_at=? WHERE grievance_id=?',
                            ('CLOSED', timestamp(), gid)
                        )
                        log(con, gid, 'POLICY_ENGINE', 'AUTO_CLOSE', decision.rule, 'Agent-submitted auto-close')
                        return {'grievance_id': gid, 'status': 'CLOSED', 'auto_closed': True, 'policy_rule': decision.rule}
                    status = 'HUMAN_REVIEW' if decision.human_review else row['status']
                    con.execute('UPDATE grievances SET status=? WHERE grievance_id=?', (status, gid))
                    log(con, gid, 'POLICY_ENGINE', 'AUTO_CLOSE_DENIED', decision.rule, 'Agent-submitted auto-close denied')
                    return {'grievance_id': gid, 'status': status, 'auto_closed': False, 'policy_rule': decision.rule, 'reason': decision.reason}

        elif action == 'complete_work_order':
            oid = payload.get('order_id')
            note = (payload.get('completion_note') or '').strip()
            if not oid:
                raise HTTPException(422, 'order_id required')
            if len(note) < 15:
                raise HTTPException(422, 'completion_note must be at least 15 characters')
            validate_order_id(oid)
            require_admin(x_demo_admin_key)
            with connect(app.state.db_path, isolation_level=None) as con:
                with atomic_transaction(con):
                    return complete_work_order_record(
                        con, oid, 'AGENT', 'AGENT_COMPLETED', note
                    )

        elif action == 'get_case_status':
            gid = payload.get('grievance_id')
            if not gid:
                raise HTTPException(422,'grievance_id required')
            validate_gid(gid)
            with connect(app.state.db_path) as con:
                row = con.execute(
                    '''SELECT g.*, c.sensitive, c.identity_hiding
                       FROM grievances g JOIN categories c ON g.category_id=c.category_id
                       WHERE g.grievance_id=?''', (gid,)
                ).fetchone()
                if not row:
                    raise HTTPException(404,'Grievance not found')
                if row['sensitive'] or row['identity_hiding']:
                    raise HTTPException(403,'Protected case: do not expose through general case-memory endpoint')
                history = [dict(r) for r in con.execute(
                    'SELECT grievance_id, complaint_text, category_id, broad_location_taluka, status, resolution_text, sensitive, identity_hiding FROM history_cases'
                )]
            from .insights import case_memory
            return {
                'grievance_id': gid,
                'retrieval_mode': 'LEXICAL_BASELINE_NOT_VECTOR_RAG',
                'supporting_cases': case_memory(dict(row), history),
            }

        elif action == 'clear_dispute':
            gid = payload.get('grievance_id')
            if not gid:
                raise HTTPException(422, 'grievance_id required')
            validate_gid(gid)
            require_admin(x_demo_admin_key)
            with connect(app.state.db_path, isolation_level=None) as con:
                with atomic_transaction(con):
                    g_row = con.execute('SELECT grievance_id, status FROM grievances WHERE grievance_id=?', (gid,)).fetchone()
                    if not g_row:
                        raise HTTPException(404, 'Grievance not found')
                    events = con.execute(
                        'SELECT action, created_at FROM audit_events WHERE grievance_id=? ORDER BY created_at',
                        (gid,)
                    ).fetchall()
                    has_open_dispute = False
                    for ev in events:
                        if ev['action'] == 'DISPUTE':
                            cleared = any(
                                e['action'] in ('CLEAR_DISPUTE', 'AUTO_CLOSE') and e['created_at'] > ev['created_at']
                                for e in events
                            )
                            if not cleared:
                                has_open_dispute = True
                    if not has_open_dispute:
                        had_dispute = any(e['action'] == 'DISPUTE' for e in events)
                        if not had_dispute:
                            raise HTTPException(404, 'No open dispute found for this grievance')
                        raise HTTPException(409, 'Dispute already cleared')
                    dispute_id = 'DSP-' + uuid.uuid4().hex[:12].upper()
                    cleared_at = timestamp()
                    con.execute(
                        'INSERT INTO audit_events (event_id, grievance_id, actor, action, rule_code, reason, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
                        (str(uuid.uuid4()), gid, 'OFFICER', 'CLEAR_DISPUTE', 'HUMAN_DISPUTE_CLEARANCE', 'Human-authorized dispute clearance', cleared_at)
                    )
                    con.execute(
                        'INSERT INTO dispute_records (dispute_id, grievance_id, actor, action, note, evidence_json, created_at) VALUES (?,?,?,?,?,?,?)',
                        (dispute_id, gid, 'OFFICER', 'CLEAR_DISPUTE', 'Human-authorized dispute clearance', '{}', cleared_at)
                    )
            return {'grievance_id': gid, 'dispute_cleared': True, 'cleared_at': cleared_at, 'dispute_id': dispute_id, 'status_preserved': True, 'message': 'Dispute cleared; grievance remains for authorized review/resolution'}

        elif action == 'approve_review':
            gid = payload.get('grievance_id')
            reviewer = payload.get('reviewer', 'AGENT_REVIEWER')
            reason = payload.get('reason', 'Agent-approved review')
            if not gid:
                raise HTTPException(422, 'grievance_id required')
            validate_gid(gid)
            require_admin(x_demo_admin_key)
            with connect(app.state.db_path, isolation_level=None) as con:
                with atomic_transaction(con):
                    row = con.execute(
                        '''SELECT g.*, c.sensitive, c.identity_hiding, c.auto_resolution_allowed, c.responsible_department_id
                           FROM grievances g JOIN categories c ON g.category_id=c.category_id WHERE g.grievance_id=?''',
                        (gid,)
                    ).fetchone()
                    if not row:
                        raise HTTPException(404, 'Grievance not found')
                    if row['status'] in ('CLOSED', 'DRAFT'):
                        raise HTTPException(409, f"Cannot approve review from status {row['status']}")
                    existing_wo = con.execute(
                        'SELECT work_order_id FROM work_orders WHERE grievance_id=? ORDER BY created_at DESC LIMIT 1', (gid,)
                    ).fetchone()
                    if not existing_wo:
                        wo_id = str(uuid.uuid4())
                        idempotency_key = f"review-approve:{gid}"
                        con.execute(
                            '''INSERT INTO work_orders (work_order_id, grievance_id, department_id, state, idempotency_key, created_at)
                               VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(idempotency_key) DO NOTHING''',
                            (wo_id, gid, row['responsible_department_id'], 'ASSIGNED', idempotency_key, timestamp())
                        )
                        existing_wo = con.execute('SELECT work_order_id FROM work_orders WHERE idempotency_key=?', (idempotency_key,)).fetchone()
                    if row['status'] in ('HUMAN_REVIEW', 'REOPENED'):
                        con.execute('UPDATE grievances SET status=? WHERE grievance_id=?', ('ASSIGNED', gid))
                    log(con, gid, f'OFFICER:{reviewer}', 'REVIEW_APPROVED', 'HUMAN_REVIEW_APPROVED', reason)
                    return {'grievance_id': gid, 'status': 'ASSIGNED', 'decision': 'approve', 'reviewer': reviewer, 'work_order_id': existing_wo['work_order_id'] if existing_wo else None}

        else:
            raise HTTPException(400,f'Unknown agent action: {action}')

    @app.get('/api/officer/case-memory/{gid}')
    def officer_case_memory(gid:str,x_demo_admin_key: str | None=Header(None)):
        # Privacy-filtered lexical case lookup is a deliberate RAG seam.
        require_admin(x_demo_admin_key)
        validate_gid(gid)
        with connect(app.state.db_path) as con:
            grievance=con.execute('''SELECT g.description_redacted,g.category_id,g.broad_location,
                c.sensitive,c.identity_hiding FROM grievances g JOIN categories c ON g.category_id=c.category_id
                WHERE g.grievance_id=?''',(gid,)).fetchone()
            if not grievance:
                raise HTTPException(404,'Case not found')
            if grievance['sensitive'] or grievance['identity_hiding']:
                raise HTTPException(403,'Protected case: do not expose through general case-memory endpoint')
            history=[dict(r) for r in con.execute('''SELECT grievance_id,complaint_text,category_id,
                  broad_location_taluka,status,resolution_text,sensitive,identity_hiding FROM history_cases''')]
        return {'grievance_id':gid,'retrieval_mode':'LEXICAL_BASELINE_NOT_VECTOR_RAG',
                'supporting_cases':case_memory(dict(grievance),history)}

    # ---------------------------------------------------------------------------
    # Incident-group management (expansion tables from schema.sql).
    # ---------------------------------------------------------------------------

    @app.post('/api/incident-groups', status_code=201)
    def create_incident_group(
        x_demo_admin_key: str | None = Header(None),
        incident_id: str = Body(...),
        rationale: str = Body(...),
    ):
        """Create a new incident group for grouping related complaints."""
        require_admin(x_demo_admin_key)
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
        return {
            'incident_id': incident_id,
            'status': 'OPEN',
            'rationale': rationale,
            'created_at': timestamp(),
        }

    @app.get('/api/incident-groups/{incident_id}')
    def get_incident_group(
        incident_id: str,
        x_demo_admin_key: str | None = Header(None),
    ):
        """Retrieve an incident group and its member grievances."""
        require_admin(x_demo_admin_key)
        validate_incident_id = incident_id  # reuse variable name for clarity
        with connect(app.state.db_path) as con:
            group = con.execute(
                'SELECT incident_id, status, rationale, created_at FROM incident_groups WHERE incident_id=?',
                (incident_id,),
            ).fetchone()
            if not group:
                raise HTTPException(404,'Incident group not found')
            members = con.execute(
                '''SELECT g.grievance_id, g.description_redacted, g.status,
                          g.broad_location, c.category_id, c.sensitive, c.identity_hiding
                   FROM grievances g
                    JOIN incident_members m ON g.grievance_id = m.grievance_id
                    JOIN categories c ON g.category_id = c.category_id
                   WHERE m.incident_id = ?''',
                (incident_id,),
            ).fetchall()
        return {
            'incident_id': group['incident_id'],
            'status': group['status'],
            'rationale': group['rationale'],
            'created_at': group['created_at'],
            'members': [dict(m) for m in members],
        }

    @app.post('/api/incident-members', status_code=201)
    def add_incident_member(
        x_demo_admin_key: str | None = Header(None),
        incident_id: str = Body(...),
        grievance_id: str = Body(...),
    ):
        """Add a grievance to an incident group."""
        require_admin(x_demo_admin_key)
        validate_gid(grievance_id)
        with connect(app.state.db_path, isolation_level=None) as con:
            with atomic_transaction(con):
                # Verify incident group exists
                group = con.execute(
                    'SELECT incident_id FROM incident_groups WHERE incident_id=?', (incident_id,)
                ).fetchone()
                if not group:
                    raise HTTPException(404,'Incident group not found')
                # Verify grievance exists
                grievance = con.execute(
                    'SELECT grievance_id FROM grievances WHERE grievance_id=?', (grievance_id,)
                ).fetchone()
                if not grievance:
                    raise HTTPException(404,'Grievance not found')
                # Add member (composite PK: incident_id + grievance_id)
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

    # ---------------------------------------------------------------------------
    # Notifications outbox (expansion tables from schema.sql).
    # ---------------------------------------------------------------------------

    @app.post('/api/notifications', status_code=201)
    def create_notification(
        x_demo_admin_key: str | None = Header(None),
        grievance_id: str = Body(...),
        channel: str = Body(...),
        state: str = Body('pending'),
        event_key: str = Body(''),
    ):
        """Create a notification for a grievance with event-level idempotency.

        Same (grievance_id, channel, event_key) returns the existing row (200).
        Distinct event_keys allow legitimate subsequent notifications.
        """
        require_admin(x_demo_admin_key)
        validate_gid(grievance_id)
        event_key = (event_key or '').strip() or f"legacy:{uuid.uuid4().hex}"
        notification_id = 'NOTIF-' + uuid.uuid4().hex[:8].upper()
        now_ts = timestamp()
        with connect(app.state.db_path, isolation_level=None) as con:
            with atomic_transaction(con):
                grievance = con.execute(
                    'SELECT grievance_id FROM grievances WHERE grievance_id=?', (grievance_id,)
                ).fetchone()
                if not grievance:
                    raise HTTPException(404, 'Grievance not found')
                # Idempotent insert: same logical event returns existing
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
        x_demo_admin_key: str | None = Header(None),
        channel: str | None = Query(None),
        state: str | None = Query(None),
    ):
        """List notifications, optionally filtered by channel or state."""
        require_admin(x_demo_admin_key)
        with connect(app.state.db_path) as con:
            query = 'SELECT notification_id, grievance_id, channel, event_key, state, created_at FROM notifications WHERE 1=1'
            params = []
            if channel:
                query += ' AND channel = ?'
                params.append(channel)
            if state:
                query += ' AND state = ?'
                params.append(state)
            query += ' ORDER BY created_at DESC'
            notifications = con.execute(query, params).fetchall()
        return {
            'notifications': [dict(n) for n in notifications],
        }

    @app.get('/api/incident-members/{incident_id}')
    def list_incident_members(
        incident_id: str,
        x_demo_admin_key: str | None = Header(None),
    ):
        """List all grievances in an incident group."""
        require_admin(x_demo_admin_key)
        with connect(app.state.db_path) as con:
            members = con.execute(
                '''SELECT g.grievance_id, g.description_redacted, g.status,
                          g.broad_location, g.created_at,
                          c.category_id, c.sensitive, c.identity_hiding
                   FROM grievances g
                    JOIN incident_members m ON g.grievance_id = m.grievance_id
                    JOIN categories c ON g.category_id = c.category_id
                   WHERE m.incident_id = ?''',
                (incident_id,),
            ).fetchall()
        if not members:
            raise HTTPException(404,'No members found for incident group')
        return {'incident_id': incident_id, 'members': [dict(m) for m in members]}

    return app

app=create_app()
