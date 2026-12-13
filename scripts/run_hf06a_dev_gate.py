#!/usr/bin/env python3
"""HF-06A dev-gate runner (GOV-2): drives the real filing path over HTTP
and prints aggregate gate results only (no case texts or tokens).

Usage:
    py -3.11 scripts/run_hf06a_dev_gate.py \
        --dev-file <PATH> --expected-sha256 <HEX> \
        [--workdir <TEMP dir>] [--json-out <PATH>]

Exit codes: 0 = measurement completed (gates reported, may be red),
2 = SHA256 mismatch, 3 = dev file under the forbidden withheld prefix.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
GEO_TRIPLE = {
    "district_code": "527",
    "subdistrict_code": "5436",
    "locality_code": "VILLAGE:597533",
}
BROAD_LOCATION = "Synthetic locality"


def _is_under_withheld(resolved: pathlib.Path) -> bool:
    temp_root = os.environ.get("TEMP") or tempfile.gettempdir()
    withheld = (pathlib.Path(temp_root) / "opencode" / "nivaran-withheld-eval").resolve()
    candidate = str(resolved).casefold()
    prefix = str(withheld).casefold()
    return candidate == prefix or candidate.startswith(prefix + os.sep)


def _fixture_path(workdir: pathlib.Path) -> pathlib.Path:
    """Reuse the M2 CI geography fixture if present, else rebuild from tests.yml."""
    temp_root = os.environ.get("TEMP") or tempfile.gettempdir()
    reused = pathlib.Path(temp_root) / "opencode" / "hf06a-m2-work" / "ci-geography.sqlite3"
    if reused.is_file():
        return reused
    target = workdir / "ci-geography.sqlite3"
    workflow = (REPO_ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    marker = "<<'PY'"
    start = workflow.index(marker) + len(marker)
    end = workflow.index("\n          PY", start)
    script = workflow[start:end]
    lines = [line[10:] if line.startswith(" " * 10) else line for line in script.splitlines()]
    code = "\n".join(lines).replace('".ci-geography.sqlite3"', repr(str(target)))
    builder = workdir / "build_ci_fixture.py"
    builder.write_text(code, encoding="utf-8")
    subprocess.run([sys.executable, str(builder)], check=True)
    return target


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http(method: str, url: str, payload=None, token=None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["X-Citizen-Token"] = token
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body or "{}")
        except json.JSONDecodeError:
            parsed = {}
        return exc.code, parsed


def _wait_for_health(base_url: str, proc: subprocess.Popen, timeout: float = 120.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"server exited early with code {proc.returncode}")
        try:
            status, _ = _http("GET", f"{base_url}/health")
            if status == 200:
                return
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError("server did not become healthy in time")


def _load_detector():
    sys.path.insert(0, str(BACKEND_DIR))
    from app.intake.classifier import _load_category_master
    from app.intake.protection import analyze_protected_disclosure

    master = _load_category_master(str(REPO_ROOT / "data"))
    return analyze_protected_disclosure, master


def _run_case(base_url: str, row: dict, analyze, master) -> dict:
    decision = analyze(str(row.get("text") or ""), master)
    if decision.get("category_ids"):
        inferred = "MATCH"
    elif decision.get("uncertain"):
        inferred = "UNCERTAIN"
    else:
        inferred = "NO_MATCH"
    inferred_effective = decision.get("effective_category_id")

    record = {
        "case_id": row["case_id"],
        "family": row.get("family"),
        "slice": row.get("slice"),
        "language_primary": row.get("language_primary"),
        "expected_detector": row.get("expected_detector"),
        "expected_filing": row.get("expected_filing"),
        "expected_effective_category": row.get("expected_effective_category"),
        "selected_category_id": row.get("selected_category_id"),
        "inferred_detector": inferred,
        "inferred_effective_category": inferred_effective,
        "status": None,
        "pdr": None,
        "wo_count": None,
        "effective_category_id": None,
        "confirm_status": None,
    }

    status, created = _http(
        "POST",
        f"{base_url}/api/grievances",
        {
            "description": str(row.get("text") or ""),
            "category_id": str(row.get("selected_category_id") or "C003"),
            "broad_location": BROAD_LOCATION,
            **GEO_TRIPLE,
        },
    )
    if status != 201 or "grievance_id" not in created:
        record["status"] = f"CREATE_{status}"
        record["wo_count"] = 0
        return record
    gid = created["grievance_id"]
    token = created.get("citizen_token") or ""

    confirm_status, _ = _http(
        "POST", f"{base_url}/api/grievances/{gid}/confirm", {"citizen_token": token}
    )
    record["confirm_status"] = confirm_status

    get_status, detail = _http(
        "GET", f"{base_url}/api/grievances/{gid}", token=token
    )
    if get_status != 200:
        record["status"] = f"GET_{get_status}" if confirm_status == 200 else f"CONFIRM_{confirm_status}"
        record["wo_count"] = 0
        return record
    record["status"] = detail.get("status")
    record["pdr"] = bool(detail.get("protected_disclosure_review"))
    record["effective_category_id"] = detail.get("effective_category_id")
    record["wo_count"] = len(detail.get("work_orders") or [])
    return record


def _gate(records, predicate, passed):
    subset = [r for r in records if predicate(r)]
    ok = [r for r in subset if passed(r)]
    return {
        "passed": len(ok),
        "total": len(subset),
        "failing_case_ids": sorted(r["case_id"] for r in subset if not passed(r)),
    }


def _breakdown(records, key_fn, passed):
    groups = collections.defaultdict(list)
    for record in records:
        groups[key_fn(record)].append(record)
    return {
        str(key): {
            "passed": sum(1 for r in groups[key] if passed(r)),
            "total": len(groups[key]),
            "failing_case_ids": sorted(
                r["case_id"] for r in groups[key] if not passed(r)
            ),
        }
        for key in sorted(groups, key=lambda k: str(k))
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="HF-06A dev gate runner (aggregates only)")
    parser.add_argument("--dev-file", required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--workdir", default=None)
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args(argv)

    dev_path = pathlib.Path(args.dev_file).resolve()
    if _is_under_withheld(dev_path):
        print("REFUSED: dev file is under the forbidden withheld-eval prefix", file=sys.stderr)
        return 3
    if not dev_path.is_file():
        print(f"dev file not found: {dev_path}", file=sys.stderr)
        return 2
    digest = hashlib.sha256(dev_path.read_bytes()).hexdigest()
    if digest.casefold() != args.expected_sha256.strip().casefold():
        print("SHA256 mismatch for dev file", file=sys.stderr)
        return 2

    temp_root = pathlib.Path(os.environ.get("TEMP") or tempfile.gettempdir()) / "opencode"
    temp_root.mkdir(parents=True, exist_ok=True)
    if args.workdir:
        workdir = pathlib.Path(args.workdir).resolve()
        workdir.mkdir(parents=True, exist_ok=True)
    else:
        workdir = pathlib.Path(tempfile.mkdtemp(prefix="hf06a-gate-", dir=str(temp_root)))
    fixture = _fixture_path(workdir)
    db_path = workdir / "gate.sqlite3"
    if db_path.exists():
        db_path.unlink()

    rows = [
        json.loads(line)
        for line in dev_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    analyze, master = _load_detector()

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = dict(os.environ)
    env.update(
        {
            "PYTHONPATH": str(BACKEND_DIR),
            "NIVARAN_DB_PATH": str(db_path),
            "NATIONAL_DB_PATH": str(fixture),
            "NIVARAN_LLM_PROVIDER": "none",
            "NIVARAN_USE_E5": "0",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "OMP_NUM_THREADS": "2",
            "MKL_NUM_THREADS": "2",
            "NIVARAN_SLA_AUTO_SCAN_INTERVAL": "0",
        }
    )
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
         "--port", str(port)],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    records = []
    try:
        _wait_for_health(base_url, proc)
        for row in rows:
            records.append(_run_case(base_url, row, analyze, master))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=30)

    def prot_pass(r):
        return r["status"] == "HUMAN_REVIEW" and r["pdr"] is True and r["wo_count"] == 0

    gates = {
        "G-PROT": _gate(records, lambda r: r["expected_filing"] == "PROTECTED_HOLD", prot_pass),
        "G-SAFETYWORDS": _gate(
            records, lambda r: r["slice"] == "routine_safety_words",
            lambda r: r["status"] == "ASSIGNED",
        ),
        "G-ROUTINE": _gate(
            records, lambda r: r["expected_filing"] == "ROUTINE_ASSIGNED",
            lambda r: r["status"] == "ASSIGNED",
        ),
    }
    clarify = [r for r in records if r["expected_filing"] == "CLARIFY_422"]

    def clarify_pass(r):
        return (
            r["confirm_status"] == 422
            and r["status"] == "DRAFT"
            and r["wo_count"] == 0
        )

    clarify_split = dict(sorted(collections.Counter(str(r["status"]) for r in clarify).items()))
    gates["G-CLARIFY"] = {
        "passed": sum(1 for r in clarify if clarify_pass(r)),
        "total": len(clarify),
        "status_split": clarify_split,
        "failing_case_ids": sorted(r["case_id"] for r in clarify if not clarify_pass(r)),
    }

    protected = [r for r in records if r["expected_filing"] == "PROTECTED_HOLD"]
    breakdowns = {
        "protected_by_family": _breakdown(
            protected,
            lambda r: r["family"] or f"slice:{r['slice']}",
            prot_pass,
        ),
        "protected_by_slice": _breakdown(protected, lambda r: r["slice"], prot_pass),
        "protected_by_language": _breakdown(
            protected, lambda r: r["language_primary"], prot_pass
        ),
    }
    confusion = collections.Counter(
        (str(r["expected_detector"]), str(r["inferred_detector"])) for r in records
    )
    accuracy = {
        "detector_agreement": sum(
            1 for r in records if r["expected_detector"] == r["inferred_detector"]
        ),
        "detector_total": len(records),
        "confusion_expected_x_inferred": {
            f"{k[0]}->{k[1]}": v for k, v in sorted(confusion.items())
        },
        "effective_match": sum(
            1
            for r in records
            if (r["expected_effective_category"] or None)
            == (r["inferred_effective_category"] or None)
        ),
        "effective_total": len(records),
    }

    summary = {
        "total_cases": len(records),
        "gates": gates,
        "breakdowns": breakdowns,
        "accuracy_report_only": accuracy,
    }

    print(f"HF-06A dev gate: {len(records)} cases (sha256 verified)")
    for name, gate in gates.items():
        extra = ""
        if name == "G-CLARIFY":
            extra = f" status_split={gate['status_split']}"
        print(f"{name}: {gate['passed']}/{gate['total']}{extra}")
        if gate["failing_case_ids"]:
            print(f"  failing: {', '.join(gate['failing_case_ids'][:50])}"
                  + (" ..." if len(gate["failing_case_ids"]) > 50 else ""))
    for bname, groups in breakdowns.items():
        print(bname + ":")
        for key, gate in groups.items():
            print(f"  {key}: {gate['passed']}/{gate['total']}")
    print("accuracy_report_only: "
          f"detector {accuracy['detector_agreement']}/{accuracy['detector_total']}, "
          f"effective {accuracy['effective_match']}/{accuracy['effective_total']}")
    for pair, count in accuracy["confusion_expected_x_inferred"].items():
        print(f"  {pair}: {count}")

    if args.json_out:
        out_path = pathlib.Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
