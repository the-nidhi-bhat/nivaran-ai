"""Local-only tool called inside the authenticated confirmation transaction."""
from contextlib import closing
from datetime import datetime, timezone
import sqlite3
import time
from typing import TypedDict
from uuid import uuid4

from fastapi import HTTPException
from ..db import connect
from .. import prooflock_deadlines
from ..observability.local import trace


def configure_service(path):
    with closing(connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS simulated_routing_v1(
            work_order_id TEXT PRIMARY KEY REFERENCES work_orders(work_order_id),
            previous_queue TEXT NOT NULL, current_queue TEXT NOT NULL,
            verified_at TEXT)""")


def verified_service(con, order):
    return bool(order and con.execute("""
        SELECT 1 FROM simulated_routing_v1 r JOIN work_orders w USING(work_order_id)
        JOIN prooflock_verification_v1 v USING(work_order_id)
        JOIN grievances g USING(grievance_id)
        JOIN categories c ON c.category_id=g.effective_category_id
        WHERE w.work_order_id=? AND w.idempotency_key='initial-route:'||g.grievance_id
        AND c.subcategory='Complaint routed to wrong department'
        AND c.auto_resolution_allowed=1 AND c.identity_hiding=0 AND c.sensitive=0
        AND g.protected_disclosure_review=0 AND v.asserted_by='AI_SYSTEM'
        AND w.state='COMPLETED' AND w.officer_verified=0 AND w.completed_at=r.verified_at
        AND r.previous_queue='MISROUTED' AND r.current_queue=c.responsible_department_id
        AND r.current_queue=w.department_id AND g.department_id=w.department_id
    """, (order['work_order_id'],)).fetchone())


def correct_queue(con, gid, scope, days, requirements):
    department = _authorized_department(con, gid, scope)
    # Only exact, single-intent synthetic requests are supported. Model output
    # cannot expand the tool's remit or choose its destination.
    row = con.execute("""SELECT g.description_private, g.category_id FROM grievances g
        JOIN categories c ON c.category_id=g.category_id
        WHERE g.grievance_id=? AND g.category_source='CITIZEN_SELECTED'
        AND g.category_id=g.effective_category_id
        AND c.subcategory='Complaint routed to wrong department'""", (gid,)).fetchone()
    if not row or row[0].strip().casefold().rstrip('.') not in {
        'the grievance was assigned to the wrong department',
        'my complaint was routed to the wrong department',
        'मेरी शिकायत गलत विभाग को भेजी गई है।',
        'माझी तक्रार चुकीच्या विभागाला पाठवली आहे',
    } or prooflock_deadlines.effective_types(con, gid, row[1], requirements):
        return False
    order = con.execute("SELECT * FROM work_orders WHERE idempotency_key=?", ('initial-route:'+gid,)).fetchone()
    oid = order['work_order_id']
    note = 'SIMULATED routing correction from MISROUTED to ' + department + '. No physical repair.'
    prooflock_deadlines.validate_completion(con, order, note, requirements)
    stamp = datetime.now(timezone.utc).isoformat()
    con.execute("INSERT INTO simulated_routing_v1 VALUES(?,'MISROUTED','MISROUTED',NULL)", (oid,))
    con.execute("""UPDATE simulated_routing_v1 SET current_queue=?,verified_at=?
                   WHERE work_order_id=? AND current_queue='MISROUTED'""", (department, stamp, oid))
    con.execute("""UPDATE work_orders SET state='COMPLETED',completion_note=?,completed_at=?
                   WHERE work_order_id=? AND state='CREATED'""", (note, stamp, oid))
    prooflock_deadlines.record_assertion(con, oid, 'AI_SYSTEM', stamp, days)
    con.execute("UPDATE grievances SET status='AWAITING_CITIZEN' WHERE grievance_id=?", (gid,))
    if not verified_service(con, order) or not con.execute("""
        SELECT 1 FROM grievances JOIN work_orders USING(grievance_id)
        WHERE work_order_id=? AND completion_note=? AND status='AWAITING_CITIZEN'
    """, (oid, note)).fetchone():
        raise HTTPException(409, 'Simulated routing verification failed')
    return True


class DispatchState(TypedDict, total=False):
    authorized: bool
    created: bool


def dispatch(con, gid, scope, service=None):
    """Run only in the owner-authorized transaction, never from a saved graph.

    The database and validated scope live in invocation-local closures. A graph
    checkpoint, browser field or model suggestion cannot supply either one.
    """
    if not con.in_transaction or not scope:
        raise HTTPException(409, "Confirmation transaction and jurisdiction required")

    def authorize(_state: DispatchState):
        _authorized_department(con, gid, scope)
        trace("action_plan", {"actor":"AI_SYSTEM", "tool_name":"routing_correction" if service else "initial_work_order",
                              "authorization_outcome":"allowed"})
        return {"authorized": True}

    def action_node(state: DispatchState):
        if not state.get("authorized"):
            raise HTTPException(409, "Routine dispatch was not authorized")
        return {"created": _dispatch_with_retry(con, gid, scope, service=service)}

    try:
        from langgraph.graph import END, START, StateGraph
    except ModuleNotFoundError as exc:
        if exc.name != "langgraph":
            raise
        return action_node(authorize({}))["created"], "local"

    # Never attach a checkpointer to a transaction-bound tool. An entire
    # confirmation can be retried after rollback, never a detached write.
    graph = StateGraph(DispatchState)
    graph.add_node("authorize", authorize)
    graph.add_node("dispatch", action_node)
    graph.add_edge(START, "authorize")
    graph.add_edge("authorize", "dispatch")
    graph.add_edge("dispatch", END)
    result = graph.compile().invoke({"authorized": False})
    return result["created"], "langgraph"


def _dispatch_with_retry(con, gid, scope, service=None):
    if not con.in_transaction or not scope:
        raise HTTPException(409, "Confirmation transaction and jurisdiction required")
    for attempt in range(3):
        con.execute("SAVEPOINT routine_dispatch")
        try:
            created = _create_verified(con, gid, scope)
            if service and created:
                correct_queue(con, gid, scope, *service)
        except sqlite3.OperationalError as exc:
            if not con.in_transaction or getattr(exc, "sqlite_errorcode", None) not in (
                sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED,
            ):
                raise
            con.execute("ROLLBACK TO routine_dispatch")
            con.execute("RELEASE routine_dispatch")
            if attempt == 2:
                raise HTTPException(503, "Dispatch unavailable. Retry confirmation.") from exc
            trace("tool_retry", {"component": "policy", "tool_name": "routine_dispatch", "attempt": attempt + 1})
            time.sleep(0.01 * (attempt + 1))
        else:
            con.execute("RELEASE routine_dispatch")
            return created


def _authorized_department(con, gid, scope):
    row = con.execute("""
        SELECT g.department_id, a.region_code, a.district_code, a.subdistrict_code, a.locality_code
        FROM grievances g JOIN grievance_authorization a USING(grievance_id)
        JOIN categories c ON c.category_id = g.effective_category_id
        WHERE g.grievance_id=? AND g.status='ASSIGNED' AND g.confirmed_at IS NOT NULL
          AND g.protected_disclosure_review=0 AND c.sensitive=0 AND c.identity_hiding=0
          AND c.auto_resolution_allowed=1 AND g.department_id=c.responsible_department_id
    """, (gid,)).fetchone()
    if not row or any(row[k] != scope.get(k) for k in row.keys() if k != "department_id"):
        raise HTTPException(409, "Routine action is outside confirmed scope")
    return row["department_id"]


def _create_verified(con, gid, scope):
    department = _authorized_department(con, gid, scope)
    key = f"initial-route:{gid}"
    inserted = con.execute("""
        INSERT INTO work_orders(work_order_id, grievance_id, department_id, state, idempotency_key, created_at)
        VALUES (?, ?, ?, 'CREATED', ?, ?) ON CONFLICT(idempotency_key) DO NOTHING
    """, (str(uuid4()), gid, department, key, datetime.now(timezone.utc).isoformat()))
    verified = con.execute("""
        SELECT 1 FROM work_orders WHERE idempotency_key=? AND grievance_id=?
          AND department_id=? AND state='CREATED' AND completed_at IS NULL
    """, (key, gid, department)).fetchone()
    if not verified:
        raise HTTPException(409, "Routine work order verification failed")
    return inserted.rowcount == 1
