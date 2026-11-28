"""Capture real LangGraph execution traces (proof artifact)."""
import sys, io, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, r"C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai\backend")
from app.agents.langgraph_orchestration import run_graph, confirmation_event

CONFIRM = confirmation_event(confirmed=True, authenticated=True, actor='citizen-1')

for label, desc, loc in [
    ("FLOW A - ROUTINE", "The water supply pipe has been leaking near the main road", "Hadgaon"),
    ("FLOW B - SENSITIVE", "Exposed electric wire near our school", "Biloli"),
]:
    print("=" * 76)
    print(label)
    print("=" * 76)
    r = run_graph(desc, broad_location=loc, confirmation_event=CONFIRM)
    print("paused_at:", r["paused_at"], "| resumed:", r["resumed"])
    print("\nFINAL STATE:")
    print(json.dumps(r["final_state"], indent=2, ensure_ascii=False, default=str))
    print("\nAUDIT TRACE (real node transitions):")
    for i, e in enumerate(r["audit_trace"], 1):
        print(f"  {i:2d}. {json.dumps(e, ensure_ascii=False, default=str)}")
    print()

print("=" * 76)
print("FLOW C - AMBIGUOUS (no explicit confirmation event, must halt)")
print("=" * 76)
r = run_graph("Issue with some infrastructure")
print("paused_at:", r["paused_at"], "| resumed:", r["resumed"],
      "| awaiting_confirmation:", r.get("awaiting_confirmation"))
print("audit trace:")
for e in r["audit_trace"]:
    print("  ", json.dumps(e, ensure_ascii=False, default=str))
