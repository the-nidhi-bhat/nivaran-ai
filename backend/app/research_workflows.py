"""Read-only policy exercises and case-state replay for local synthetic demonstrations."""
from contextlib import closing
from typing import Literal
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from .authorization import Actor, get_actor, require_roles
from .db import connect
from .operations import _case_action
from .policy import CategoryPolicy, ClosureEvidence, evaluate_auto_close, requires_human_review

router = APIRouter(prefix="/api/research", tags=["research"])
TEXT = {
 "DRAFT": ("Review your draft and confirm to submit.", "मसौदा जाँचें और जमा करने की पुष्टि करें।", "मसुदा तपासा आणि सादर करण्याची पुष्टी करा."),
 "ASSIGNED": ("The department has your case. Work is pending.", "विभाग को शिकायत मिली है। काम बाकी है।", "विभागाला तक्रार मिळाली आहे. काम बाकी आहे."),
 "HUMAN_REVIEW": ("A reviewer must check your case.", "अधिकारी आपकी शिकायत जाँचेंगे।", "अधिकारी तुमची तक्रार तपासतील."),
 "AWAITING_CITIZEN": ("Please check the work and tell us whether it is fixed.", "काम जाँचें और बताएं कि समस्या हल हुई है या नहीं।", "काम तपासा आणि समस्या सुटली का ते सांगा."),
 "REOPENED": ("Your dispute is open for follow-up.", "आपकी आपत्ति पर आगे जाँच होगी।", "तुमच्या आक्षेपाची पुढील तपासणी होईल."),
 "PARTIALLY_RESOLVED": ("More work is needed. Your case remains open.", "और काम बाकी है। शिकायत खुली है।", "आणखी काम बाकी आहे. तक्रार उघडी आहे."),
 "CLOSED": ("Your case is closed.", "आपकी शिकायत बंद है।", "तुमची तक्रार बंद आहे."),
}


def configure(path):
    with closing(connect(path)) as con:
        con.executescript("""CREATE TABLE IF NOT EXISTS research_transitions_v1(
            seq INTEGER PRIMARY KEY,gid TEXT NOT NULL REFERENCES grievances(grievance_id),
            before_state TEXT,after_state TEXT NOT NULL,at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS research_case_v1 ON research_transitions_v1(gid,seq);
            CREATE TRIGGER IF NOT EXISTS research_created_v1 AFTER INSERT ON grievances BEGIN
              INSERT INTO research_transitions_v1(gid,after_state,at) VALUES(NEW.grievance_id,NEW.status,NEW.created_at);
            END;
            CREATE TRIGGER IF NOT EXISTS research_changed_v1 AFTER UPDATE OF status ON grievances WHEN OLD.status<>NEW.status BEGIN
              INSERT INTO research_transitions_v1(gid,before_state,after_state,at)
              VALUES(NEW.grievance_id,OLD.status,NEW.status,strftime('%Y-%m-%dT%H:%M:%fZ','now'));
            END;""")


class Scenario(BaseModel):
    category_id: str = Field(max_length=32)
    confidence: float = Field(ge=0, le=1)
    completed: bool = False
    officer_verified: bool = False
    citizen_verified: bool = False
    disputed: bool = False


@router.post("/policy-simulation")
def simulate(body: Scenario, request: Request, actor: Actor = Depends(get_actor)):
    require_roles(actor, "officer", "regional_admin", "auditor")
    with closing(connect(request.app.state.db_path)) as con:
        con.execute("PRAGMA query_only=ON")
        row = con.execute("SELECT category_id,sensitive,identity_hiding,auto_resolution_allowed FROM categories WHERE category_id=?",
                          (body.category_id,)).fetchone()
    policy = CategoryPolicy(*row) if row else None
    routing = requires_human_review(policy, body.confidence)
    closure = evaluate_auto_close(policy, ClosureEvidence(body.completed, body.officer_verified, body.citizen_verified, body.disputed), body.confidence)
    return {"simulation": True, "routing_rule": routing.rule, "closure_rule": closure.rule, "closure_allowed": closure.allowed,
            "explanation": closure.reason}


@router.get("/cases/{gid}/replay")
def replay(gid: str, request: Request, language: Literal["en","hi","mr"]="en", actor: Actor = Depends(get_actor)):
    with closing(connect(request.app.state.db_path)) as con:
        con.execute("PRAGMA query_only=ON")
        case = _case_action(con, actor, gid, "read")
        rows = [dict(row) for row in con.execute("SELECT seq,before_state,after_state,at FROM research_transitions_v1 WHERE gid=? ORDER BY seq",(gid,))]
    return {"grievance_id": gid, "status": case["status"], "history_from_creation": bool(rows and rows[0]["before_state"] is None),
            "events": rows, "next_step": TEXT[case["status"]][("en","hi","mr").index(language)],
            "shadow_metrics": {"reopens_observed": sum(r["after_state"] == "REOPENED" for r in rows),
                               "transitions_observed": len(rows)}}
