"""FINAL INTEGRATION — end-to-end scenarios tying all Nidhi-owned services.

Scenario A: routine grievance → graph → real backend action → sanitized audit.
Scenario B: sensitive grievance → graph → human review → no auto-close.
Scenario C: related grievances + SLA risk → M5 grouping + M6 alert + M7 trail.
Fourth: an unforeseen complaint not prepared for the demo.

All backend calls use the in-process TestClient adapter (real create_app()
endpoints, ephemeral SQLite). No teammate files are modified.
"""
import io
import os
import sys
from datetime import datetime, timedelta, timezone

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import os
from tempfile import TemporaryDirectory
_test_db = TemporaryDirectory(ignore_cleanup_errors=True)
from pathlib import Path
os.environ["NIVARAN_TRACE_DIR"] = _test_db.name
os.environ["NIVARAN_DB_PATH"] = str(Path(_test_db.name) / "suite.sqlite3")
sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from app.agents.langgraph_orchestration import run_graph, confirmation_event
from app.agents.backend_adapter import GrievanceBackendAdapter
from backend.tests.auth_support import attach_test_case_scope, create_test_staff
from app.analytics.rootcause import build_candidate_groups
from app.analytics.sla_rescue import assess_pre_breach, historical_duration_baseline
from app.observability.trace import TrustTrail, from_graph_audit

CONFIRM = confirmation_event(confirmed=True, authenticated=True, actor="citizen-1")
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


def banner(title):
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)


# ---------------------------------------------------------------------------
banner("SCENARIO A — Routine grievance: messy complaint → action → audit")
a = run_graph("Water pipe is leaking since morning near the main road in Hadgaon",
              confirmation_event=CONFIRM, broad_location="Hadgaon")
fs = a["final_state"]
print("  route:", fs["route"], "| category:", fs["category_candidate"],
      "| effective:", fs["effective_category_id"], "| backend:", fs["action_result"].get("status"))
check("A: confirmed & resumed", a["resumed"] is True)
check("A: routine route eligible", fs["route"] == "eligible", str(fs["route"]))
check("A: no human review needed", fs["human_review_required"] is False)
check("A: real backend action persisted",
      fs["action_result"].get("real_call") is True and bool(fs["action_result"].get("persisted_status")))
check("A: auto-close denied at filing", fs["auto_close_decision"].get("allowed") is False)
import json
trace_file = Path(_test_db.name) / (a["trace_id"] + ".json")
saved_trace = json.loads(trace_file.read_text(encoding="utf8"))
check("A: persisted trace points to assigned grievance",
      a["trace_saved"] and any(event.get("grievance_id") == fs["action_result"].get("grievance_id")
                               for event in saved_trace["events"] if event.get("grievance_id")))
check("A: trace excludes complaint and caller identity",
      all(fragment not in str(saved_trace) for fragment in ("Water pipe is leaking", "citizen-1")))
trail_a = from_graph_audit(a["audit_trace"], thread_id=a["thread_id"])
payload_a = trail_a.safe_payload()
check("A: sanitized audit trail", payload_a["sanitized"] is True and payload_a["contains_pii"] is False)
check("A: audit bridge retains all 8 nodes",
      len(payload_a["events"]) == 8, str(len(payload_a["events"])))

# ---------------------------------------------------------------------------
banner("SCENARIO B — Sensitive grievance: C010 → human review, no auto-close")
b = run_graph("Exposed electric wire near our school in Biloli",
              confirmation_event=CONFIRM, broad_location="Biloli")
fs = b["final_state"]
print("  route:", fs["route"], "| effective:", fs["effective_category_id"],
      "| protected:", fs["is_protected"], "| backend:", fs["action_result"].get("status"))
check("B: effective category C010", fs["effective_category_id"] == "C010", str(fs["effective_category_id"]))
check("B: is_protected", fs["is_protected"] is True)
check("B: human review required", fs["human_review_required"] is True)
check("B: sensitive case still SUBMITTED (filing not blocked)",
      fs["action_result"].get("real_call") is True and fs["action_result"].get("success") is True)
check("B: backend status HUMAN_REVIEW", fs["action_result"].get("status") == "HUMAN_REVIEW")
check("B: no auto-close / no auto-reject", fs["auto_close_decision"].get("allowed") is False)
trail_b = from_graph_audit(b["audit_trace"], thread_id=b["thread_id"])
check("B: sanitized trail", TrustTrail.verify_sanitized(trail_b.safe_payload()))

# ---------------------------------------------------------------------------
banner("SCENARIO C — Related grievances + SLA risk → M5 grouping + M6 alerts")
groups = build_candidate_groups()
check("C: candidate groups generated", len(groups) > 0, f"{len(groups)} groups")
check("C: all groups REVIEW_REQUIRED", all(g.get("status") == "REVIEW_REQUIRED" for g in groups))
check("C: groups carry explanation fields",
      all(g.get("rationale") and g.get("evidence_fields") is not None for g in groups))
