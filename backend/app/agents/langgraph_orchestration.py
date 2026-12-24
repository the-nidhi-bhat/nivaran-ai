"""M3 — LangGraph orchestration for the NIVARAN complaint lifecycle.

A typed ``StateGraph`` routes a citizen complaint through eight real nodes:

    intake → clarification → citizen confirmation (hard boundary)
           → policy gate → retrieval → decision → action → audit

Design boundaries (enforced in code, not by prompt instructions):

* The M2 ``IntakeService`` produces a *recommendation-only* structured draft.
* Confirmation requires an explicit, authenticated external event; it is never
  inferred from complaint text. ``interrupt_before`` pauses the graph there.
* The deterministic ``app.policy`` rules are the sole authorization authority.
* M1 semantic retrieval is privacy-filtered and can never override policy.
* The citizen-confirm route persists operational effects; the action node only
  observes that verified result and cannot independently mutate the backend.
* Sensitive/identity-protected cases remain submittable, are routed to human
  review, and can never be auto-closed.
"""
from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from app.observability.local import trace
from app.observability.trace import from_graph_audit
import uuid
from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import START, END, StateGraph
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver

from app.intake.service import IntakeInput, IntakeService
from app.policy import (
    CategoryPolicy,
    ClosureEvidence,
    evaluate_auto_close,
    requires_human_review,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Typed state
# ---------------------------------------------------------------------------

class ComplaintState(TypedDict, total=False):
    """Typed, validated state carried through the graph."""

    # Citizen input
    raw_description: str
    language: str
    broad_location: str
    actor_user_id: Optional[int]

    # Structured recommendation (M2)
    draft: Dict[str, Any]
    extracted_facts: List[str]
    candidate_category_id: Optional[str]
    candidate_confidence: float  # RAW cosine — advisory evidence only, never policy authority
    effective_category_id: Optional[str]  # category actually sent to backend (policy may override)

    # Clarification
    open_questions: List[str]
    clarification_round: int
    needs_clarification: bool
    citizen_clarification_response: str

    # Confirmation boundary
    citizen_confirmed: bool
    confirmation_event: Dict[str, Any]
    confirmed_operation: Dict[str, Any]

    # Policy
    policy_snapshot: Dict[str, Any]
    is_protected: bool
    human_review_required: bool
    policy_rule: str
    route: str
    policy_confidence: float  # deterministic (0.0/1.0) from abstention_reason, NOT raw cosine

    # Retrieval
    retrieval_ids: List[str]
    supporting_cases: List[Dict[str, Any]]
    retrieval_mode: str

    # Action
    correlation_key: str
    action_result: Dict[str, Any]

    # Audit
    audit_trace: List[Dict[str, Any]]
    auto_close_decision: Dict[str, Any]

    # LLM advisory (never authoritative; policy remains deterministic)
    llm_advisory: Dict[str, Any]


def _initial_state(
    description: str,
    language: str = "en",
    broad_location: str = "Nanded",
    clarification_response: str = "",
    confirmed: bool = False,
    confirmation_event: Optional[Dict[str, Any]] = None,
) -> ComplaintState:
    """Build a clean initial state (no cross-run leakage)."""
    return {
        "raw_description": "\n".join(part for part in (description, clarification_response.strip()) if part),
        "language": language,
        "broad_location": broad_location,
        "draft": {},
        "extracted_facts": [],
        "candidate_category_id": None,
        "candidate_confidence": 0.0,
        "effective_category_id": None,
        "open_questions": [],
        "clarification_round": 0,
        "needs_clarification": False,
        "citizen_clarification_response": clarification_response,
        "citizen_confirmed": confirmed,
        "confirmation_event": confirmation_event or {},
        "confirmed_operation": {},
        "policy_snapshot": {},
        "is_protected": False,
        "human_review_required": False,
        "policy_rule": "",
        "route": "",
        "policy_confidence": 0.0,
        "retrieval_ids": [],
        "supporting_cases": [],
        "retrieval_mode": "",
        "correlation_key": "",
        "action_result": {},
        "audit_trace": [],
        "auto_close_decision": {},
        "llm_advisory": {},
    }


# Only these named, non-sensitive fields may ever enter a trace. Anything not
# on this allowlist is silently dropped (denylists miss new field names).
_SAFE_AUDIT_KEYS = frozenset({
    "node", "action", "candidate_category_id", "effective_category_id",
    "retrieval_status", "abstention_reason", "is_protected", "question_count",
    "needs_clarification", "outcome", "actor", "policy_rule", "human_review",
    "sensitive", "identity_hiding", "auto_resolution_allowed", "reason_code",
    "reason", "count", "mode", "protected_records_excluded_at_index", "route",
    "citizen_confirmed", "candidate_present", "review_overrides_policy",
    "real_call", "backend_status", "correlation_key", "success", "error_code",
    "auto_close_allowed", "auto_close_rule", "human_review_required",
    "grievance_id", "trace_length", "margin", "protected_override",
    "review_reason",
})


def _audit(state: ComplaintState, node: str, action: str, **safe_fields: Any) -> List[Dict[str, Any]]:
    """Append a privacy-safe audit entry via an ALLOWLIST of non-sensitive keys.

    Only scalar values are recorded and string values are capped at 80 chars,
    so no raw complaint text, token or chain-of-thought can leak into a trace.
    """
    entry = {"node": node, "action": action}
    for key, value in safe_fields.items():
        if key not in _SAFE_AUDIT_KEYS:
            continue
        if value is None or isinstance(value, bool):
            entry[key] = value
        elif isinstance(value, (int, float)):
            entry[key] = value
        elif isinstance(value, str):
            entry[key] = value[:80]
        # nested structures, tokens and any other type are dropped
    return list(state.get("audit_trace", [])) + [entry]


# ---------------------------------------------------------------------------
# Nodes (each returns a partial state update)
# ---------------------------------------------------------------------------

def intake_node(state: ComplaintState) -> Dict[str, Any]:
    """Node 1: M2 IntakeService + optional LLM advisory (advisory only, never authoritative)."""
    intake = IntakeInput(
        raw_description=state["raw_description"],
        clarification=state.get("citizen_clarification_response", ""),
        language_hints=state.get("language", "en"),
    )
    draft = IntakeService(k=3).build_structured_draft(intake)

    llm_advisory: Dict[str, Any] = {"mode": "disabled", "real_call": False}
    try:
        from app.llm import AdvisoryProvider, get_llm_adapter
        adapter: AdvisoryProvider = get_llm_adapter()
        llm_result = adapter.analyze_grievance(
            state["raw_description"],
            language=state.get("language", "en"),
            broad_location=state.get("broad_location", ""),
        )
        llm_advisory = {
            "mode": "invalid_output_fallback" if llm_result.real_call and not llm_result.ok else llm_result.mode,
            "real_call": llm_result.real_call,
            "provider": llm_result.provider,
            "model_id": llm_result.model_id,
            "latency_ms": llm_result.latency_ms,
            "structured": llm_result.structured,
            "error": llm_result.error,
            "category_output_status": llm_result.category_output_status,
        }
        trace("structured_validation", {"component":"intake", "real_call":llm_result.real_call,
              "tool_status": "accepted" if llm_result.ok and llm_result.structured else "fallback",
              "latency_ms":llm_result.latency_ms})
        if llm_result.ok and llm_result.structured:
            s = llm_result.structured
            if s.get("summary") and not draft.get("llm_summary"):
                draft["llm_summary"] = s["summary"]
            if s.get("sentiment") and not draft.get("advisory_sentiment_llm"):
                draft["advisory_sentiment_llm"] = s["sentiment"]
            if s.get("issue_type") and not draft.get("issue_type"):
                draft["issue_type_llm"] = s["issue_type"]
            if s.get("category_id") and not draft.get("candidate_category_id"):
                draft["llm_suggested_category_id"] = s["category_id"]
                draft["llm_suggested_category_confidence"] = s.get("confidence", 0.0)
            if s.get("clarifying_questions") and not draft.get("open_questions"):
                draft["open_questions"] = s["clarifying_questions"]
        draft["llm_advisory"] = llm_advisory
    except Exception as exc:
        llm_advisory = {"mode": "error_fallback", "real_call": False, "error": type(exc).__name__}
        draft["llm_advisory"] = llm_advisory

    candidate = draft.get("candidate_category_id")
    confidence = float(draft.get("candidate_confidence") or 0.0)

    return {
        "draft": draft,
        "extracted_facts": list(draft.get("extracted_facts", [])),
        "candidate_category_id": candidate,
        "candidate_confidence": confidence,
        "effective_category_id": candidate,
        "open_questions": list(draft.get("open_questions", [])),
        "llm_advisory": llm_advisory,
        "audit_trace": _audit(
            state, "intake", "structured_draft_generated",
            candidate_category_id=candidate,
            retrieval_status=draft.get("source_mode", "lexical_fallback"),
            abstention_reason=draft.get("abstention_reason"),
            is_protected=bool(draft.get("is_protected", False)),
            llm_mode=llm_advisory.get("mode"),
            llm_real_call=llm_advisory.get("real_call"),
            llm_model=llm_advisory.get("model_id"),
        ),
    }


def clarification_node(state: ComplaintState) -> Dict[str, Any]:
    """Node 2: Return required clarification questions; never invent details."""
    questions = list(state.get("open_questions", []))
    candidate = state.get("candidate_category_id")

    if not questions and candidate and state.get("candidate_confidence", 0.0) < 0.85:
        questions = [
            f"Please confirm this complaint concerns category {candidate}, "
            "or describe the issue in more detail."
        ]
    if not questions and not candidate:
        questions = [
            "Please describe the problem and the broad area/locality where it occurs.",
        ]

    # A clarification round is only "needed" if we have no confirmed candidate
    # and the citizen has not yet supplied a response.
    needs_clarification = bool(questions) and not candidate

    return {
        "open_questions": questions,
        "clarification_round": state.get("clarification_round", 0) + 1,
        "needs_clarification": needs_clarification,
        "audit_trace": _audit(
            state, "clarification", "questions_prepared",
            question_count=len(questions),
            needs_clarification=needs_clarification,
        ),
    }


def citizen_confirmation_node(state: ComplaintState) -> Dict[str, Any]:
    """Node 3: Enforce the explicit, authenticated confirmation boundary.

    Reached only after ``interrupt_before`` resumes with an authenticated
    confirmation event. Confirmation is NEVER derived from complaint text.
    """
    event = state.get("confirmation_event", {}) or {}
    confirmed = bool(state.get("citizen_confirmed")) and (event.get("confirmed") is True) \
        and bool(event.get("actor")) and (event.get("authenticated") is True)

    reason = "CONFIRMED" if confirmed else "NO_AUTHENTICATED_CONFIRMATION"
    return {
        "citizen_confirmed": confirmed,
        "audit_trace": _audit(
            state, "citizen_confirmation", "confirmation_evaluated",
            outcome=reason,
            actor="citizen" if confirmed else "none",
        ),
    }


def policy_gate_node(state: ComplaintState) -> Dict[str, Any]:
    """Node 4: Deterministic Category Master policy (app.policy), no LLM.

    Two hard rules fixed after independent review:
      * Protected *meaning* (e.g. exposed wire, women/child safety) is ENFORCED:
        it forces human review and becomes the effective category sent to the
        backend, even when the E5 candidate is a non-protected category or E5 is
        unavailable. Protection must not depend on the ranking model.
      * Raw E5 cosine is never policy confidence. Routing uses a deterministic
        confidence derived from the classifier's abstention reason; the cosine
        remains in state as advisory evidence only.
    """
    from app.intake.classifier import (
        _load_category_master,
        _build_category_representations,
        _detect_protected_by_meaning,
        _load_protected_categories,
    )

    persisted = state.get("confirmed_operation") or {}
    if persisted:
        snapshot = persisted["policy_snapshot"]
        protected = bool(
            snapshot["sensitive"]
            or snapshot["identity_hiding"]
            or persisted.get("protected_disclosure_review", False)
        )
        human_review = persisted["status"] == "HUMAN_REVIEW" or protected
        route = "human_review" if human_review else "eligible"
        return {
            "candidate_category_id": persisted["category_id"],
            "effective_category_id": persisted.get(
                "effective_category_id",
                snapshot.get("category_id", persisted["category_id"]),
            ),
            "policy_confidence": 1.0,
            "policy_snapshot": snapshot,
            "is_protected": protected,
            "human_review_required": human_review,
            "policy_rule": persisted["policy_rule"],
            "route": route,
            "audit_trace": _audit(
                state, "policy_gate", "persisted_policy_observed",
                policy_rule=persisted["policy_rule"],
                human_review=human_review,
                is_protected=protected,
                sensitive=bool(snapshot["sensitive"]),
                identity_hiding=bool(snapshot["identity_hiding"]),
                auto_resolution_allowed=bool(snapshot["auto_resolution_allowed"]),
                grievance_id=persisted["grievance_id"],
            ),
        }

    candidate = state.get("candidate_category_id")
    protected_ids = _load_protected_categories()

    # --- Deterministic confidence (NOT raw cosine) -------------------------
    # A candidate is only present when the classifier had deterministic lexical
    # support (it abstains to None on LOW_CONFIDENCE/AMBIGUOUS). So presence of a
    # candidate with an OK/SENSITIVE_HUMAN_ONLY abstention is the evidence.
    abstention = str((state.get("draft") or {}).get("abstention_reason", ""))
    policy_confidence = 1.0 if abstention in {"OK", "SENSITIVE_HUMAN_ONLY"} else 0.0

    # --- Protected meaning detection (deterministic lexical evidence) ------
    reps = _build_category_representations(_load_category_master())
    meaning = _detect_protected_by_meaning(
        state["raw_description"], None, reps, protected_ids  # e5_vectors=None: lexical only
    )
    meaning_protected = bool(meaning.get("is_protected"))
    meaning_category = (meaning.get("evidence") or {}).get("category_id")

    # Effective category: start from the ranked candidate, override with the
    # protected category id when meaning detection found a reliable one.
    effective = candidate
    if meaning_protected and meaning_category in protected_ids:
        effective = meaning_category

    # Flags are read from the EFFECTIVE category (separate authoritative flags).
    flags = protected_ids.get(effective or "", {}) if effective else {}
    sensitive = bool(flags.get("sensitive", False))
    identity_hiding = bool(flags.get("identity_hiding", False))
    auto_resolution_allowed = bool(flags.get("auto_resolution_allowed", False))

    is_protected = sensitive or identity_hiding or meaning_protected

    policy = CategoryPolicy(
        category_id=effective or "UNKNOWN",
        sensitive=sensitive,
        identity_hiding=identity_hiding,
        auto_resolution_allowed=auto_resolution_allowed,
    )
    decision = requires_human_review(policy, policy_confidence)

    force_review = meaning_protected

    if force_review or decision.human_review or not decision.allowed:
        route = "human_review"
    else:
        route = "eligible"

    human_review_required = bool(decision.human_review or force_review)
    policy_rule = decision.rule if decision.human_review else (
        "SENSITIVE_HUMAN_ONLY" if meaning_protected else decision.rule
    )

    return {
        "is_protected": is_protected,
        "effective_category_id": effective,
        "policy_confidence": policy_confidence,
        "policy_snapshot": {
            "category_id": policy.category_id,
            "sensitive": sensitive,
            "identity_hiding": identity_hiding,
            "auto_resolution_allowed": auto_resolution_allowed,
        },
        "human_review_required": human_review_required,
        "policy_rule": policy_rule,
        "route": route,
        "audit_trace": _audit(
            state, "policy_gate", "policy_evaluated",
            policy_rule=policy_rule,
            human_review=human_review_required,
            is_protected=is_protected,
            sensitive=sensitive,
            identity_hiding=identity_hiding,
            auto_resolution_allowed=auto_resolution_allowed,
            reason_code=decision.reason,
            protected_override=meaning_protected and effective != candidate,
        ),
    }


def retrieval_node(state: ComplaintState) -> Dict[str, Any]:
    """Node 5: M1 privacy-filtered semantic case memory; cannot override policy."""
    from app.retrieval.query import search
    from app.retrieval.index import redact

    candidate = state.get("effective_category_id") or state.get("candidate_category_id")
    if state.get("is_protected"):
        return {
            "retrieval_ids": [],
            "supporting_cases": [],
            "retrieval_mode": "PROTECTED_REVIEW",
            "audit_trace": _audit(state, "retrieval", "skipped", reason="protected_review"),
        }
    if not candidate:
        return {
            "retrieval_ids": [],
            "supporting_cases": [],
            "retrieval_mode": "NO_CANDIDATE",
            "audit_trace": _audit(state, "retrieval", "skipped", reason="no_candidate"),
        }

    # Redact identifiers before embedding (defence in depth even though the
    # model is local). search() normalizes internally and never gates policy; it
    # labels its mode honestly and excludes protected records at index build.
    context = search(redact(state["raw_description"]), k=5)
    mode = str(context.get("mode", "lexical_fallback"))
    excluded = int((context.get("stats") or {}).get("excluded_protected", 0))

    supporting: List[Dict[str, Any]] = []
    for row in context.get("results", []):
        supporting.append({
            "historical_grievance_id": row.get("historical_grievance_id", ""),
            "category_id": row.get("category_id", ""),
            "score": row.get("score", 0.0),
        })

    return {
        "retrieval_ids": [c["historical_grievance_id"] for c in supporting],
        "supporting_cases": supporting,
        "retrieval_mode": mode,
        "audit_trace": _audit(
            state, "retrieval", "cases_retrieved",
            count=len(supporting),
            mode=mode,
            protected_records_excluded_at_index=excluded,
        ),
    }


def decision_node(state: ComplaintState) -> Dict[str, Any]:
    """Node 6: Route eligible / human-review / denied separately.

    Both eligible and human-review cases are SUBMITTED (important: human review
    must not block legitimate filing). The backend decides assignment vs review.
    Only a confirmed case with a usable category reaches submission.
    """
    candidate = state.get("effective_category_id") or state.get("candidate_category_id")
    confirmed = state.get("citizen_confirmed", False)

    if not confirmed:
        route = "denied"
    elif not candidate:
        route = "denied"  # cannot file with no category; abstain honestly
    else:
        route = state.get("route", "human_review")

    return {
        "route": route,
        "audit_trace": _audit(
            state, "decision", "routed",
            route=route,
            citizen_confirmed=confirmed,
            candidate_present=bool(candidate),
            review_overrides_policy=False,
        ),
    }


def action_node(state: ComplaintState) -> Dict[str, Any]:
    """Observe a verified operation without performing business mutations.

    The citizen confirm endpoint is the only workflow boundary authorized to
    persist routing or work orders. The graph reports that result only after
    the endpoint supplies its server-derived operation metadata.
    """
    persisted = state.get("confirmed_operation") or {}
    if not state.get("citizen_confirmed") or not persisted:
        result = {
            "status": "NOT_DISPATCHED",
            "real_call": False,
            "reason": "citizen_confirm_endpoint_required",
        }
        action = "not_dispatched"
    else:
        result = {
            "status": persisted["status"],
            "real_call": True,
            "success": True,
            "operation": "existing_citizen_confirm_result",
            "grievance_id": persisted["grievance_id"],
            "policy_rule": persisted["policy_rule"],
            "work_order_created": persisted["work_order_created"],
        }
        action = "persisted_result_observed"
    return {
        "action_result": result,
        "audit_trace": _audit(
            state, "action", action,
            grievance_id=persisted.get("grievance_id"),
            backend_status=result["status"],
            real_call=result["real_call"],
            success=result.get("success", False),
        ),
    }


def audit_node(state: ComplaintState) -> Dict[str, Any]:
    """Node 8: Safe, auditable record incl. auto-close decision."""
    flags = state.get("policy_snapshot", {})
    policy = CategoryPolicy(
        category_id=flags.get("category_id", "UNKNOWN"),
        sensitive=bool(flags.get("sensitive", False)),
        identity_hiding=bool(flags.get("identity_hiding", False)),
        auto_resolution_allowed=bool(flags.get("auto_resolution_allowed", False)),
    )
    # This graph observes the transaction but cannot accept a citizen verdict.
    simulated = state.get("action_result", {}).get("status") == "AWAITING_CITIZEN"
    # Use deterministic policy_confidence, never raw E5 cosine.
    close_decision = evaluate_auto_close(
        policy,
        ClosureEvidence(
            work_order_completed=simulated,
            simulated_routing_verified=simulated,
            officer_completion_verified=False,
            citizen_confirmed_fixed=False,
        ),
        state.get("policy_confidence", 0.0),
    )

    return {
        "auto_close_decision": {
            "allowed": close_decision.allowed,
            "rule": close_decision.rule,
            "reason_code": close_decision.reason,
        },
        "audit_trace": _audit(
            state, "audit", "record_finalized",
            route=state.get("route"),
            auto_close_allowed=close_decision.allowed,
            auto_close_rule=close_decision.rule,
            human_review_required=state.get("human_review_required"),
            trace_length=len(state.get("audit_trace", [])),
        ),
    }


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------

def build_complaint_graph(checkpointer: Optional[BaseCheckpointSaver] = None):
    """Build and compile the staged StateGraph with real conditional routing."""
    builder = StateGraph(ComplaintState)

    for name, node in (
        ("intake", intake_node),
        ("clarification", clarification_node),
        ("citizen_confirmation", citizen_confirmation_node),
        ("policy_gate", policy_gate_node),
        ("retrieval", retrieval_node),
        ("decision", decision_node),
        ("action", action_node),
        ("audit", audit_node),
    ):
        builder.add_node(name, node)

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "clarification")

    # Clarification: if details still missing and citizen has not responded, halt.
    builder.add_conditional_edges(
        "clarification",
        lambda s: "await_input" if s.get("needs_clarification") else "confirm",
        {"await_input": END, "confirm": "citizen_confirmation"},
    )

    # Confirmation gate: unconfirmed → halt (hard boundary).
    builder.add_conditional_edges(
        "citizen_confirmation",
        lambda s: "halt" if not s.get("citizen_confirmed") else "proceed",
        {"halt": END, "proceed": "policy_gate"},
    )

    builder.add_edge("policy_gate", "retrieval")
    builder.add_edge("retrieval", "decision")

    # Decision: only actionable routes proceed; others go straight to audit.
    builder.add_conditional_edges(
        "decision",
        lambda s: "act" if s.get("route") in {"eligible", "human_review"} else "audit",
        {"act": "action", "audit": "audit"},
    )

    builder.add_edge("action", "audit")
    builder.add_edge("audit", END)

    # interrupt_before guarantees confirmation is a real pause/resume boundary.
    return builder.compile(
        checkpointer=checkpointer or MemorySaver(),
        interrupt_before=["citizen_confirmation"],
    )


