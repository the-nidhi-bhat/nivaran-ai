"""M5 Rootcause Radar + M6 SLA Rescue + M7 Trust Trail tests (Nidhi-owned).

All services are built on pure teammate insights functions; no teammate file is
edited, no model accuracy is fabricated, no PII/secrets enter traces.
"""
import io
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, r"C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai\backend")

from app.analytics.rootcause import build_candidate_groups, _load_history
from app.analytics.sla_rescue import assess_pre_breach, historical_duration_baseline
from app.observability.trace import TrustTrail, from_graph_audit, TraceEvent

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


print("=" * 70)
print("M5 / M6 / M7 — ANALYTICS & OBSERVABILITY TESTS")
print("=" * 70)

# ---------------------------------------------------------------------------
print("\n### M5 — Rootcause Radar candidate grouping ###")
groups = build_candidate_groups()
print("  candidate groups:", len(groups))
check("Candidate groups produced", isinstance(groups, list) and len(groups) >= 1,
      f"count={len(groups)}")
real_ids = {r["grievance_id"] for r in _load_history()}
all_ids = [i for g in groups for i in g.get("grievance_ids", [])]
check("No invented/merged grievance IDs (all from source history)",
      len(all_ids) > 0 and all(i in real_ids for i in all_ids),
      f"total ids={len(all_ids)} all_from_source={all(i in real_ids for i in all_ids)}")
check("All groups REVIEW_REQUIRED",
      all(g.get("status") == "REVIEW_REQUIRED" for g in groups))
check("Candidate keys namespaced 'CATEGORY:location'",
      all(str(g.get("candidate_key", "")).split(":")[0] == g.get("category_id") for g in groups))
check("Explanation rationale present",
      all(g.get("rationale") or g.get("reason") for g in groups))
check("Evidence fields present", all("evidence_fields" in g for g in groups))
check("Advisory semantic cosine is advisory-only",
      all(isinstance(g.get("semantic_max_cosine"), (int, float, type(None))) for g in groups))
# Protected cases never appear in candidates
protected_ids = {"GRV-00063"}  # sanity: we validate via flags below, not hardcoded policy
check("No group auto-closes cases",
      all("auto_close" not in str(g).lower() for g in groups))

# Custom cases exercise protected skip + false-positive near miss
cases = [
    {"grievance_id": "A1", "status": "ASSIGNED", "identity_hiding": False, "sensitive": False,
     "category_id": "C003", "broad_location": "  Hadgaon ", "submission_date": "2025-07-17"},
    {"grievance_id": "A2", "status": "IN_PROGRESS", "identity_hiding": False, "sensitive": False,
     "category_id": "C003", "broad_location": "hadgaon", "submission_date": "2025-07-18"},
    {"grievance_id": "A3", "status": "ASSIGNED", "identity_hiding": False, "sensitive": False,
     "category_id": "C003", "broad_location": "Biloli", "submission_date": "2025-07-18"},
    {"grievance_id": "P1", "status": "ASSIGNED", "identity_hiding": True, "sensitive": True,
     "category_id": "C010", "broad_location": "Hadgaon", "submission_date": "2025-07-18"},
]
custom = build_candidate_groups(cases)
joined = str(custom)
check("Protected case excluded from candidates", "P1" not in joined, joined[:200])
custom_ids = [i for g in custom for i in g.get("grievance_ids", [])]
check("Near-miss different locality not merged into Hadgaon group",
      not any("A3" in g.get("grievance_ids", []) and "A1" in g.get("grievance_ids", [])
              for g in custom))

# ---------------------------------------------------------------------------
print("\n### M6 — SLA Rescue baseline & pre-breach (simulated clock) ###")
baseline = historical_duration_baseline()
print("  baseline keys:", sorted(baseline.keys()))
check("Baseline labelled deterministic-not-predictive",
      "DETERMINISTIC" in str(baseline.get("label", "")).upper()
      or baseline.get("model_trained") is False, str(baseline))
check("Baseline model_trained False", baseline.get("model_trained") is False)

