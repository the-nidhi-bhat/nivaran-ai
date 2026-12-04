"""NIVARAN day-one vertical slice. All decisions are deterministic; no AI model is wired yet."""
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import hmac
import os
from pathlib import Path
import re
import secrets
import uuid

from argon2 import PasswordHasher

from fastapi import FastAPI, HTTPException, Header, Query
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .db import connect, init_db, DEFAULT_DATA_DIR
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

class NewComplaint(BaseModel):
    description: str = Field(min_length=12, max_length=4000)
    category_id: str
    broad_location: str = Field(min_length=2, max_length=120)

class TokenBody(BaseModel):
    citizen_token: str

class CompletionBody(BaseModel):
    completion_note: str = Field(min_length=15, max_length=2000)

class FeedbackBody(BaseModel):
    citizen_token: str
    fixed: bool
    note: str = Field(default='', max_length=1000)


def row_dict(row):
    return dict(row) if row else None

def verify_token(row, citizen_token: str):
    if not row:
        raise HTTPException(403,'Invalid tracking credentials')
    try:
        stored_hash = row['token_sha256']
        # Use PasswordHasher to verify Argon2id hashes; old SHA256 hashes are rejected
        if not stored_hash.startswith('$argon2id$'):
            raise HTTPException(403,'Invalid tracking credentials - please re-confirm to refresh token hash')
        ph = PasswordHasher()
        ok = ph.verify(stored_hash, citizen_token.encode())
    except Exception:
        raise HTTPException(403,'Invalid tracking credentials')
    if not ok:
        raise HTTPException(403,'Invalid tracking credentials')

# Token rate-limiting guard (in-memory, per-grievance). Discourages brute-force
# guessing without persisting state across restarts.
_GRID_TOKEN_ATTEMPTS: dict[str, list[float]] = {}
_GRID_MAX_ATTEMPTS = 50
_GRID_WINDOW_SECONDS = 60 * 60  # 1 hour


def _grid_prune_attempts(gid: str, now_ts: float) -> None:
    attempts = _GRID_TOKEN_ATTEMPTS.get(gid)
    if attempts is None:
        return
    cutoff = now_ts - _GRID_WINDOW_SECONDS
    while attempts and attempts[0] < cutoff:
        attempts.pop(0)
    if not attempts:
        _GRID_TOKEN_ATTEMPTS.pop(gid, None)


def _grid_is_rate_limited(gid: str) -> bool:
    now_ts = __import__('time').time()
    attempts = _GRID_TOKEN_ATTEMPTS.get(gid, _grid_prune_attempts(gid, now_ts) or [])
    return len(attempts) >= _GRID_MAX_ATTEMPTS


def _grid_record_failure(gid: str) -> None:
    now_ts = __import__('time').time()
    attempts = _GRID_TOKEN_ATTEMPTS.setdefault(gid, [])
    _grid_prune_attempts(gid, now_ts)
    attempts.append(now_ts)


def validate_gid(gid: str) -> None:
    import re as _re
    if not _re.match(r'^NIV-[0-9A-F]{10}$', gid or ''):
        raise HTTPException(422,'Invalid grievance ID format')


