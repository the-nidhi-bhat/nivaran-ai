from contextlib import contextmanager
from contextvars import ContextVar
import json, logging, os, re, threading, time
import urllib.request
import urllib.error
import ipaddress
import socket
import uuid
from urllib.parse import urlparse
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"\b(?:\+?\d[\s-]?){8,13}\b")
_EVENT_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
_ALLOWED = {
    "ts", "event", "component", "scenario", "grievance_id", "category_id", "sensitive",
    "identity_hiding", "auto_resolution_allowed", "policy_decision", "policy_reason",
    "confidence_band", "retrieved_case_ids", "tool_name", "tool_status", "actor",
    "status_before", "status_after", "error_type", "fallback_used", "model_id", "mode",
    "real_call", "latency_ms", "provider", "grounding_applied", "summary_grounding",
    "multiple_issues", "detected_language", "severity", "retrieval_status",
    "retrieval_mode", "ranking_method", "result_count", "workflow_status",
    "http_status", "candidate_count", "scan_count", "alert_count",
    "authorization_outcome", "tool_result_status", "language_hint", "consent",
    "synthetic", "trace_id", "attempt", "protected_disclosure_review",
}
_LOGGER = logging.getLogger(__name__)
_TRACE_ID: ContextVar[str | None] = ContextVar("nivaran_trace_id", default=None)


@contextmanager
def trace_context(case_id: str | None = None):
    correlation = (uuid.uuid5(uuid.NAMESPACE_URL, "nivaran/grievances/" + case_id).hex
                   if case_id and re.fullmatch(r"NIV-[A-F0-9]{10}", case_id)
                   else uuid.uuid4().hex)
    token = _TRACE_ID.set(correlation)
    try:
        yield correlation
    finally:
        _TRACE_ID.reset(token)

def _scrub(value: Any) -> Any:
    if isinstance(value, str):
        v = _EMAIL_RE.sub("[REDACTED_EMAIL]", value)
        v = _PHONE_RE.sub("[REDACTED_PHONE]", v)
        return v[:240]
    if isinstance(value, list):
        return [_scrub(x) for x in value[:20]]
    if isinstance(value, dict):
        return {k: _scrub(v) for k, v in value.items() if k in _ALLOWED}
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return None

def sanitize(payload: dict[str, Any]) -> dict[str, Any]:
    return {k: _scrub(v) for k, v in (payload or {}).items() if k in _ALLOWED}

_EVENTS = frozenset("""
http_operation authorization graph_transition agent_graph_run llm_inference structured_validation
retrieval_error retrieval_search intake_recommendation voice_transcription policy_evaluation
routine_dispatch tool_retry service_verification prooflock_verdict sla_scan sla_insights
incident_analysis observability_smoke_test sanitization_probe synthetic_smoke action_plan
""".split())

# Remote metadata is deliberately narrower than the private local trail. Even
# a syntactically valid username, free text or key cannot become a cloud label.
_REMOTE_VALUES = frozenset("""
AI_SYSTEM local langgraph verified allowed rejected processed accepted fallback policy
retrieval trial gemini groq sparse intake llm_adapter observability agent_graph
routing_correction initial_work_order routine_dispatch none disabled local_classifier
nivaran-tfidf-v1 lexical_fallback bm25 semantic hybrid reciprocal_rank_fusion
PROOFLOCK_PASSED EVIDENCE_MISSING DISPUTED PARTIALLY_RESOLVED HUMAN_REVIEW CLOSED
AWAITING_CITIZEN ASSIGNED REOPENED ROUTING_PERMITTED SENSITIVE_HUMAN_ONLY
citizen_confirmation citizen_verdict draft clarification action audit escalation
synthetic_export_smoke_test emitted missing_key circuit_open http_401 http_429
invalid_category invalid_schema network timeout validated error_fallback
""".split())


def remote_metadata(rec):
    return {key:value for key,value in rec.items() if key in _ALLOWED and (
        isinstance(value, bool)
        or (key in {"latency_ms", "attempt", "result_count", "http_status", "alert_count"}
            and type(value) in (int, float) and 0 <= value <= 1000000)
        or (isinstance(value, str) and value in _REMOTE_VALUES)
    )}