now = datetime(2025, 7, 20, 12, 0, tzinfo=timezone.utc)
sla_cases = [
    {"grievance_id": "OVER1", "status": "ASSIGNED", "identity_hiding": False,
     "sensitive": False, "category_id": "C003", "broad_location": "Hadgaon",
     "due_at": (now - timedelta(hours=6)).isoformat()},
    {"grievance_id": "SOON1", "status": "IN_PROGRESS", "identity_hiding": False,
     "sensitive": False, "category_id": "C003", "broad_location": "Hadgaon",
     "due_at": (now + timedelta(hours=8)).isoformat()},
    {"grievance_id": "PROT1", "status": "ASSIGNED", "identity_hiding": True,
     "sensitive": True, "category_id": "C010", "broad_location": "Biloli",
     "due_at": (now + timedelta(hours=4)).isoformat()},
    {"grievance_id": "FAR1", "status": "ASSIGNED", "identity_hiding": False,
     "sensitive": False, "category_id": "C003", "broad_location": "Hadgaon",
     "due_at": (now + timedelta(days=10)).isoformat()},
]
result = assess_pre_breach(sla_cases, as_of=now)
alerts = result.get("alerts", [])
print("  alert count:", len(alerts), "| automatic_actions_taken:", result.get("automatic_actions_taken"))
check("OVERDUE alert generated", any(a.get("severity") == "OVERDUE" for a in alerts))
check("DUE_SOON alert generated", any(a.get("severity") == "DUE_SOON" for a in alerts))
check("Far-future case not alerted", not any(a.get("grievance_id") == "FAR1" for a in alerts))
check("No automatic actions taken", result.get("automatic_actions_taken") == 0)
check("Deterministic baseline basis",
      all("deterministic" in str(a.get("basis", "")).lower() for a in alerts))
prot_alert = next((a for a in alerts if a.get("grievance_id") == "PROT1"), None)
check("Protected case → human review only, no auto action",
      prot_alert is not None and "HUMAN_REVIEW" in str(prot_alert.get("action") or prot_alert.get("rule")),
      str(prot_alert))
check("Audit fields present on all alerts (allowlisted/plain)",
      bool(alerts) and all(isinstance(a.get("audit_fields"), list) for a in alerts))

# ---------------------------------------------------------------------------
print("\n### M7 — Trust Trail sanitization & bridge ###")
trail = TrustTrail(thread_id="thread-1")
trail.record("intake", "draft", category_suggestion="C003", retrieval_ids=["GRV-1"],
             citizen_token="SECRET-TOKEN", raw_description="sensitive private text",
             note="a" * 200, nested_dict={"pii": "should be dropped"})
payload = trail.safe_payload()
blob = str(payload)
print("  events:", len(payload.get("events", [])))
check("sanitized flag True", payload.get("sanitized") is True)
check("contains_pii flag False", payload.get("contains_pii") is False)
check("No secret token in payload", "SECRET-TOKEN" not in blob)
check("No raw private description in payload", "sensitive private text" not in blob)
check("Overlong string capped at 80", "a" * 81 not in blob)
check("Nested dict dropped", "should be dropped" not in blob)
check("verify_sanitized accepts own payload", TrustTrail.verify_sanitized(payload) is True)
check("verify_sanitized rejects out-of-allowlist key",
      TrustTrail.verify_sanitized({"events": [{"node": "x", "evil_key": "y"}]}) is False)

# Bridge from graph audit trace
bridge_events = [
    {"node": "intake", "action": "structured_draft_generated", "candidate_category_id": "C003",
     "raw_description": "private", "citizen_token": "SECRET"},
    {"node": "policy_gate", "action": "policy_evaluated", "policy_rule": "SENSITIVE_HUMAN_ONLY",
     "human_review": True},
]
bridged = from_graph_audit(bridge_events, thread_id="t2")
bpayload = bridged.safe_payload()
check("Graph audit bridge produces sanitized payload", bpayload.get("sanitized") is True)
check("Bridge strips PII", "SECRET" not in str(bpayload) and "private" not in str(bpayload))

with tempfile.TemporaryDirectory(prefix="nivaran-m7-") as td:
    path = os.path.join(td, "trace.json")
    trail.export_json(path)
    check("export_json writes local artifact", os.path.exists(path) and os.path.getsize(path) > 0)

print("\n" + "=" * 70)
print(f"RESULT: {PASS} passed, {FAIL} failed")
print("=" * 70)
sys.exit(1 if FAIL else 0)
