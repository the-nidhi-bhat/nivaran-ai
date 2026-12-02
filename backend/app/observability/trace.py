"""M7 — Privacy-safe AI trace instrumentation (Nidhi-owned, zero-cost).

Records structured, sanitized execution events for agent/node transitions,
model/fallback source, category suggestions, retrieval source IDs, policy
decision codes, authorization outcomes, tool results, human-review transitions
and safe error reasons.

Non-negotiable:
- ALLOWLIST-enforced fields only. Raw complaint text, citizen tokens, personal
  identifiers and any protected detail are never accepted into a trace event.
- No private chain-of-thought — only structured policy reasons and tool outcomes.
- No external account, credential or network call. Persistence handoff to
  Samruddhi's documented ``POST /api/observability/traces`` contract is provided
  as an explicit, retryable payload; nothing is claimed persisted unless a real
  adapter call confirms it.
"""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# Every permitted event key. Anything not here is dropped before storage.
# This set is deliberately aligned with ``_SAFE_AUDIT_KEYS`` in
# ``app.agents.langgraph_orchestration`` so that structured policy reasons,
# outcomes and counters survive export unchanged.
_SAFE_EVENT_KEYS = frozenset({
    # trace envelope
    "trace_id", "seq", "ts", "thread_id",
    # graph / audit fields (aligned with _SAFE_AUDIT_KEYS)
    "node", "action", "candidate_category_id", "effective_category_id",
    "retrieval_status", "abstention_reason", "is_protected", "question_count",
    "needs_clarification", "outcome", "actor", "policy_rule", "human_review",
    "sensitive", "identity_hiding", "auto_resolution_allowed", "reason_code",
    "reason", "review_reason", "count", "mode",
    "protected_records_excluded_at_index", "route", "citizen_confirmed",
    "candidate_present", "review_overrides_policy", "real_call",
    "backend_status", "correlation_key", "success", "error_code",
    "auto_close_allowed", "auto_close_rule", "human_review_required",
    "grievance_id", "trace_length", "margin", "protected_override",
    # adapter / observability-specific fields
    "model_source", "retrieval_mode", "retrieval_ids", "category_suggestion",
    "policy_code", "policy_reason_code", "authorization_outcome",
    "tool_result_status", "tool_real_call",
})

# Top-level keys allowed in a safe payload. Anything else (e.g. a planted
# raw_description) makes verify_sanitized() fail.
_SAFE_PAYLOAD_KEYS = frozenset({
    "trace_id", "thread_id", "events", "sanitized", "contains_pii",
    "contains_pii_scanned",
})

_SAFE_THREAD_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")
_THREAD_ID_SECRET_HINTS = (
    "token", "secret", "bearer", "password", "api_key", "apikey",
    "ghp_", "sk-", "eyj",
)

_PII_PATTERNS = (
    re.compile(r"(?<!\d)(?:\+91[- ]?)?[6-9]\d{9}(?!\d)"),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
)
_TOKEN_MARKERS = ("sk-", "ghp_", "eyj", "bearer ", "token=", "secret=")

_MAX_STR = 80
_MAX_LIST = 20


def _safe_thread_id(thread_id: Any) -> str:
    """Return a bounded, safe thread id or ``[redacted]``.

    Thread ids are correlation labels only. A value outside the bounded
    alphanumeric/punctuation charset, longer than 64 chars, or containing a
    credential-like marker is never echoed into a trace payload.
    """
    text = str(thread_id or "")
    if not text:
        return ""
    if len(text) > 64 or not _SAFE_THREAD_ID_RE.fullmatch(text):
        return "[redacted]"
    lowered = text.lower()
    if any(hint in lowered for hint in _THREAD_ID_SECRET_HINTS):
        return "[redacted]"
    return text


def _string_has_pii(text: str) -> bool:
    """Deterministic scan for phone/email/credential-like content."""
    if any(pattern.search(text) for pattern in _PII_PATTERNS):
        return True
    lowered = text.lower()
    return any(marker in lowered for marker in _TOKEN_MARKERS)


def _payload_contains_pii(events: List[Dict[str, Any]]) -> bool:
    """Scan the ALREADY-SANITIZED events; never a hardcoded False claim."""
    for event in events:
        for value in event.values():
            if isinstance(value, str) and _string_has_pii(value):
                return True
            if isinstance(value, list) and any(
                isinstance(item, str) and _string_has_pii(item) for item in value
            ):
                return True
    return False


