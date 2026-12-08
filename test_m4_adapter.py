"""M4 — real authorized backend adapter tests (TestClient, real create_app())."""
import os
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import os
from tempfile import TemporaryDirectory
_test_db = TemporaryDirectory(ignore_cleanup_errors=True)
from pathlib import Path
os.environ["NIVARAN_DB_PATH"] = str(Path(_test_db.name) / "suite.sqlite3")
sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.agents.backend_adapter import GrievanceBackendAdapter
from backend.tests.auth_support import attach_test_case_scope, create_test_staff

PASS = 0
FAIL = 0


def check(label, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  [PASS] {label}" + (f" — {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  [FAIL] {label}" + (f" — {detail}" if detail else ""))


def find_work_order(ack, adapter, grievance_id, access_token):
    """Read real queue rows and return a work order id for the given grievance."""
    q = adapter.get_officer_queue(access_token=access_token)
    rows = q.payload.get("work_orders", []) or []
    for row in rows:
        if row.get("grievance_id") == grievance_id or \
           row.get("idempotency_key") == f"initial-route:{grievance_id}":
            return row.get("work_order_id") or row.get("id") or row.get("work_order")
    return None


print("=" * 70)
print("M4 AUTHORIZED BACKEND ADAPTER — REAL ENDPOINT TESTS")
print("(in-process TestClient driving real create_app() + ephemeral SQLite)")
print("=" * 70)

adapter = GrievanceBackendAdapter()
try:
    staff_headers = create_test_staff(adapter.client)
    access_token = staff_headers["Authorization"].removeprefix("Bearer ")
    # --- 1. Real submission creates a real work order for a routine case ---
    print("\n### Real submission + confirmation (routine water C003) ###")
    sub = adapter.submit_and_confirm(
        description="The water supply pipe has been leaking near the main road",
        category_id="C003",
        broad_location="Hadgaon",
        correlation_key="corr:m4-test-1",
    )
    check("Submission is a real call", sub.real_call is True)
    check("Submission persisted", sub.success is True, f"status={sub.status}")
    check("Status ASSIGNED (non-human-review)", sub.status == "ASSIGNED", sub.status)
    gid = sub.payload.get("grievance_id")
    attach_test_case_scope(adapter.client, gid)
    check("Grievance id present", bool(gid), str(gid))

    # --- 2. Officer queue (real persisted rows) ---
    print("\n### Officer queue ###")
    q = adapter.get_officer_queue(access_token=access_token)
    check("Queue real call", q.real_call is True)
    check("Queue success", q.success is True, q.status)
    check("Queue has cases", q.payload.get("case_count", 0) >= 1,
          str(q.payload.get("case_count")))
    check("Queue has work orders", q.payload.get("work_order_count", 0) >= 1,
          str(q.payload.get("work_order_count")))

    # --- 3. Complete a real work order (real persistence + read-back) ---
    print("\n### Complete work order (real state change) ###")
    order_id = find_work_order(q, adapter, gid, access_token) or "unknown"
    check("Work order id discovered", order_id != "unknown", str(order_id))
    comp = adapter.complete_work_order(
        order_id=order_id,
        completion_note="Water pipeline repair completed and verified by officer.",
        access_token=access_token,
    )
    check("Complete real call", comp.real_call is True)
    check("Complete persisted", comp.success is True, f"status={comp.status}")
    check("Complete status COMPLETED", comp.status == "COMPLETED", comp.status)

    # Repeat completion must be refused (409 → ALREADY_COMPLETED)
    comp2 = adapter.complete_work_order(
        order_id=order_id,
        completion_note="Water pipeline repair completed and verified by officer.",
        access_token=access_token,
    )
    check("Repeat completion remains idempotent",
          comp2.success is True and comp2.status == "COMPLETED", comp2.status)

    # --- 4. Feedback (real) ---
    print("\n### Citizen feedback (real) ###")
    # Need a citizen token: create a fresh draft and confirm it.
    sub2 = adapter.submit_and_confirm(
        description="Road side drain is blocked and overflowing in the locality",
        category_id="C003",
        broad_location="Hadgaon",
        correlation_key="corr:m4-test-2",
    )
    # Obtain token for feedback: draft via client (adapter helper does not expose it).
    d = adapter.client.post("/api/grievances", json={
        "description": "Garbage has not been collected for many days near the market",
        "category_id": "C003", "broad_location": "Hadgaon",
    }).json()
    attach_test_case_scope(adapter.client, d["grievance_id"])
    # Confirm first — feedback is 409 on a DRAFT.
    adapter.client.post(f"/api/grievances/{d['grievance_id']}/confirm",
                        json={"citizen_token": d["citizen_token"]})
    fb = adapter.submit_feedback(
        grievance_id=d["grievance_id"],
        citizen_token=d["citizen_token"],
        fixed=False,
        note="Problem still not resolved.",
    )
    check("Feedback real call", fb.real_call is True)
    check("Feedback accepted", fb.success is True, f"status={fb.status}")
    check("Dispute reopens and reads back REOPENED",
          fb.status == "REOPENED" and fb.payload.get("persisted_status") == "REOPENED",
          f"status={fb.status} persisted={fb.payload.get('persisted_status')}")

    # fixed=True on an unresolved dispute must disclose HUMAN_REVIEW, not fake
    # a closure; the read-back must confirm the same persisted state.
    fb_review = adapter.submit_feedback(
        grievance_id=d["grievance_id"],
        citizen_token=d["citizen_token"],
        fixed=True,
        note="Follow-up says the issue may be resolved.",
    )
    check("Fixed feedback discloses HUMAN_REVIEW",
          fb_review.success is True and fb_review.status == "HUMAN_REVIEW",
          f"status={fb_review.status}")
    check("HUMAN_REVIEW read back",
          fb_review.payload.get("persisted_status") == "HUMAN_REVIEW",
          str(fb_review.payload.get("persisted_status")))

    # A fully evidenced resolution must read back CLOSED.
    d_closed = adapter.client.post("/api/grievances", json={
        "description": "Streetlight near the school gate is not working at night",
        "category_id": "C003", "broad_location": "Hadgaon",
    }).json()
    attach_test_case_scope(adapter.client, d_closed["grievance_id"])
    adapter.client.post(f"/api/grievances/{d_closed['grievance_id']}/confirm",
                        json={"citizen_token": d_closed["citizen_token"]})
    closed_queue = adapter.get_officer_queue(access_token=access_token)
    closed_order = None
    for row in closed_queue.payload.get("work_orders", []) or []:
        if row.get("grievance_id") == d_closed["grievance_id"]:
            closed_order = row.get("work_order_id")
            break
    check("Closure test work order discovered", bool(closed_order), str(closed_order))
    closed_completion = adapter.complete_work_order(
        order_id=closed_order or "unknown",
        completion_note="Streetlight repaired and verified by officer.",
        access_token=access_token,
    )
    check("Closure test work order completed", closed_completion.success is True,
          closed_completion.status)
    fb_closed = adapter.submit_feedback(
        grievance_id=d_closed["grievance_id"],
        citizen_token=d_closed["citizen_token"],
        fixed=True,
        note="Citizen confirms the streetlight is fixed.",
    )
    check("Evidenced fixed feedback closes",
          fb_closed.success is True and fb_closed.status == "CLOSED",
          f"status={fb_closed.status}")
    check("CLOSED read back", fb_closed.payload.get("persisted_status") == "CLOSED",
          str(fb_closed.payload.get("persisted_status")))

    # A POST 2xx with a wrong read-back status must not be claimed as success.
    orig_get = adapter.client.get
    adapter.client.get = lambda *a, **k: type("R", (), {
        "status_code": 200, "json": lambda self: {"status": "ASSIGNED"},
    })()
    try:
        fb_mismatch = adapter.submit_feedback(
            grievance_id=d["grievance_id"],
            citizen_token=d["citizen_token"],
            fixed=False,
            note="Still not resolved.",
        )
    finally:
        adapter.client.get = orig_get
    check("Feedback read-back mismatch not claimed as success",
          fb_mismatch.success is False and fb_mismatch.status == "READBACK_MISMATCH",
          f"success={fb_mismatch.success} status={fb_mismatch.status}")

    # --- 5. Audit log (real) ---
    print("\n### Officer audit (real) ###")
    audit = adapter.get_audit(access_token=access_token)
    check("Audit real call", audit.real_call is True)
    check("Audit has events", audit.payload.get("event_count", 0) >= 1,
          str(audit.payload.get("event_count")))

    # --- 6. Insights (real deterministic baselines) ---
    print("\n### Officer insights (deterministic) ###")
    ins = adapter.get_insights(access_token=access_token, simulate_days_ahead=0)
    check("Insights real call", ins.real_call is True)
    check("Insights success", ins.success is True, ins.status)
    check("Insights payload has incident_groups",
          "incident_groups" in ins.payload, str(ins.payload))

    # --- 7. Invalid session denial ---
    print("\n### Invalid session denial ###")
    denied = adapter.get_officer_queue(access_token="not-a-valid-session")
    check("Invalid session denied", denied.status == "DENIED", denied.status)
    check("Denial is a real call", denied.real_call is True)
finally:
    adapter.close()

# --- 8. Offline labelling ---
print("\n### Offline backend labelling ###")
offline = GrievanceBackendAdapter(offline=True)
try:
    o = offline.get_officer_queue(access_token=access_token)
finally:
    offline.close()
check("Offline not a real call", o.real_call is False)
check("Offline reports failure", o.success is False)
check("Offline labelled", o.error == "BACKEND_UNAVAILABLE_OFFLINE", str(o.error))

print("\n" + "=" * 70)
print(f"RESULT: {PASS} passed, {FAIL} failed")
print("=" * 70)
sys.exit(1 if FAIL else 0)
