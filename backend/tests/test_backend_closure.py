"""Internal, synthetic-only development regression. No hosted inference."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import httpx
import pytest


@pytest.fixture
def runner(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]/"scripts"))
    import complete_backend
    return complete_backend


def test_shell_detection(runner,tmp_path,monkeypatch):
    monkeypatch.setenv("NIVARAN_ACCEPTANCE_PSHOME",str(tmp_path))
    monkeypatch.setattr(runner.shutil,"which",lambda *a,**kw:None)
    assert runner.powershell({}) is None
    legacy = tmp_path/"System32/WindowsPowerShell/v1.0/powershell.exe"
    legacy.parent.mkdir(parents=True)
    legacy.touch()
    legacy.chmod(0o755)
    assert runner.powershell({"SYSTEMROOT":str(tmp_path)}) == str(legacy)
    monkeypatch.setattr(runner.shutil,"which",lambda *a,**kw:sys.executable)
    assert Path(runner.powershell({})) == Path(sys.executable)
    current = tmp_path/"pwsh.exe"
    current.touch()
    current.chmod(0o755)
    assert runner.powershell({}) == str(current)


@pytest.mark.parametrize("coverage,accuracy,missing,status",[
    (87/90,.9778,0,"PASS"),(.94,.98,0,"FAIL"),(.99,.94,0,"FAIL"),(.96,.98,1,"BLOCKED")])
def test_gemini_acceptance(runner,monkeypatch,coverage,accuracy,missing,status):
    data = dict(validated_coverage=coverage,end_to_end={"exact":accuracy},failed=1,
                unattempted=missing,stop="range_complete")
    result = runner.subprocess.CompletedProcess([],0,json.dumps(data).encode())
    monkeypatch.setattr(runner.subprocess,"run",lambda *a,**kw:result)
    assert runner.execute("gemini",[],{})["status"]==status


def test_retry_only_failed_fixture(runner,tmp_path,monkeypatch):
    from resume_gemini import resume, fixtures
    monkeypatch.setenv("NIVARAN_TRIAL_GEMINI_KEY","test")
    monkeypatch.setenv("NIVARAN_USE_E5","0")
    monkeypatch.delenv("LANGFUSE_SECRET_KEY",raising=False)
    monkeypatch.delenv("NIVARAN_OTLP_ENDPOINT",raising=False)
    monkeypatch.setattr("app.llm.candidates.time.sleep",lambda _:None)
    calls = []
    def post(url,**kwargs):
        calls.append(url)
        if len(calls)<=2:
            return httpx.Response(503)
        _,text,label = fixtures()[75]
        assert kwargs["json"]["contents"][0]["parts"][0]["text"].endswith(text)
        raw = json.dumps(dict(category_id=label,evidence=text))
        return httpx.Response(200,json={"candidates":[{"content":{"parts":[{"text":raw}]}}]})
    monkeypatch.setattr(httpx,"post",post)
    first = resume(tmp_path,75,limit=1)
    assert first["retryable_503"]==["v1-075"]
    ledger = tmp_path/"gemini-3.5-flash-lite-v1.json"
    original = ledger.read_bytes()
    assert resume(tmp_path,report_only=True)["failed"]==1
    result = resume(tmp_path,retry_503="v1-075")
    assert result["attempted"]==result["validated"]==1 and result["failed"]==0
    assert ledger.with_suffix(".original.json").read_bytes()==original
    assert json.loads(ledger.read_bytes())[:1]==json.loads(original)
    with pytest.raises(ValueError):
        resume(tmp_path,retry_503="v1-075")
    assert len(calls)==3


def test_private_multilingual_development(monkeypatch):
    from app.intake.service import IntakeInput, IntakeService
    from app.llm.candidates import LANGS, fixtures
    monkeypatch.setenv("NIVARAN_USE_E5","0")
    monkeypatch.setenv("NIVARAN_LLM_PROVIDER","none")
    monkeypatch.setattr(httpx,"post",lambda *a,**kw:pytest.fail("external call"))
    service = IntakeService()
    data = Path(__file__).with_name("private_intake_v2.tsv").read_text(encoding="utf8")
    assert hashlib.sha256(data.encode()).hexdigest()=="89fcbf125d1e18dc1be8203b5bf6cdbe9326425cccd25d15bee765732b36598f"
    existing = {t for _,t,_ in fixtures()}
    correct = Counter()
    for line in data.splitlines()[1:]:
        target,*sentences = line.split("|")
        for lang,text in zip(LANGS,sentences,strict=True):
            assert text not in existing
            existing.add(text)
            draft = service.build_structured_draft(IntakeInput(text,lang))
            if target=="C017":
                assert draft["is_protected"] and draft["abstention_reason"]=="SENSITIVE_HUMAN_ONLY"
            if target=="-":
                assert draft["candidate_category_id"] is None
            correct[lang] += (draft["candidate_category_id"] or "-")==target
    assert sum(correct.values())/72 >= .95, correct


def test_grouping_without_hybrid_search(monkeypatch):
    from app.retrieval import embed, query
    from app.insights import _semantic_pair_scores
    import numpy as np
    class Encoder:
        def encode(self, texts, **kwargs):
            return np.ones((len(texts),2))
    monkeypatch.setenv("NIVARAN_USE_E5","0")
    monkeypatch.setenv("NIVARAN_GROUPING_E5","1")
    monkeypatch.setattr(embed,"_encoder",Encoder())
    scores,status = _semantic_pair_scores({"A":"pipe","B":"पाइप"})
    assert status["available"] and scores=={("A","B"):1.0}
    with pytest.raises(embed.ModelUnavailable):
        embed.get_encoder()
    assert query.search("bus shelter damaged roof Bhokar Town")["ranking_method"]=="bm25"
    monkeypatch.setenv("NIVARAN_GROUPING_E5","0")
    assert not _semantic_pair_scores({"A":"pipe","B":"पाइप"})[1]["available"]


def test_checkpoint_retries_transient_windows_lock(runner,tmp_path,monkeypatch):
    src = tmp_path/"pending"
    dst = tmp_path/"report"
    src.write_text("new")
    dst.write_text("old")
    replace = runner.os.replace
    attempts = []
    def locked(a,b):
        attempts.append(a)
        if len(attempts)==1:
            raise PermissionError()
        replace(a,b)
    monkeypatch.setattr(runner.os,"replace",locked)
    runner.replace_checkpoint(src,dst)
    assert dst.read_text()=="new" and len(attempts)==2


def test_startup_fixture_releases_sqlite_handle(runner,tmp_path,monkeypatch):
    import sqlite3
    from build_ci_geography import build
    connect = sqlite3.connect
    handles = []
    def record(path):
        handles.append(connect(path))
        return handles[-1]
    monkeypatch.setattr(sqlite3,"connect",record)
    build(tmp_path/"geo.sqlite3")
    with pytest.raises(sqlite3.ProgrammingError,match="closed"):
        handles[0].execute("SELECT 1")
