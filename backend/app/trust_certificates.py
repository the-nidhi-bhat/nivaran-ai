"""Case-scoped decision certificates; the local hash chain has no external anchor."""
from contextlib import closing
from hashlib import sha256
import json
from fastapi import APIRouter, Depends, HTTPException, Request
from .authorization import Actor, get_actor, require_case_access
from .db import connect
from .operations import _case
from .observability.trace import TrustTrail

router = APIRouter(prefix="/api/trust", tags=["trust trail"])


def configure(path):
    with closing(connect(path)) as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS trust_certificates_v1(
            seq INTEGER PRIMARY KEY, gid TEXT NOT NULL REFERENCES grievances(grievance_id),
            payload TEXT NOT NULL, previous TEXT NOT NULL, digest TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS trust_ai_v1(event TEXT PRIMARY KEY REFERENCES audit_events(event_id),
            correlation TEXT NOT NULL,model TEXT NOT NULL,confidence REAL NOT NULL,evidence TEXT NOT NULL,
            authorization TEXT NOT NULL,outcome TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS trust_ai_no_update BEFORE UPDATE ON trust_ai_v1
            BEGIN SELECT RAISE(ABORT,'append-only AI decision'); END;
        CREATE TRIGGER IF NOT EXISTS trust_ai_no_delete BEFORE DELETE ON trust_ai_v1
            BEGIN SELECT RAISE(ABORT,'append-only AI decision'); END;
        CREATE INDEX IF NOT EXISTS trust_case_v1 ON trust_certificates_v1(gid,seq);
        CREATE TRIGGER IF NOT EXISTS trust_capture_v1 AFTER INSERT ON audit_events BEGIN
            INSERT INTO trust_certificates_v1(gid,payload,previous,digest)
            SELECT NEW.grievance_id,payload,previous,nivaran_sha256(previous || payload) FROM
            (SELECT json_object('event_id',NEW.event_id,'grievance_id',NEW.grievance_id,
                'actor',NEW.actor,'action',NEW.action,'rule',NEW.rule_code,'at',NEW.created_at,
                'work_order_id',(SELECT work_order_id FROM work_orders WHERE grievance_id=NEW.grievance_id ORDER BY rowid DESC LIMIT 1),
                'policy_version',coalesce((SELECT policy_version_id FROM grievance_policy_snapshots WHERE grievance_id=NEW.grievance_id),'CATEGORY_MASTER')
            ) AS payload, coalesce((SELECT digest FROM trust_certificates_v1 WHERE gid=NEW.grievance_id ORDER BY seq DESC LIMIT 1),'') AS previous);
        END;
        CREATE TRIGGER IF NOT EXISTS trust_no_update_v1 BEFORE UPDATE ON trust_certificates_v1
            BEGIN SELECT RAISE(ABORT,'append-only decision ledger'); END;
        CREATE TRIGGER IF NOT EXISTS trust_no_delete_v1 BEFORE DELETE ON trust_certificates_v1
            BEGIN SELECT RAISE(ABORT,'append-only decision ledger'); END;
        """)


@router.get("/cases/{gid}")
def trail(gid: str, request: Request, actor: Actor = Depends(get_actor)):
    with closing(connect(request.app.state.db_path)) as con:
        case = _case(con, gid)
        if not case:
            raise HTTPException(404, "Case not found")
        protected = bool(
            case["sensitive"] or case["identity_hiding"]
            or case["protected_disclosure_review"]
        )
        delegated = actor.role in {"officer","regional_admin"} and protected
        require_case_access(actor, case, "review.read" if delegated else "read")
        previous, valid, events = "", True, []
        for row in con.execute("SELECT * FROM trust_certificates_v1 WHERE gid=? ORDER BY seq", (gid,)):
            valid = valid and row["previous"] == previous and sha256((previous + row["payload"]).encode()).hexdigest() == row["digest"]
            previous = row["digest"]
            event = json.loads(row["payload"])
            attribution = event.pop("actor")
            role = None
            if attribution.startswith("USER:"):
                role = con.execute("SELECT role FROM users WHERE user_id=?", (attribution[5:],)).fetchone()
            event["actor_role"] = role[0] if role else (
                attribution if attribution in {"CITIZEN","POLICY_ENGINE","AI_ADVISOR","AI_SYSTEM","AGENT"} else "STAFF_OR_SYSTEM")
            if actor.role in {"officer","regional_admin"} and not protected:
                event["actor"] = attribution
            if event["action"] in {"HUMAN_APPROVED_CLOSURE","REVIEW_APPROVED","REVIEW_REJECTED","REVIEW_ESCALATED"}:
                event["human_review"] = True
            if actor.role == "auditor" and protected:
                event.pop("work_order_id", None)
            ai = con.execute("SELECT model,confidence,authorization,outcome FROM trust_ai_v1 WHERE event=?",
                             (event["event_id"],)).fetchone()
            if ai:
                event["advisory_decision"] = dict(ai)
            events.append(event)
        return {"events": events, "chain_valid": valid, "head": previous}


def public_observability_summary(payload):
    """Provider adapter exports counts only after the existing M7 sanitizer accepts the trace."""
    if not TrustTrail.verify_sanitized(payload):
        raise ValueError("Unsanitized trace")
    return {"schema_version": 1, "event_count": len(payload["events"])}


def record_ai_decision(con, gid, correlation_id, model_id, confidence, evidence_ids,
                       authorization, outcome, policy_code):
    """In-process M7 hook. Caller owns the case transaction and authorization."""
    from datetime import datetime, timezone
    from uuid import UUID, uuid4
    import re
    UUID(correlation_id)
    if (not re.fullmatch(r"[A-Za-z0-9._/-]{1,80}", model_id)
            or not re.fullmatch(r"[A-Z0-9_]{1,64}", policy_code)
            or not 0 <= confidence <= 1 or authorization not in {"allowed", "denied"}
            or outcome not in {"succeeded", "failed", "skipped"}
            or len(evidence_ids) > 10):
        raise ValueError("Invalid structured decision")
    for ref in evidence_ids:
        if not con.execute("SELECT 1 FROM citizen_evidence WHERE grievance_id=? AND evidence_id=?",
                           (gid, ref)).fetchone():
            raise ValueError("Unknown case evidence")
    event = str(uuid4())
    con.execute("INSERT INTO audit_events VALUES(?,?,?,?,?,?,?)", (
        event, gid, "AI_ADVISOR", "AI_DECISION", policy_code, "Advisory tool decision recorded",
        datetime.now(timezone.utc).isoformat()))
    con.execute("INSERT INTO trust_ai_v1 VALUES(?,?,?,?,?,?,?)",
                (event, correlation_id, model_id, confidence, json.dumps(evidence_ids), authorization, outcome))
    return event