def confirmation_event(*, confirmed: bool, authenticated: bool, actor: str) -> Dict[str, Any]:
    """Build a confirmation event. NO default that fabricates citizen consent.

    The caller (an authenticated UI/API boundary) must supply every field. The
    graph's confirmation node is a *workflow* gate; the REAL authorization
    boundary is the backend's token-verified ``POST /api/grievances/{gid}/confirm``.
    Nothing here derives confirmation from complaint text.
    """
    return {
        "confirmed": confirmed is True,
        "authenticated": authenticated is True,
        "actor": str(actor or ""),
    }


def validate_workflow_thread(
    thread_id: str,
    *,
    description: str,
    broad_location: str,
    db_path: str,
) -> bool:
    """Validate a citizen intake checkpoint before linking it to a server draft."""
    config = {"configurable": {"thread_id": thread_id}}
    with SqliteSaver.from_conn_string(db_path) as checkpointer:
        graph = build_complaint_graph(checkpointer)
        snapshot = graph.get_state(config)
    if not snapshot or not snapshot.values:
        return False
    return (
        snapshot.values.get("actor_user_id") is None
        and snapshot.values.get("raw_description") == description.strip()
        and snapshot.values.get("broad_location") == broad_location.strip()
        and "citizen_confirmation" in snapshot.next
        and not snapshot.values.get("citizen_confirmed")
    )


