"""Sequential acceptance, one isolated child per gate. No raw subprocess logs in evidence."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import shutil
import sys
from tempfile import TemporaryDirectory
import time

from build_ci_geography import build

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/"test-results/backend-acceptance"
HISTORY = ["10a89501151140e8b84ee00765cf53bd","321a437e3c464878b75b902102a228bd"]
PY = sys.executable


def available_mb():
    if os.name == "nt":
        import ctypes as c
        memory = (c.c_ulonglong*8)()
        memory[0] = 64
        if c.windll.kernel32.GlobalMemoryStatusEx(c.byref(memory)):
            return memory[2]//2**20
    elif Path("/proc/meminfo").exists():
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1])//1024


def clean_env(folder):
    env = {k:v for k,v in os.environ.items() if k.upper() in {
        "SYSTEMROOT","WINDIR","COMSPEC","PATH","PATHEXT","TEMP","TMP","HOME","USERPROFILE",
        "APPDATA","LOCALAPPDATA","PROGRAMFILES","PROGRAMDATA","SYSTEMDRIVE","NUMBER_OF_PROCESSORS",
        "PROCESSOR_ARCHITECTURE","HF_HOME","HF_HUB_CACHE","HOMEDRIVE","HOMEPATH"}}
    env.update(PYTHONPATH=str(ROOT/"backend"), PYTHONUTF8="1", HF_HUB_OFFLINE="1",
               TRANSFORMERS_OFFLINE="1", NIVARAN_LLM_PROVIDER="none", NIVARAN_USE_E5="0",
               NIVARAN_DB_PATH=str(folder/"app.sqlite3"), NATIONAL_DB_PATH=str(folder/"geo.sqlite3"))
    return env


def replace_checkpoint(tmp, destination):
    # Windows sync/indexing clients can briefly hold the destination open.
    for delay in (0, .05, .15, .4, 1, 2):
        if delay:
            time.sleep(delay)
        try:
            os.replace(tmp, destination)
            return
        except PermissionError:
            if delay == 2:
                raise


def persist(report):
    tmp = OUT/"acceptance.tmp"
    tmp.write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf8")
    replace_checkpoint(tmp,OUT/"acceptance.json")
    (OUT/"acceptance.md").write_text("# Backend checks at "+report["revision"]+"\n\n"+
        "\n".join(f"- {name} = {r['status']} {r.get('reason','')}" for name,r in report["gates"].items())+
        "\n\nExecution evidence only. Independent acceptance remains separate.\n",encoding="utf8")


def powershell(env):
    """Prefer the launching shell, then PATH and standard Windows installs."""
    home = os.getenv("NIVARAN_ACCEPTANCE_PSHOME")
    windows = env.get("SystemRoot") or env.get("SYSTEMROOT")
    program = env.get("ProgramFiles") or env.get("PROGRAMFILES")
    paths = [Path(home)/name for name in ("pwsh.exe","powershell.exe","pwsh")] if home else []
    for name in ("pwsh","powershell"):
        found = shutil.which(name, path=env.get("PATH"))
        if found:
            paths.append(Path(found))
    if program:
        paths.append(Path(program)/"PowerShell/7/pwsh.exe")
    if windows:
        paths.append(Path(windows)/"System32/WindowsPowerShell/v1.0/powershell.exe")
    return next((str(p) for p in paths if p.is_absolute() and p.is_file() and os.access(p,os.X_OK)), None)


def execute(name, command, env):
    test = "pytest" in command
    result = subprocess.run(command,env=env,capture_output=True,timeout=3600 if test else 1800)
    out = result.stdout.decode("utf8","replace")
    status = "FAIL" if result.returncode else "PASS"
    evidence = dict(exit_code=result.returncode)
    if test:
        evidence.update(counts=re.findall(r"\d+ (?:passed|failed|skipped|errors?|deselected)",out),
                        failures=re.findall(r"FAILED (backend/tests/[\w./:]+)",out))
    elif name not in {"dependencies","startup"}:
        try:
            data = json.loads(out)
        except ValueError:
            errors = re.findall(rb"^(\w+(?:Error|Exception|Unavailable)):",result.stderr,re.M)
            return dict(evidence,status="FAIL",reason=errors[-1].decode() if errors else "missing JSON")
        evidence["data"] = data
        if result.returncode == 2:
            status = "BLOCKED"
            evidence["reason"] = data.get("blocked") or data.get("cloud") or data.get("status","unverified")
        if data.get("status") in {"REJECTED","FAILED","READBACK_ERROR"} or data.get("authenticated") is False:
            status = "FAIL"
            evidence["reason"] = data.get("status","authentication failed")
        if name == "gemini":
            if data["unattempted"]:
                status = "BLOCKED"
                evidence["reason"] = data["stop"]
            elif data["validated_coverage"] < .95 or data["end_to_end"]["exact"] < .95:
                evidence["reason"] = "quality or validated coverage below 95%"
                status = "FAIL"
            elif data["failed"]:
                evidence["reason"] = f'quality passed with {data["failed"]} provider failure(s), fallback included'
        if name == "semantic" and not result.returncode and data["live_grouping"]["f1"] != 1:
            status = "FAIL"
            evidence["reason"] = "incident pair mismatch"
        if name == "offline" and (data["scores"]["exact"] < .95 or data["checks"]["protected_misses"]):
            status = "FAIL"
            evidence["reason"] = "development quality target"
    return dict(evidence,status=status)


def run(args, folder):
    env = clean_env(folder)
    def git(*args):
        return subprocess.check_output(["git",*args],env=env,text=True).strip()
    sha = git("rev-parse","HEAD")
    dirty = bool(git("status","--porcelain"))
    branch = git("branch","--show-current")
    previous = OUT/"acceptance.json"
    old = json.loads(previous.read_text()) if previous.exists() else {}
    if old:
        archive = OUT/("acceptance-"+str(previous.stat().st_mtime_ns)+".json")
        if not archive.exists():
            shutil.copyfile(previous,archive)
    reusable = not dirty and old.get("revision")==sha and not old.get("dirty")
    gates = {"repository":dict(status="PASS" if not dirty and branch=="codex/portal-acceptance" else "FAIL")}
    report = dict(revision=sha,branch=branch,dirty=dirty,available_mb=available_mb(),gates=gates)
    smoke = [PY,"scripts/emit_synthetic_observability_trace.py"]
    tests = [PY,"-m","pytest","-q","--tb=short"]
    jobs = dict(dependencies=[PY,"-m","pip","check"],
        startup=[powershell(env),"-NonInteractive","-NoProfile","-File","scripts/start_backend.ps1","-Check","-DbPath",env["NIVARAN_DB_PATH"]],
        workflow=[PY,"scripts/accept_workflow.py"],
        bm25=[PY,"scripts/measure_case_memory.py"],
        semantic=[PY,"scripts/measure_case_memory.py","--live-e5"],
        offline=[PY,"scripts/accept_models.py","offline"],
        paired=[PY,"scripts/accept_models.py","offline","--limit","90"],
        historical=smoke+["--read-only",*HISTORY], smoke=smoke,
        replay=[PY,"scripts/accept_workflow.py","--private"],
        gemini=[PY,"scripts/resume_gemini.py","--offset",str(args.offset)],
        security=tests+["backend/tests/test_"+s+".py" for s in
                        ("security","authorization","database_reliability","api","acceptance_continuation","candidate_trials")],
        geography=tests+["backend/tests/test_geography.py"],
        regression=tests+["backend/tests","--ignore=backend/tests/test_geography.py"])
    if args.retry_503:
        jobs["gemini"].extend(["--retry-503",args.retry_503])
    if args.fill:
        jobs["gemini"].append("--fill")
    selected = set(args.steps.split(",")) if args.steps else set(jobs)
    if selected-set(jobs):
        raise ValueError("Unknown gate")
    build(folder/"geo.sqlite3")
    for name in jobs:
        gates[name] = dict(status="NOT REQUESTED")
        prior = old.get("gates",{}).get(name,{})
        if name in {"smoke","replay"} and prior.get("data",{}).get("status")=="PENDING_INGESTION":
            gates[name] = prior
        if reusable and name not in {"dependencies","startup","gemini"}:
            prior = old["gates"].get(name,{})
            if prior.get("status")=="PASS":
                gates[name] = prior
    persist(report)
    for name,command in jobs.items():
        if name not in selected or gates[name]["status"]=="PASS" and not args.force:
            continue
        child = env.copy()
        if name=="startup" and not command[0]:
            gates[name] = dict(status="BLOCKED",reason="PowerShell executable unavailable")
            continue
        if name in {"historical","smoke","replay"}:
            if not args.rotated or not all(os.getenv("LANGFUSE_"+k) for k in ("PUBLIC_KEY","SECRET_KEY","BASE_URL")):
                gates[name].update(status="WAITING FOR OWNER",reason="rotated project keys")
                continue
            child.update({k:os.environ[k] for k in ("LANGFUSE_PUBLIC_KEY","LANGFUSE_SECRET_KEY","LANGFUSE_BASE_URL")})
            child.update(LANGFUSE_TRACE_PUBLIC="0",NIVARAN_READ_POLLS=str(args.polls))
            prior = old.get("gates",{}).get(name,{}).get("data",{})
            if name in {"smoke","replay"} and prior.get("status") == "PENDING_INGESTION" and not args.force:
                ids = prior.get("observations") or {"observability_smoke_test":prior.get("observation_id")}
                command = smoke+["--read-only",prior["trace_id"],"--expected",json.dumps(ids)]
            if name=="historical":
                child["NIVARAN_READ_POLLS"]="1"
            if name=="smoke" and "historical" in selected and gates["historical"].get("data",{}).get("authenticated") is False:
                gates[name].update(status="BLOCKED",reason="authentication failed")
                continue
            if name=="replay" and "smoke" in selected and gates["smoke"]["status"]!="PASS":
                gates[name].update(status="BLOCKED",reason="smoke unverified")
                continue
        if name=="gemini":
            if not args.gemini or not os.getenv("NIVARAN_TRIAL_GEMINI_KEY"):
                if args.retry_503 or not (OUT/"gemini-3.5-flash-lite-v1.json").exists():
                    gates[name] = dict(status="WAITING FOR OWNER",reason="unbilled trial key")
                    continue
                command.append("--report-only")
            else:
                child["NIVARAN_TRIAL_GEMINI_KEY"] = os.environ["NIVARAN_TRIAL_GEMINI_KEY"]
        if name=="geography":
            child.pop("NATIONAL_DB_PATH")
        if name=="regression" and (available_mb() or 0)<4096:
            gates[name] = dict(status="BLOCKED",reason="cached encoder test requires 4096 MiB")
            continue
        print("Running",name,flush=True)
        start = time.time()
        try:
            gates[name] = execute(name,command,child)
        except (OSError, subprocess.TimeoutExpired, ValueError, KeyError) as exc:
            gates[name] = dict(status="FAIL",reason=type(exc).__name__)
        gates[name].update(epoch=start,seconds=round(time.time()-start,2))
        persist(report)
    if json.loads(previous.read_text()) != report:
        persist(report)
    print((OUT/"acceptance.md").read_text())
    return 1 if any(g["status"]=="FAIL" for g in gates.values()) else 2 if any(
        g["status"] in {"BLOCKED","WAITING FOR OWNER"} for g in gates.values()) else 0


if __name__=="__main__":
    os.chdir(ROOT)
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps")
    parser.add_argument("--retry-503")
    parser.add_argument("--fill",action="store_true")
    parser.add_argument("--force",action="store_true")
    parser.add_argument("--gemini",action="store_true")
    parser.add_argument("--rotated",action="store_true")
    parser.add_argument("--offset",type=int,choices=range(90),default=22)
    parser.add_argument("--polls",type=int,choices=range(1,13),default=6)
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/"runner.lock").open("a+b") as lock, TemporaryDirectory() as folder:
        # Process-scoped file locks release even after interrupted execution.
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raise SystemExit(run(parser.parse_args(),Path(folder)))
