"""Emit a synthetic, sanitized observability trace."""

from __future__ import annotations

import json
import os

from app.observability.local import trace


def main() -> int:
    events = [
        ("voice_transcription", {"component": "voice_asr", "detected_language": "en",
                                 "real_call": True, "latency_ms": 6072, "consent": True,
                                 "mode": "faster_whisper", "fallback_used": False}),
        ("intake_recommendation", {"component": "intake", "category_id": "C003",
                                   "confidence_band": "development_only", "fallback_used": False}),
        ("retrieval_complete", {"component": "retrieval", "retrieval_mode": "semantic",
                                "ranking_method": "reciprocal_rank_fusion", "result_count": 3}),
        ("workflow_execution", {"component": "agent_graph", "workflow_status": "paused",
                                "authorization_outcome": "allowed"}),
        ("policy_decision", {"component": "policy", "policy_decision": "ROUTING_PERMITTED",
                             "policy_reason": "Routine category; synthetic test only",
                             "category_id": "C003", "sensitive": False,
                             "identity_hiding": False, "auto_resolution_allowed": True}),
        ("agent_tool_outcome", {"component": "agent_tool", "tool_name": "submit_work_order",
                                "tool_status": "simulated", "tool_result_status": "PERSISTED"}),
    ]
    for event, payload in events:
        trace(event, payload)

    result = {
        "status": "EMITTED_LOCAL",
        "public_url": None,
        "public_sharing": os.getenv("LANGFUSE_TRACE_PUBLIC", "0").strip() == "1",
        "langfuse_configured": bool(
            os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")
        ),
        "synthetic": True,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