def _safe_value(value: Any) -> Any:
    """Coerce to a primitive-safe, length-bounded value or return None."""
    if isinstance(value, bool) or isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        return value[:_MAX_STR]
    if isinstance(value, (list, tuple)):
        out = []
        for v in list(value)[:_MAX_LIST]:
            if isinstance(v, (bool, int, float)):
                out.append(v)
            elif isinstance(v, str):
                out.append(v[:_MAX_STR])
            else:
                out.append("[redacted-nested]")
        return out
    return None  # dicts / nested objects / unknown types never enter a trace


@dataclass
class TraceEvent:
    """One sanitized, structured trace event."""

    node: str
    action: str
    fields: Dict[str, Any] = field(default_factory=dict)

    def sanitized(self, *, trace_id: str, seq: int) -> Dict[str, Any]:
        event: Dict[str, Any] = {
            "trace_id": trace_id,
            "seq": seq,
            "ts": datetime.now(timezone.utc).isoformat(),
            "node": _safe_value(self.node),
            "action": _safe_value(self.action),
        }
        for key, value in self.fields.items():
            if key in _SAFE_EVENT_KEYS:
                safe = _safe_value(value)
                if safe is not None:
                    event[key] = safe
        # Belt-and-braces: drop anything not allowlisted (incl. internal keys).
        return {k: v for k, v in event.items() if k in _SAFE_EVENT_KEYS}


class TrustTrail:
    """In-memory, allowlist-enforced trace with an optional local JSON export.

    ``export_json(path)`` writes SANITIZED events only — safe to hand to judges
    as a local artifact. Publishing to a URL requires Samruddhi's endpoint;
    this module never opens a network connection or external account.
    """

    def __init__(self, thread_id: str = "") -> None:
        self.trace_id = uuid.uuid4().hex
        self.thread_id = thread_id
        self._events: List[Dict[str, Any]] = []

    def record(self, node: str, action: str, **fields: Any) -> Dict[str, Any]:
        event = TraceEvent(node=node, action=action, fields=fields).sanitized(
            trace_id=self.trace_id, seq=len(self._events)
        )
        self._events.append(event)
        return dict(event)

    @property
    def events(self) -> List[Dict[str, Any]]:
        return [dict(e) for e in self._events]

    def safe_payload(self) -> Dict[str, Any]:
        """Payload matching the documented POST /api/observability/traces contract.

        ``contains_pii`` is computed by scanning the sanitized events after
        allowlisting/truncation; ``contains_pii_scanned`` marks that this is a
        real post-sanitization scan rather than an unverified assertion.
        """
        events = self.events
        return {
            "trace_id": self.trace_id,
            "thread_id": _safe_thread_id(self.thread_id),
            "events": events,
            "sanitized": True,
            "contains_pii": _payload_contains_pii(events),
            "contains_pii_scanned": True,
        }

    def export_json(self, path: str) -> str:
        """Write sanitized events to a local file; returns the path."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(self.safe_payload(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return str(target)

    @staticmethod
    def verify_sanitized(payload: Dict[str, Any]) -> bool:
        """Reject any payload/event key outside the allowlist.

        Both the top-level payload keys and every event payload are scanned, so
        a planted raw field (e.g. ``raw_description``) is caught even when the
        events themselves look clean.
        """
        if not isinstance(payload, dict):
            return False
        if any(key not in _SAFE_PAYLOAD_KEYS for key in payload.keys()):
            return False
        if "thread_id" in payload and (
            _safe_thread_id(payload.get("thread_id")) != payload.get("thread_id")
        ):
            return False
        for event in payload.get("events", []):
            if not isinstance(event, dict):
                return False
            if any(k not in _SAFE_EVENT_KEYS for k in event.keys()):
                return False
            for value in event.values():
                if isinstance(value, str) and len(value) > _MAX_STR:
                    return False
                if isinstance(value, list) and len(value) > _MAX_LIST:
                    return False
        return True


def from_graph_audit(audit_trace: List[Dict[str, Any]], *, thread_id: str = "") -> TrustTrail:
    """Bridge a graph audit_trace into a sanitized M7 TrustTrail."""
    trail = TrustTrail(thread_id=thread_id)
    for entry in audit_trace or []:
        node = str(entry.get("node", "unknown"))
        action = str(entry.get("action", "transition"))
        fields = {k: v for k, v in entry.items() if k not in {"node", "action"}}
        trail.record(node, action, **fields)
    return trail