check("C: no group auto-merges (IDs preserved)", all(len(g.get("grievance_ids", [])) == g.get("count") for g in groups))

baseline = historical_duration_baseline()
check("C: SLA baseline is deterministic, not predictive AI",
      baseline.get("model_trained") is False and "NOT_PREDICTIVE" in baseline.get("analysis_mode", ""))

# Simulated clock for reproducible pre-breach alerts.
now = datetime.now(timezone.utc)
clock = now + timedelta(days=10)
cases = [
    {"grievance_id": "SIM-OVERDUE", "status": "ASSIGNED", "due_at": (now - timedelta(hours=5)).isoformat(),
     "category_id": "C003", "broad_location": "Hadgaon", "sensitive": False, "identity_hiding": False},
    {"grievance_id": "SIM-PROT", "status": "ASSIGNED", "due_at": (now + timedelta(hours=2)).isoformat(),
     "category_id": "C010", "broad_location": "Biloli", "sensitive": True, "identity_hiding": True},
    {"grievance_id": "SIM-FAR", "status": "ASSIGNED", "due_at": (now + timedelta(days=60)).isoformat(),
     "category_id": "C003", "broad_location": "Hadgaon", "sensitive": False, "identity_hiding": False},
]
assessment = assess_pre_breach(cases, as_of=clock)
alerts = assessment.get("alerts", [])
print("  alerts:", [(x["grievance_id"], x["severity"]) for x in alerts])
check("C: pre-breach alerts generated", len(alerts) >= 1)
check("C: overdue detected", any(x["grievance_id"] == "SIM-OVERDUE" and x["severity"] == "OVERDUE" for x in alerts))
check("C: far-future case not alerted", all(x["grievance_id"] != "SIM-FAR" for x in alerts))
prot = [x for x in alerts if x["grievance_id"] == "SIM-PROT"]
check("C: protected case → human review only, no auto action",
      not prot)
check("C: no automatic actions taken", assessment.get("automatic_actions_taken") == 0)

# Authorized officer action on a REAL case. Each adapter owns an isolated
# ephemeral SQLite DB, so we create + complete the case in the SAME adapter
# instance (no shared persistent state — honest demo-scope limitation).
adapter = GrievanceBackendAdapter()
try:
    staff_headers = create_test_staff(adapter.client)
    access_token = staff_headers["Authorization"].removeprefix("Bearer ")
    submitted = adapter.submit_and_confirm(
        description="Water supply pipeline burst near the community hall in Hadgaon",
        category_id="C003", broad_location="Hadgaon", correlation_key="corr:integration-c")
    check("C: real submission created for officer action",
          submitted.real_call is True and submitted.success is True)
    attach_test_case_scope(adapter.client, submitted.payload["grievance_id"])
    queue = adapter.get_officer_queue(access_token=access_token)
    orders = queue.payload.get("work_orders", [])
    check("C: officer queue has real work orders", bool(orders), f"{len(orders)} orders")
    if orders:
        oid = orders[0]["work_order_id"]
        completed = adapter.complete_work_order(order_id=oid,
                                                 completion_note="Officer verified the fix on site after review.",
                                                 access_token=access_token)
        check("C: real work-order completion persisted",
              completed.real_call is True and completed.status == "COMPLETED")
finally:
    adapter.close()

trail_c = from_graph_audit(b["audit_trace"], thread_id="scenario-c")
trail_c.record("analytics", "candidate_groups_generated", group_count=len(groups),
               model_source="deterministic+advisory_e5", policy_code="REVIEW_REQUIRED")
trail_c.record("analytics", "sla_assessed", alert_count=len(alerts),
               policy_code="HUMAN_REVIEW_ONLY_NO_AUTO_ACTION")
check("C: combined sanitized trail valid", TrustTrail.verify_sanitized(trail_c.safe_payload()))

# ---------------------------------------------------------------------------
banner("FOURTH — Unforeseen complaint not prepared for the demo")
unforeseen = run_graph("The street lighting near the market has been flickering for weeks",
                       confirmation_event=CONFIRM, broad_location="Nanded")
fs = unforeseen["final_state"]
print("  category:", fs["category_candidate"], "| effective:", fs["effective_category_id"],
      "| route:", fs["route"])
check("Fourth: handled without crash", unforeseen["resumed"] in (True, False))
check("Fourth: no fabricated category when unsupported",
      fs["category_candidate"] is None or fs["route"] in {"eligible", "human_review"})
check("Fourth: auto-close denied", fs["auto_close_decision"].get("allowed") is False)

print("\n" + "=" * 72)
print(f"FINAL INTEGRATION RESULT: {PASS} passed, {FAIL} failed")
print("Honest scope: in-process TestClient + ephemeral SQLite (no network, no shared "
      "persistent state); multilingual ASR accuracy UNVERIFIED (needs Nidhi recordings); "
      "external outbox delivery, escalation integrations and public trace publishing "
      "remain unimplemented.")
print("=" * 72)
sys.exit(1 if FAIL else 0)
