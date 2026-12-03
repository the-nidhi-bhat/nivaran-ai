import json, os, re, threading, time
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"\b(?:\+?\d[\s-]?){8,13}\b")
_ALLOWED = {
    "ts", "event", "component", "scenario", "grievance_id", "category_id", "sensitive",
    "identity_hiding", "auto_resolution_allowed", "policy_decision", "policy_reason",
    "confidence_band", "retrieved_case_ids", "tool_name", "tool_status", "actor",
    "status_before", "status_after", "error_type", "fallback_used", "model_id", "mode",
    "real_call", "latency_ms", "provider", "grounding_applied", "summary_grounding",
    "multiple_issues", "detected_language", "severity",
}

def _scrub(value: Any) -> Any:
    if isinstance(value, str):
        v = _EMAIL_RE.sub("[REDACTED_EMAIL]", value)
        v = _PHONE_RE.sub("[REDACTED_PHONE]", v)
        return v[:240]
    if isinstance(value, list):
        return [_scrub(x) for x in value[:20]]
    if isinstance(value, dict):
        return {k: _scrub(v) for k, v in value.items() if k in _ALLOWED}
    return value

def sanitize(payload: dict[str, Any]) -> dict[str, Any]:
    return {k: _scrub(v) for k, v in (payload or {}).items() if k in _ALLOWED}

def trace(event: str, payload: dict[str, Any] | None = None) -> None:
    """Write sanitized local JSONL trace. No-op unless NIVARAN_TRACE_DIR is set."""
    trace_dir = os.getenv("NIVARAN_TRACE_DIR", "").strip()
    if not trace_dir:
        return
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "event": event}
    rec.update(sanitize(payload or {}))
    try:
        p = Path(trace_dir)
        p.mkdir(parents=True, exist_ok=True)
        line = json.dumps(rec, ensure_ascii=False, separators=(",", ":"))
        with _LOCK:
            with (p / "nivaran_trace.jsonl").open("a", encoding="utf-8") as f:
                f.write(line + "\n")
    except Exception:
        return
