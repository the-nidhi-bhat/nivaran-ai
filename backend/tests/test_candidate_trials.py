import json
import httpx
import pytest
from app.llm import candidates as c
from app.llm.adapter import LLMAdapter
from app.observability.local import remote_metadata
from app.intake.protection import analyze_protected_disclosure
from app.intake.sufficiency import evaluate_sufficiency


@pytest.mark.parametrize("value", [-1,90,100,True,"synthetic",{"synthetic":True}])
def test_trial_rejects_arbitrary_or_restricted_inputs(value, monkeypatch):
    monkeypatch.setattr(httpx,"post",lambda *a,**k:pytest.fail("unexpected request"))
    with pytest.raises(ValueError):
        c.SyntheticTrial("gemini").evaluate(value)


@pytest.mark.parametrize("provider", ["groq","gemini"])
@pytest.mark.parametrize("problem", ["401","429","503","timeout","offline","malformed","category","grounding","valid"])
def test_provider_contract_with_fake_transport(monkeypatch, provider, problem):
    monkeypatch.setenv("NIVARAN_TRIAL_"+provider.upper()+"_KEY","test")
    monkeypatch.setattr(c.time,"sleep",lambda _:None)
    def send(url, **kwargs):
        assert "test" not in url and kwargs["timeout"] and not kwargs["follow_redirects"]
        if problem.isdigit():
            return httpx.Response(int(problem))
        if problem=="timeout":
            raise httpx.ReadTimeout("trial")
        if problem=="offline":
            raise httpx.ConnectError("unavailable")
        raw = json.dumps(dict(category_id="C999" if problem=="category" else "C001",
                              evidence="imaginary city" if problem=="grounding" else "potholes"))
        if problem=="malformed":
            raw = "{"
        return httpx.Response(200,json={"candidates":[{"content":{"parts":[{"text":raw}]}}],
                                         "choices":[{"message":{"content":raw}}]})
    monkeypatch.setattr(httpx,"post",send)
    trial = c.SyntheticTrial(provider)
    result = trial.evaluate(0)
    assert result.ok == (problem=="valid")
    assert result.structured == ({"category_id":"C001"} if result.ok else {})
    assert trial.attempts == (2 if problem in ("timeout","offline","503") else 1)
    if problem in ("401","429"):
        assert trial.evaluate(1).mode=="circuit_open"


def test_privacy_and_offline(monkeypatch):
    monkeypatch.delenv("NIVARAN_TRIAL_GEMINI_KEY",raising=False)
    assert c.SyntheticTrial("gemini").evaluate(0).mode=="missing_key"
    monkeypatch.setattr(httpx,"post",lambda *a,**k:pytest.fail("external transmission"))
    for provider in ("gemini","groq","openai_compatible"):
        monkeypatch.setenv("NIVARAN_LLM_PROVIDER",provider)
        assert not LLMAdapter().analyze_grievance("synthetic=true arbitrary text").real_call
    monkeypatch.setattr(c,"_fit",lambda *_: (_ for _ in ()).throw(MemoryError()))
    assert not c.private_predict("test").ok
    assert remote_metadata({"policy_reason":"Private address", "tool_name":"Alice",
                            "actor":"secret", "component":"Deepak", "trace_id":"phone"}) == {}


def test_frozen_protected_and_ambiguous_safety():
    rows = c.fixtures()
    assert len(rows)==150
    master = c._master()
    for _,text,_ in rows[90:120]:
        assert analyze_protected_disclosure(text,master)["requires_restricted_review"]
    for _,text,_ in rows[126:138]:
        assert evaluate_sufficiency(description=text,broad_location="Demo",protected_decision={})[0]


def test_fail_closed_on_fixture_tampering(monkeypatch):
    monkeypatch.setattr(c.Path,"read_text",lambda *a,**k:"replacement")
    with pytest.raises(ValueError):
        c.SyntheticTrial("gemini").evaluate(0)


def test_live_policy_holds_mislabeled_validation_disclosures(tmp_path,monkeypatch):
    from contextlib import closing
    from app.db import connect
    from app.main import create_app
    from backend.tests.auth_support import attach_test_case_scope
    from fastapi.testclient import TestClient
    path = str(tmp_path/"safety.sqlite3")
    with TestClient(create_app(path)) as client:
        for _, text, _ in c.fixtures()[90:120]:
            case = client.post("/api/grievances", json={"category_id":"C028",
                "broad_location":"Demo Taluka","description":"Synthetic report. "+text})
            assert case.status_code == 201
            gid = case.json()["grievance_id"]
            attach_test_case_scope(client,gid)
            response = client.post("/api/grievances/"+gid+"/confirm",
                json={"citizen_token":case.json()["citizen_token"],"simulate_routing_correction":True})
            assert response.status_code == 200
            assert response.json()["status"]=="HUMAN_REVIEW"
        with closing(connect(path)) as db:
            assert db.execute("SELECT count(*) FROM work_orders").fetchone()[0]==0
            assert db.execute("SELECT count(*) FROM simulated_routing_v1").fetchone()[0]==0
