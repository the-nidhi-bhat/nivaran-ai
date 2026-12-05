import json, logging, os, re, threading, time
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
}
_LOGGER = logging.getLogger(__name__)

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

def trace(event: str, payload: dict[str, Any] | None = None) -> None:
    """Write sanitized local JSONL trace. No-op unless NIVARAN_TRACE_DIR is set."""
    trace_dir = os.getenv("NIVARAN_TRACE_DIR", "").strip()
    if not trace_dir:
        return
    event_name = event if _EVENT_RE.fullmatch(event) else "invalid_event"
    timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rec = sanitize(payload or {})
    rec["ts"] = timestamp
    rec["event"] = event_name
    try:
        p = Path(trace_dir)
        p.mkdir(parents=True, exist_ok=True)
        line = json.dumps(rec, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        with _LOCK:
            with (p / "nivaran_trace.jsonl").open("a", encoding="utf-8") as f:
                f.write(line + "\n")
    except (OSError, TypeError, ValueError, UnicodeError) as exc:
        _LOGGER.warning("local_trace_write_failed error_type=%s", type(exc).__name__)
