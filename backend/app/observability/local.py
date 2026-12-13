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

def trace(
    event: str,
    payload: dict[str, Any] | None = None,
    *,
    public_trace: bool = False,
    delivery: dict | None = None,
) -> bool:
    """Write sanitized local JSONL trace and optionally export to OTLP/HTTP."""
    trace_dir = os.getenv("NIVARAN_TRACE_DIR", "").strip()
    event_name = event if _EVENT_RE.fullmatch(event) else "invalid_event"
    timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rec = sanitize(payload or {})
    rec.pop("trace_id", None)
    trace_id = _TRACE_ID.get()
    if trace_id:
        rec["trace_id"] = trace_id
    rec["ts"] = timestamp
    rec["event"] = event_name
    # Legacy boolean means submission to the local SDK only.
    report = delivery if delivery is not None else {}
    report.update(status="LOCAL_ONLY", configured=False, authenticated=None,
                  queued=False, flush_attempted=False, independently_verified=False)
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
                output=rec,
                metadata={
                    "synthetic": rec.get("synthetic") is True,
                    "component": rec.get("component"),
                },
            ) as span:
                span.update(output=rec)
            queued = True
            report.update(status="QUEUED", queued=True)
            report.update(status="FLUSH_ATTEMPTED", flush_attempted=True)
            if client.flush() is False:
                raise RuntimeError("Flush rejected")
            if delivery is not None and trace_id and rec.get("synthetic") is True:
                # Only a separate private read of this fresh smoke span is proof.
                lookup = getattr(getattr(getattr(client, "api", None), "observations", None), "get_many", None)
                if lookup and event_name == "observability_smoke_test":
                    for delay in (0, 1, 3):
                        time.sleep(delay)
                        page = lookup(trace_id=trace_id, name=event_name, fields="core", limit=1)
                        if any(item.trace_id == trace_id and item.name == event_name for item in page.data):
                            report.update(status="INGESTION_VERIFIED", independently_verified=True)
                            break
            # A successful return may still conceal asynchronous HTTP failures.
            # Flush alone cannot prove ingestion. Public sharing stays disabled.
        except Exception as exc:
            queued = False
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
                    "body": {"stringValue": json.dumps(rec, ensure_ascii=False)},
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