def validate_order_id(order_id: str) -> None:
    import re as _re
    if not _re.match(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$', order_id or ''):
        raise HTTPException(422,'Invalid work order ID format')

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

    @app.post('/api/grievances',status_code=201)
    def draft(payload: NewComplaint):
        gid='NIV-'+uuid.uuid4().hex[:10].upper()
        token=secrets.token_urlsafe(24)
        ph = PasswordHasher()
        argon2_hash = ph.hash(token.encode())
        with connect(path) as con:
            c=con.execute('SELECT category_id FROM categories WHERE category_id=?',(payload.category_id,)).fetchone()
            if not c:
                raise HTTPException(422,'Unknown category. Choose a category from the loaded master.')
            con.execute('''INSERT INTO grievances(grievance_id,token_sha256,description_private,description_redacted,category_id,category_source,category_confidence,broad_location,status,created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?)''',
                (gid,argon2_hash,payload.description,redact(payload.description),payload.category_id,
                 'CITIZEN_SELECTED',1.0,payload.broad_location,'DRAFT',timestamp()))
            log(con,gid,'CITIZEN','DRAFT_CREATED','CITIZEN_SELECTED','Citizen chose category; AI classification not yet implemented.')
        return {'grievance_id':gid,'citizen_token':token,'status':'DRAFT',
                'next_step':'Citizen confirmation required before routing.'}

    @app.post('/api/grievances/{gid}/confirm')
    def confirm(gid:str,body:TokenBody):
        with connect(path) as con:
            row=con.execute('''SELECT g.*, c.sensitive,c.identity_hiding,c.auto_resolution_allowed,c.sla_days,c.responsible_department_id
                               FROM grievances g JOIN categories c ON g.category_id=c.category_id WHERE g.grievance_id=?''',(gid,)).fetchone()
            verify_token(row,body.citizen_token)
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
        with connect(path) as con:
            row=con.execute('SELECT * FROM grievances WHERE grievance_id=?',(gid,)).fetchone()
            verify_token(row,x_citizen_token or '')
            info=dict(row)
            info.pop('token_sha256',None)
            info.pop('description_private',None)
            info['audit']=[dict(x) for x in con.execute('SELECT action,rule_code,reason,created_at FROM audit_events WHERE grievance_id=? ORDER BY created_at',(gid,))]
            return info

    @app.post('/api/grievances/{gid}/feedback')
    def feedback(gid:str,body:FeedbackBody):
        with connect(path) as con:
            row=con.execute('''SELECT g.*,c.sensitive,c.identity_hiding,c.auto_resolution_allowed
                FROM grievances g JOIN categories c ON g.category_id=c.category_id WHERE g.grievance_id=?''',(gid,)).fetchone()
            verify_token(row,body.citizen_token)
            if row['status']=='DRAFT':
                raise HTTPException(409,'Confirm complaint first')
            if row['status']=='CLOSED':
                raise HTTPException(409,'Already closed. A separate appeal workflow is needed.')
            work=con.execute('SELECT * FROM work_orders WHERE grievance_id=? ORDER BY created_at DESC LIMIT 1',(gid,)).fetchone()
            if not body.fixed:
                con.execute("UPDATE grievances SET status='REOPENED' WHERE grievance_id=?",(gid,))
                log(con,gid,'CITIZEN','DISPUTE','CITIZEN_DISPUTE','Citizen says not fixed; assigned to follow-up queue.')
                return {'status':'REOPENED','auto_closed':False,'reason':'Citizen dispute triggers follow-up.'}
            evidence=ClosureEvidence(work_order_completed=bool(work and work['state']=='COMPLETED'),
                                     officer_completion_verified=bool(work and work['officer_verified']),
                                     citizen_confirmed_fixed=True,has_unresolved_dispute=row['status']=='REOPENED')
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
            cases=[dict(x) for x in con.execute('''SELECT g.grievance_id,CASE WHEN c.identity_hiding=1 THEN '[IDENTITY PROTECTED]' ELSE g.description_redacted END AS description_redacted,g.category_id,g.broad_location,
                g.status,g.department_id,g.created_at,g.due_at,c.sensitive,c.identity_hiding
                FROM grievances g JOIN categories c ON g.category_id=c.category_id ORDER BY g.created_at DESC''')]
            orders=[dict(x) for x in con.execute('SELECT * FROM work_orders ORDER BY created_at DESC')]
            return {'cases':cases,'work_orders':orders}

    @app.post('/api/officer/work-orders/{order_id}/complete')
    def complete_work(order_id:str,body:CompletionBody,x_demo_admin_key: str | None=Header(None)):
        require_admin(x_demo_admin_key)
        with connect(path) as con:
            work=con.execute('SELECT * FROM work_orders WHERE work_order_id=?',(order_id,)).fetchone()
            if not work:
                raise HTTPException(404,'Work order not found')
            if work['state']=='COMPLETED':
                raise HTTPException(409,'Work order already completed')
            con.execute('''UPDATE work_orders SET state='COMPLETED',officer_verified=1,completion_note=?,completed_at=? WHERE work_order_id=?''',
                        (body.completion_note,timestamp(),order_id))
            con.execute("UPDATE grievances SET status='AWAITING_CITIZEN' WHERE grievance_id=?",(work['grievance_id'],))
            log(con,work['grievance_id'],'DEMO_OFFICER','WORK_COMPLETED','OFFICER_COMPLETION','Officer asserted completion; citizen confirmation still required.')
            return {'work_order_id':order_id,'status':'COMPLETED','grievance_status':'AWAITING_CITIZEN'}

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

    @app.get('/api/officer/case-memory/{gid}')
    def officer_case_memory(gid:str,x_demo_admin_key: str | None=Header(None)):
        # Privacy-filtered lexical case lookup is a deliberate RAG seam.
        require_admin(x_demo_admin_key)
        with connect(path) as con:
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

    return app

app=create_app()