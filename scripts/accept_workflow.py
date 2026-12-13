"""Backend-only synthetic workflow. The optional private replay accepts no file or text input."""
import argparse
from contextlib import closing
import gc
from build_ci_geography import build
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"backend"), str(ROOT), str(ROOT/"scripts")]
from fastapi.testclient import TestClient
from backend.tests.auth_support import attach_test_case_scope, create_test_staff
from accept_models import latency, peak_mb
from app.observability.local import remote_metadata, trace, trace_context, readback


def run(n, provider, verify):
    from app.agents import routine_dispatch
    from app.main import create_app
    timings = {}
    with TemporaryDirectory() as folder:
        geo = Path(folder)/"reference.sqlite3"
        build(geo)
        env = dict(NIVARAN_TRACE_DIR=folder, NIVARAN_LLM_PROVIDER=provider, NIVARAN_USE_E5="0",
                   HF_HUB_OFFLINE="1", LANGFUSE_PUBLIC_KEY="", LANGFUSE_SECRET_KEY="",
                   NIVARAN_OTLP_ENDPOINT="", NATIONAL_DB_PATH=str(geo))
        with patch.dict(os.environ, env):
            path = str(Path(folder)/"app.sqlite3")
            start = perf_counter()
            with TestClient(create_app(path)) as client:
                startup = (perf_counter()-start)*1000
                admin = create_test_staff(client)
                officer = create_test_staff(client, role="officer", department="D020")

                def call(label, route, status=200, body=None, staff=None):
                    t = perf_counter()
                    res = client.request("GET" if body is None else "POST", route, json=body, headers=staff)
                    timings.setdefault(label, []).append((perf_counter()-t)*1000)
                    if res.status_code != status:
                        raise RuntimeError(f"{label} returned {res.status_code}")
                    return res.json()

                original = routine_dispatch.correct_queue
                retried = False

                def busy_once(*args):
                    nonlocal retried
                    result = original(*args)
                    if not retried:
                        retried = True
                        error = sqlite3.OperationalError("synthetic transient")
                        error.sqlite_errorcode = sqlite3.SQLITE_BUSY
                        raise error
                    return result

                with patch.object(routine_dispatch,"correct_queue",busy_once):
                    for i in range(n+1):
                        assert call("health","/health")["ok"]
                        data = {"description":"My complaint was routed to the wrong department.",
                                "broad_location":"Demo Taluka"}
                        if not i:
                            call("marathi","/api/intake/draft",body={"description":"नळाला पाणी येत नाही","language":"mr"})
                        intake = call("intake","/api/intake/draft",body=data)
                        assert not intake["submitted"]
                        assert intake["llm_advisory"]["real_call"] == (provider=="sparse")
                        case = call("draft","/api/grievances",201,{**data,"category_id":"C028",
                                    "workflow_thread_id":intake["graph_execution"]["thread_id"]})
                        gid = case["grievance_id"]
                        attach_test_case_scope(client,gid)
                        auth = {"citizen_token":case["citizen_token"]}
                        url = "/api/grievances/"+gid
                        with closing(sqlite3.connect(path)) as db:
                            assert not db.execute("SELECT 1 FROM work_orders WHERE grievance_id=?",(gid,)).fetchone()
                        result = call("confirm_and_execute",url+"/confirm",body={**auth,"simulate_routing_correction":True})
                        assert result["status"] == "AWAITING_CITIZEN"
                        assert result["workflow_execution"]["status"] == "COMPLETED"
                        with closing(sqlite3.connect(path)) as db:
                            assert db.execute("""SELECT count(*) FROM simulated_routing_v1 JOIN work_orders
                                USING(work_order_id) WHERE grievance_id=? AND current_queue=department_id
                                AND verified_at=completed_at AND officer_verified=0""",(gid,)).fetchone()[0]==1
                        call("memory","/api/officer/case-memory/"+gid, staff=officer)
                        call("insights","/api/officer/insights",staff=officer)
                        call("sla","/api/officer/sla/scan",body={},staff=admin)
                        fixed = bool(i%2)
                        verdict = call("feedback",url+"/feedback",body={**auth,"fixed":fixed})
                        assert verdict["status"] == ("CLOSED" if fixed else "REOPENED")
            gc.collect()
            records = [json.loads(line) for line in (Path(folder)/"nivaran_trace.jsonl").read_text().splitlines()]
            events = {r["event"] for r in records}
            needed = set(("intake_recommendation llm_inference structured_validation retrieval_search "
                          "policy_evaluation graph_transition action_plan routine_dispatch tool_retry "
                          "service_verification prooflock_verdict sla_scan").split())
            if needed - events:
                raise RuntimeError(sorted(needed-events))
            retry_id = next(r["trace_id"] for r in records if r["event"]=="tool_retry")
            ordered = [r for r in records if r.get("trace_id")==retry_id]
            assert {"tool_retry","action_plan","service_verification","prooflock_verdict"} <= {r["event"] for r in ordered}
            assert "wrong department" not in json.dumps(records) and auth["citizen_token"] not in json.dumps(records)
            safe = {}
            for record in records:
                if record["event"] in needed:
                    safe.setdefault(record["event"],remote_metadata(record))
    output = dict(provider=provider, startup_ms=round(startup,2), peak_mb=peak_mb(), events=sorted(safe),
                  first_ms={k:round(v[0],2) for k,v in timings.items()},
                  warm={k:latency(v[1:]) for k,v in timings.items() if len(v)>1},
                  cloud="NOT_REQUESTED")
    if verify:
        # Replay only a safe projection of this invocation under one new correlation.
        os.environ.pop("NIVARAN_OTLP_ENDPOINT",None)
        with trace_context() as tid:
            output.update(trace_id=tid,verified=[])
            expected = {}
            output["export"] = "synthetic_projection_replay"
            for event,payload in safe.items():
                receipt = {}
                trace(event,{**payload,"synthetic":True},delivery=receipt,verify=False)
                output["cloud"] = receipt["status"]
                if not receipt.get("flush_returned"):
                    output["failure"] = receipt
                    return output
                expected[event] = receipt.get("observation_id")
            from langfuse import Langfuse
            output["observations"] = expected
            result = readback(Langfuse(),tid,expected,int(os.getenv("NIVARAN_READ_POLLS","6")))
            output.update(result,cloud=result.get("status","UNAVAILABLE"))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", action="store_true")
    parser.add_argument("--provider", choices=["none","sparse"],default="none")
    parser.add_argument("--samples",type=int,choices=range(1,31),default=10)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Acceptance requires assertions")
    report = run(args.samples,args.provider,args.private)
    print(json.dumps(report,indent=2))
    if args.private and report["cloud"]!="INGESTION_VERIFIED":
        raise SystemExit(2)