def run_graph(
    description: str,
    *,
    language: str = "en",
    broad_location: str = "Nanded",
    clarification_response: str = "",
    confirmation_event: Optional[Dict[str, Any]] = None,
    thread_id: Optional[str] = None,
    actor_user_id: Optional[int] = None,
    db_path: Optional[str] = None,
    confirmed_operation: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Run or restore an advisory graph using durable SQLite checkpoints.

    A graph payload alone is never accepted as citizen consent. Continuation
    requires the confirmed operation assembled by the token/account-verified
    grievance endpoint; graph nodes only observe that already-persisted result.
    """
    confirmed = bool(confirmation_event and confirmation_event.get("confirmed") is True)
    if confirmed != bool(confirmed_operation) or (confirmed and not thread_id):
        raise WorkflowAccessDenied(
            "Citizen confirmation must use the token-verified grievance confirm endpoint"
        )
    if confirmed_operation:
        required = {
            "grievance_id", "category_id", "status", "policy_rule",
            "work_order_created", "policy_snapshot",
        }
        policy_fields = {
            "sensitive", "identity_hiding", "auto_resolution_allowed",
        }
        if (
            not required.issubset(confirmed_operation)
            or (confirmed_operation["status"] not in {"ASSIGNED", "HUMAN_REVIEW"}
                and not (confirmed_operation["status"] == "AWAITING_CITIZEN"
                         and confirmed_operation.get("simulated_service") == "SIMULATED_ROUTING_VERIFIED"
                         and confirmed_operation["work_order_created"] is True
                         and confirmed_operation.get("protected_disclosure_review") is False
                         and confirmed_operation["policy_snapshot"].get("auto_resolution_allowed") is True
                         and confirmed_operation["policy_snapshot"].get("sensitive") is False
                         and confirmed_operation["policy_snapshot"].get("identity_hiding") is False))
            or not policy_fields.issubset(confirmed_operation["policy_snapshot"])
        ):
            raise WorkflowConflict("Verified confirmation result is incomplete")

    started = time.perf_counter()
    thread = thread_id or uuid.uuid4().hex
    config = {"configurable": {"thread_id": thread}}
    checkpoint_path = str(
        db_path
        or os.environ.get("NIVARAN_DB_PATH")
        or (Path(__file__).resolve().parents[3] / "nivarandemo.sqlite3")
    )

    initial = _initial_state(
        description, language, broad_location,
        clarification_response=clarification_response,
        confirmed=False,
    )
    initial["actor_user_id"] = actor_user_id

    def safe_final(values: Dict[str, Any]) -> Dict[str, Any]:
        """Project a run's values into a compact, audit-safe result."""
        action = values.get("action_result") or {}
        if not action:
            action = {"status": "NOT_REACHED", "real_call": False}
        return {
            "route": values.get("route"),
            "category_candidate": values.get("candidate_category_id"),
            "effective_category_id": values.get("effective_category_id"),
            "candidate_confidence": values.get("candidate_confidence"),
            "policy_confidence": values.get("policy_confidence"),
            "is_protected": values.get("is_protected"),
            "human_review_required": values.get("human_review_required"),
            "policy_rule": values.get("policy_rule"),
            "auto_close_decision": values.get("auto_close_decision", {}),
            "action_result": action,
            "retrieval_mode": values.get("retrieval_mode"),
            "retrieval_ids": values.get("retrieval_ids", []),
        }

    with SqliteSaver.from_conn_string(checkpoint_path) as checkpointer:
        graph = build_complaint_graph(checkpointer)
        snapshot = graph.get_state(config) if thread_id else None
        if thread_id:
            if not snapshot or not snapshot.values:
                raise WorkflowNotFound("Workflow thread does not exist")
            trusted_resume = confirmed and bool(confirmed_operation)
            if (
                snapshot.values.get("actor_user_id") != actor_user_id
                and not (trusted_resume and snapshot.values.get("actor_user_id") is None)
            ):
                raise WorkflowAccessDenied("Workflow thread belongs to another actor")
            if any(
                snapshot.values.get(field) != initial[field]
                for field in ("raw_description", "broad_location")
            ):
                raise WorkflowConflict("Workflow input differs from its saved state")
            values = dict(snapshot.values)
            if trusted_resume:
                saved_operation = values.get("confirmed_operation") or {}
                if saved_operation and saved_operation != confirmed_operation:
                    raise WorkflowConflict("Workflow already contains a different confirmed result")
                if "citizen_confirmation" in snapshot.next:
                    graph.update_state(
                        config,
                        {
                            "citizen_confirmed": True,
                            "confirmation_event": confirmation_event,
                            "confirmed_operation": confirmed_operation,
                            "actor_user_id": actor_user_id,
                        },
                    )
                elif not saved_operation:
                    raise WorkflowConflict("Workflow is not awaiting citizen confirmation")
                values = graph.invoke(None, config=config) or values
                snapshot = graph.get_state(config)
            paused_at = list(snapshot.next) if snapshot else []
            restored = True
        else:
            values = graph.invoke(initial, config=config) or {}
            snapshot = graph.get_state(config)
            paused_at = list(snapshot.next) if snapshot else []
            restored = False

    trail = from_graph_audit(values.get("audit_trace", []), thread_id=thread)
    audit_events = trail.events
    for event in audit_events:
        trace("graph_transition", {
            "component": "agent_graph",
            "scenario": event.get("node"),
            "workflow_status": event.get("action"),
            "retrieval_status": event.get("retrieval_status"),
            "policy_reason": event.get("policy_rule") or event.get("reason_code"),
            "tool_result_status": event.get("tool_result_status") or event.get("outcome"),
            "error_type": event.get("error_code"),
            "real_call": event.get("real_call"),
        })
    trace_dir = os.environ.get("NIVARAN_TRACE_DIR")
    trace_saved = False
    if trace_dir:
        try:
            trail.export_json(str(Path(trace_dir) / (trail.trace_id + ".json")))
            trace_saved = True
        except OSError as exc:
            logger.warning("graph_trace_export_failed error_type=%s", type(exc).__name__)

    llm_advisory = values.get("llm_advisory", {})
    awaiting_confirmation = "citizen_confirmation" in paused_at
    trace("agent_graph_run", {
        "component": "agent_graph",
        "scenario": "restored_thread" if restored else "new_thread",
        "workflow_status": (
            "awaiting_confirmation" if awaiting_confirmation else
            "resumed" if confirmed else "completed"
        ),
        "mode": "langgraph",
        "real_call": bool(llm_advisory.get("real_call")),
        "fallback_used": not bool(llm_advisory.get("real_call")),
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    })

    return {
        "thread_id": thread,
        "trace_id": trail.trace_id,
        "trace_saved": trace_saved,
        "llm_advisory": llm_advisory,
        "paused_at": paused_at,
        "resumed": bool(
            values.get("citizen_confirmed")
            and values.get("confirmed_operation")
            and (values.get("action_result") or {}).get("success")
        ),
        "restored": restored,
        "awaiting_confirmation": awaiting_confirmation,
        "needs_clarification": bool(values.get("needs_clarification")),
        "editable_draft": values.get("draft", {}),
        "open_questions": values.get("open_questions", []),
        "final_state": safe_final(values),
        "audit_trace": values.get("audit_trace", []),
    }


class WorkflowNotFound(Exception):
    """Raised when a caller tries to resume an unknown graph thread."""


class WorkflowAccessDenied(Exception):
    """Raised when an actor tries to resume another actor's graph thread."""


class WorkflowConflict(Exception):
    """Raised when a resume request changes the saved workflow input."""
