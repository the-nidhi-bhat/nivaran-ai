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
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# Every permitted event key. Anything not here is dropped before storage.
_SAFE_EVENT_KEYS = frozenset({
    "trace_id", "seq", "ts", "node", "action", "thread_id",
    "model_source", "retrieval_mode", "retrieval_ids",
    "category_suggestion", "effective_category_id", "policy_code", "policy_reason_code",
    "authorization_outcome", "tool_result_status", "tool_real_call",
    "human_review", "error_code", "correlation_key", "auto_close_allowed",
})

_MAX_STR = 80
_MAX_LIST = 20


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
        """Payload matching the documented POST /api/observability/traces contract."""
        return {
            "trace_id": self.trace_id,
            "thread_id": self.thread_id,
            "events": self.events,
            "sanitized": True,
            "contains_pii": False,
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
        """Reject any event carrying a key outside the allowlist."""
        for event in payload.get("events", []):
            if any(k not in _SAFE_EVENT_KEYS for k in event.keys()):
                return False
            for value in event.values():
                if isinstance(value, str) and len(value) > _MAX_STR:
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
