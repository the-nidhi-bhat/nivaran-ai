from pathlib import Path
from types import SimpleNamespace as NS
import json
import time

import httpx
import pytest

from app.observability.local import readback


def test_resume_after_quota(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]/"scripts"))
    from resume_gemini import fixtures, resume
    monkeypatch.setenv("NIVARAN_TRIAL_GEMINI_KEY","secret-test-value")
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    cases = iter([22,23,None,24])
    def post(*args, **kwargs):
        i = next(cases)
        if i is None:
            return httpx.Response(429, headers={"Retry-After":"120"})
        _, text, label = fixtures()[i]
        assert kwargs["json"]["contents"][0]["parts"][0]["text"].endswith(text)
        raw = json.dumps(dict(category_id=label,evidence="invented" if i==23 else text))
        return httpx.Response(200,json={"candidates":[{"content":{"parts":[{"text":raw}]}}]})
    monkeypatch.setattr(httpx,"post",post)
    result = resume(tmp_path,pause=0)
    assert result["validated"] == result["rejected"] == result["failed"] == 1
    assert result["retry_at_epoch"] >= time.time()+115
    assert resume(tmp_path)["stop"] == "cooldown"
    monkeypatch.setattr(time,"time",lambda:result["retry_at_epoch"]+2)
    again = resume(tmp_path,limit=1,pause=0)
    assert again["attempted"]==3 and again["http_attempts"]==4 and again["actual_inferences"]==3
    assert again["offline_paired"]["n"]==3 and again["fallback"]["n"]==1
    assert all("secret-test-value" not in f.read_text() for f in tmp_path.iterdir())


@pytest.mark.parametrize("mode",["delay","wrong","reject","public"])
def test_private_observation_matching(monkeypatch, mode):
    monkeypatch.setattr(time,"sleep",lambda _:None)
    tid = "a"*32
    name = "observability_smoke_test"
    def lookup(**kwargs):
        assert kwargs["fields"]=="core,basic" and kwargs["trace_id"]==tid
        if mode=="reject":
            exc = PermissionError("secret-test-value")
            exc.status_code = 403
            raise exc
        lookup.n += 1
        return NS(data=[NS(trace_id=tid,name=name,public=mode=="public",
                           id="other" if mode=="wrong" or lookup.n==1 else "a"*16)])
    lookup.n = 0
    r = readback(NS(api=NS(observations=NS(get_many=lookup))),tid,{name:"a"*16},2)
    assert r["independently_verified"] == (mode=="delay")
    assert r["status"] == dict(delay="INGESTION_VERIFIED",wrong="PENDING_INGESTION",
                               reject="REJECTED",public="FAILED")[mode]
    assert "secret-test-value" not in str(r)


def test_sdk_v2_query_and_cursor():
    from langfuse.api.client import LangfuseAPI
    tid = "b"*32
    def handle(request):
        params = request.url.params
        assert params["traceId"] == tid and params["fields"] == "core,basic"
        if "cursor" not in params:
            return httpx.Response(200,json={"data":[],"meta":{"cursor":"next","limit":100}})
        assert params["cursor"] == "next"
        return httpx.Response(200,json={"data":[dict(
            id="f"*16,traceId=tid,name="retrieval_search",type="SPAN",projectId="test",
            startTime="2026-01-01T00:00:00Z",public=False)],"meta":{"limit":100}})
    with httpx.Client(transport=httpx.MockTransport(handle)) as transport:
        api = LangfuseAPI(base_url="https://test.invalid",httpx_client=transport)
        result = readback(NS(api=api),tid,{"retrieval_search":"f"*16},polls=1)
        assert result["independently_verified"], result


def test_clean_runner_environment(tmp_path,monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]/"scripts"))
    from complete_backend import clean_env
    for key in ["LANGFUSE_SECRET_KEY","NIVARAN_TRIAL_GEMINI_KEY","NIVARAN_OTLP_ENDPOINT"]:
        monkeypatch.setenv(key,"should-never-leave")
    assert "should-never-leave" not in str(clean_env(tmp_path))