def _authorized_otlp_endpoint(endpoint: str) -> bool:
    try:
        parsed = urlparse(endpoint)
        if parsed.scheme != "https" or not parsed.hostname:
            return False
        address = ipaddress.ip_address(socket.gethostbyname(parsed.hostname))
        return not (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
            or address.is_multicast
        )
    except (OSError, TypeError, ValueError):
        return False

def readback(client, trace_id, expected, polls=6):
    """Match only named observations on one private trace. Never retain provider payloads."""
    if not re.fullmatch("[0-9a-f]{32}", trace_id) or not 1 <= polls <= 12 or not expected.keys() <= _EVENTS:
        raise ValueError("Invalid verification parameters")
    if any(value is not None and not re.fullmatch("[0-9a-f]{16}",value) for value in expected.values()):
        raise ValueError("Invalid observation id")
    lookup = getattr(getattr(getattr(client, "api", None), "observations", None), "get_many", None)
    result = dict(readback="UNAVAILABLE", independently_verified=False, verified=[], polls=0)
    if not lookup:
        return result
    seen = set()
    for attempt in range(polls):
        if attempt:
            time.sleep(min(2**(attempt-1), 5))
        result.update(polls=attempt+1, readback="NO_MATCH", status="PENDING_INGESTION")
        params = dict(trace_id=trace_id, fields="core,basic", limit=100)
        if len(expected) == 1:
            params["name"] = next(iter(expected))
        try:
            for _ in range(4):
                page = lookup(**params)
                for item in page.data:
                    if item.trace_id != trace_id or item.name not in (expected or _EVENTS):
                        continue
                    if getattr(item, "public", False):
                        return dict(result, status="FAILED", readback="PUBLIC")
                    span_id = expected.get(item.name)
                    if not span_id or item.id == span_id:
                        seen.add(item.name)
                result["verified"] = sorted(seen)
                if seen and expected.keys() <= seen:
                    return dict(result, status="INGESTION_VERIFIED", readback="MATCHED",
                                independently_verified=True)
                cursor = getattr(getattr(page, "meta", None), "cursor", None)
                if not cursor:
                    break
                params["cursor"] = cursor
        except Exception as exc:
            code = getattr(exc, "status_code", None)
            return dict(result, status="REJECTED" if code in (401,403) else "READBACK_ERROR",
                        readback="ERROR", http_status=code if isinstance(code, int) else None)
    return result


