"""Local-only tool called inside the authenticated confirmation transaction."""
from datetime import datetime, timezone
import sqlite3
import time
from typing import TypedDict
from uuid import uuid4

from fastapi import HTTPException


class DispatchState(TypedDict, total=False):
    authorized: bool
    created: bool


def dispatch(con, gid, scope):
    """Run only in the owner-authorized transaction, never from a saved graph.

    The database and validated scope live in invocation-local closures. A graph
    checkpoint, browser field or model suggestion cannot supply either one.
    """
    if not con.in_transaction or not scope:
        raise HTTPException(409, "Confirmation transaction and jurisdiction required")

    def authorize(_state: DispatchState):
        _authorized_department(con, gid, scope)
        return {"authorized": True}

    def action_node(state: DispatchState):
        if not state.get("authorized"):
            raise HTTPException(409, "Routine dispatch was not authorized")
        return {"created": _dispatch_with_retry(con, gid, scope)}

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


def _dispatch_with_retry(con, gid, scope):
    if not con.in_transaction or not scope:
        raise HTTPException(409, "Confirmation transaction and jurisdiction required")
    for attempt in range(3):
        con.execute("SAVEPOINT routine_dispatch")
        try:
            created = _create_verified(con, gid, scope)
        except sqlite3.OperationalError as exc:
            if not con.in_transaction or getattr(exc, "sqlite_errorcode", None) not in (
                sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED,
            ):
                raise
            con.execute("ROLLBACK TO routine_dispatch")
            con.execute("RELEASE routine_dispatch")
            if attempt == 2:
                raise HTTPException(503, "Dispatch unavailable. Retry confirmation.") from exc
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