def trace(
    event: str,
    payload: dict[str, Any] | None = None,
    *,
    public_trace: bool = False,
    delivery: dict | None = None,
    verify: bool = True,
) -> bool:
    """Write sanitized local JSONL trace and optionally export to OTLP/HTTP."""
    trace_dir = os.getenv("NIVARAN_TRACE_DIR", "").strip()
    event_name = event if event in _EVENTS else "invalid_event"
    timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rec = sanitize(payload or {})
    rec.pop("trace_id", None)
    trace_id = _TRACE_ID.get()
    if trace_id:
        rec["trace_id"] = trace_id
    rec["ts"] = timestamp
    rec["event"] = event_name
    remote = remote_metadata(rec)
    remote.update(event=event_name, ts=timestamp)
    if trace_id:
        remote["trace_id"] = trace_id
    # Legacy boolean means submission to the local SDK only.
    report = delivery if delivery is not None else {}
    report.update(status="LOCAL_ONLY", configured=False, authenticated=None,
                  queued=False, flush_attempted=False, readback="NOT_ATTEMPTED", independently_verified=False)
    queued = False
    langfuse_public = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
    langfuse_secret = os.getenv("LANGFUSE_SECRET_KEY", "").strip()
    if langfuse_public and langfuse_secret:
        try:
            report.update(configured=True, status="CONFIGURED")
            from langfuse import Langfuse
            client = Langfuse(
                public_key=langfuse_public,
                secret_key=langfuse_secret,
                base_url=os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com").strip(),
            )
            if delivery is not None:
                report["authenticated"] = bool(client.auth_check())
                if not report["authenticated"]:
                    raise PermissionError("Authentication rejected")
                report["status"] = "AUTHENTICATED"
            with client.start_as_current_observation(
                trace_context={"trace_id": trace_id} if trace_id else None,
                name=event_name,
                as_type="span",
                input=None,
                output=remote,
                metadata={
                    "synthetic": rec.get("synthetic") is True,
                    "component": remote.get("component"),
                },
            ) as span:
                span.update(output=remote)
            queued = True
            report.update(status="QUEUED", queued=True)
            report.update(status="FLUSH_ATTEMPTED", flush_attempted=True)
            if client.flush() is False:
                raise RuntimeError("Flush rejected")
            report["flush_returned"] = True
            if trace_id and getattr(span, "trace_id", trace_id) != trace_id:
                report["readback"] = "CORRELATION_MISMATCH"
                raise RuntimeError("Correlation mismatch")
            if delivery is not None and trace_id and rec.get("synthetic") is True:
                span_id = getattr(span, "id", None)
                if isinstance(span_id, str) and re.fullmatch("[0-9a-f]{16}", span_id):
                    report["observation_id"] = span_id
                if verify and event_name in _EVENTS:
                    report.update(readback(client, trace_id, {event_name:report.get("observation_id")},
                                           int(os.getenv("NIVARAN_READ_POLLS","6"))))
            # A successful return may still conceal asynchronous HTTP failures.
            # Flush alone cannot prove ingestion. Public sharing stays disabled.
        except Exception as exc:
            queued = False
            if report["readback"] == "NO_MATCH":
                report["readback"] = "ERROR"
            if report["flush_attempted"] and getattr(exc, "status_code", None) in (401,403):
                report["authenticated"] = False
            report["status"] = "FAILED"
            _LOGGER.warning("langfuse_export_failed error_type=%s", type(exc).__name__)
    try:
        if trace_dir:
            p = Path(trace_dir)
            p.mkdir(parents=True, exist_ok=True)
            line = json.dumps(rec, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            with _LOCK:
                with (p / "nivaran_trace.jsonl").open("a", encoding="utf-8") as f:
                    f.write(line + "\n")
    except (OSError, TypeError, ValueError, UnicodeError) as exc:
        _LOGGER.warning("local_trace_write_failed error_type=%s", type(exc).__name__)

    endpoint = os.getenv("NIVARAN_OTLP_ENDPOINT", "").strip()
    if not endpoint:
        return queued
    if not _authorized_otlp_endpoint(endpoint):
        _LOGGER.warning("otlp_export_failed error_type=ENDPOINT_NOT_AUTHORIZED")
        return queued
    try:
        body = json.dumps({
            "resourceLogs": [{
                "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "nivaran-backend"}}]},
                "scopeLogs": [{"logRecords": [{
                    "timeUnixNano": str(int(time.time() * 1e9)),
                    "severityText": "INFO",
                    "body": {"stringValue": json.dumps(remote, ensure_ascii=False)},
                }]}],
            }]
        }).encode("utf-8")
        req = urllib.request.Request(endpoint, data=body, method="POST")
        req.add_header("Content-Type", "application/json")
        headers = os.getenv("NIVARAN_OTLP_HEADERS", "").strip()
        for item in headers.split(","):
            if "=" in item:
                key, value = item.split("=", 1)
                key = key.strip()
                if re.fullmatch(r"[A-Za-z0-9_-]+", key) and value.strip():
                    req.add_header(key, value.strip())
        with urllib.request.urlopen(req, timeout=2) as response:
            if getattr(response, "status", 200) >= 400:
                _LOGGER.warning("otlp_export_failed error_type=HTTP_%s", response.status)
    except (OSError, TimeoutError, urllib.error.URLError, ValueError) as exc:
        _LOGGER.warning("otlp_export_failed error_type=%s", type(exc).__name__)
    return queued
