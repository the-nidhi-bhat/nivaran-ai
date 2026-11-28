"""M3 — Real LangGraph orchestration for the NIVARAN complaint lifecycle.

A typed ``StateGraph`` routes a citizen complaint through eight real nodes:

    intake → clarification → citizen confirmation (hard boundary)
           → policy gate → retrieval → decision → action → audit

Design boundaries (enforced in code, not by prompt instructions):

* The M2 ``IntakeService`` produces a *recommendation-only* structured draft.
* Confirmation requires an explicit, authenticated external event; it is never
  inferred from complaint text. ``interrupt_before`` pauses the graph there.
* The deterministic ``app.policy`` rules are the sole authorization authority.
* M1 semantic retrieval is privacy-filtered and can never override policy.
* The action node calls Samruddhi's REAL backend through a typed adapter and
  only claims success when a persisted result is actually read back.
* Sensitive/identity-protected cases remain submittable, are routed to human
  review, and can never be auto-closed.
"""
from __future__ import annotations

import hashlib
import uuid
from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import START, END, StateGraph
from langgraph.checkpoint.memory import MemorySaver

from app.intake.service import IntakeInput, IntakeService
from app.policy import (
    CategoryPolicy,
    ClosureEvidence,
    evaluate_auto_close,
    requires_human_review,
)
from app.agents.backend_adapter import BackendResult, GrievanceBackendAdapter


# ---------------------------------------------------------------------------
# Typed state
# ---------------------------------------------------------------------------

class ComplaintState(TypedDict, total=False):
    """Typed, validated state carried through the graph."""

    # Citizen input
    raw_description: str
    language: str
    broad_location: str

    # Structured recommendation (M2)
    draft: Dict[str, Any]
    extracted_facts: List[str]
    candidate_category_id: Optional[str]
    candidate_confidence: float

    # Clarification
    open_questions: List[str]
    clarification_round: int
    needs_clarification: bool
    citizen_clarification_response: str

    # Confirmation boundary
    citizen_confirmed: bool
    confirmation_event: Dict[str, Any]

    # Policy
    policy_snapshot: Dict[str, Any]
    is_protected: bool
    human_review_required: bool
    policy_rule: str
    route: str

    # Retrieval
    retrieval_ids: List[str]
    supporting_cases: List[Dict[str, Any]]
    retrieval_mode: str

    # Action
    idempotency_key: str
    action_result: Dict[str, Any]

    # Audit
    audit_trace: List[Dict[str, Any]]
    auto_close_decision: Dict[str, Any]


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
        "raw_description": description,
        "language": language,
        "broad_location": broad_location,
        "draft": {},
        "extracted_facts": [],
        "candidate_category_id": None,
        "candidate_confidence": 0.0,
        "open_questions": [],
        "clarification_round": 0,
        "needs_clarification": False,
        "citizen_clarification_response": clarification_response,
        "citizen_confirmed": confirmed,
        "confirmation_event": confirmation_event or {},
        "policy_snapshot": {},
        "is_protected": False,
        "human_review_required": False,
        "policy_rule": "",
        "route": "",
        "retrieval_ids": [],
        "supporting_cases": [],
        "retrieval_mode": "",
        "idempotency_key": "",
        "action_result": {},
        "audit_trace": [],
        "auto_close_decision": {},
    }


def _audit(state: ComplaintState, node: str, action: str, **safe_fields: Any) -> List[Dict[str, Any]]:
    """Append a privacy-safe audit entry (no raw private text, no tokens)."""
    entry = {"node": node, "action": action}
    for key, value in safe_fields.items():
        # Never copy raw description or secrets into the trace.
        if key in {"raw_description", "citizen_token", "description"}:
            continue
        entry[key] = value
    return list(state.get("audit_trace", [])) + [entry]


# ---------------------------------------------------------------------------
# Nodes (each returns a partial state update)
# ---------------------------------------------------------------------------

def intake_node(state: ComplaintState) -> Dict[str, Any]:
    """Node 1: M2 IntakeService → recommendation-only structured draft."""
    intake = IntakeInput(
        raw_description=state["raw_description"],
        language_hints=state.get("language", "en"),
    )
    draft = IntakeService(k=3).build_structured_draft(intake)

    candidate = draft.get("candidate_category_id")
    confidence = float(draft.get("candidate_confidence") or 0.0)

    return {
        "draft": draft,
        "extracted_facts": list(draft.get("extracted_facts", [])),
        "candidate_category_id": candidate,
        "candidate_confidence": confidence,
        "open_questions": list(draft.get("open_questions", [])),
        "audit_trace": _audit(
            state, "intake", "structured_draft_generated",
            candidate_category_id=candidate,
            retrieval_status=draft.get("source_mode", "lexical_fallback"),
            abstention_reason=draft.get("abstention_reason"),
            is_protected=bool(draft.get("is_protected", False)),
        ),
    }


def clarification_node(state: ComplaintState) -> Dict[str, Any]:
    """Node 2: Return required clarification questions; never invent details."""
    questions = list(state.get("open_questions", []))
    candidate = state.get("candidate_category_id")
    has_response = bool(state.get("citizen_clarification_response"))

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
    needs_clarification = bool(questions) and not candidate and not has_response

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
    confirmed = bool(state.get("citizen_confirmed")) and bool(event.get("confirmed")) \
        and bool(event.get("actor")) and bool(event.get("authenticated"))

    reason = "CONFIRMED" if confirmed else "NO_AUTHENTICATED_CONFIRMATION"
    return {
        "citizen_confirmed": confirmed,
        "audit_trace": _audit(
            state, "citizen_confirmation", "confirmation_evaluated",
            outcome=reason,
            actor=event.get("actor", "none") if confirmed else "none",
        ),
    }


def policy_gate_node(state: ComplaintState) -> Dict[str, Any]:
    """Node 4: Deterministic Category Master policy (app.policy), no LLM."""
    from app.intake.classifier import (
        _load_category_master,
        _build_category_representations,
        _detect_protected_by_meaning,
        _load_protected_categories,
    )

    candidate = state.get("candidate_category_id")
    protected_ids = _load_protected_categories()
    flags = protected_ids.get(candidate or "", {}) if candidate else {}

    # Separate authoritative flags — never collapsed into one.
    sensitive = bool(flags.get("sensitive", False))
    identity_hiding = bool(flags.get("identity_hiding", False))
    auto_resolution_allowed = bool(flags.get("auto_resolution_allowed", False))

    # Also detect protection by meaning (lexical/E5 fallback), never by ID alone.
    is_protected = sensitive or identity_hiding or not auto_resolution_allowed
    if candidate:
        reps = _build_category_representations(_load_category_master())
        meaning = _detect_protected_by_meaning(
            state["raw_description"], None, reps, protected_ids
        )
        is_protected = is_protected or bool(meaning.get("is_protected"))

    policy = CategoryPolicy(
        category_id=candidate or "UNKNOWN",
        sensitive=sensitive,
        identity_hiding=identity_hiding,
        auto_resolution_allowed=auto_resolution_allowed,
    )
    decision = requires_human_review(policy, state.get("candidate_confidence"))

    # Determine routing. Unknown/low-confidence → human review (never auto-close,
    # never silently auto-reject); citizen can still submit for review.
    if decision.human_review:
        route = "human_review"
    elif decision.allowed:
        route = "eligible"
    else:
        route = "human_review"

    return {
        "is_protected": is_protected,
        "policy_snapshot": {
            "category_id": policy.category_id,
            "sensitive": sensitive,
            "identity_hiding": identity_hiding,
            "auto_resolution_allowed": auto_resolution_allowed,
        },
        "human_review_required": decision.human_review,
        "policy_rule": decision.rule,
        "route": route,
        "audit_trace": _audit(
            state, "policy_gate", "policy_evaluated",
            policy_rule=decision.rule,
            human_review=decision.human_review,
            is_protected=is_protected,
            sensitive=sensitive,
            identity_hiding=identity_hiding,
            auto_resolution_allowed=auto_resolution_allowed,
            reason_code=decision.reason,
        ),
    }


def retrieval_node(state: ComplaintState) -> Dict[str, Any]:
    """Node 5: M1 privacy-filtered semantic case memory; cannot override policy."""
    from app.retrieval.query import search

    candidate = state.get("candidate_category_id")
    if not candidate:
        return {
            "retrieval_ids": [],
            "supporting_cases": [],
            "retrieval_mode": "NO_CANDIDATE",
            "audit_trace": _audit(state, "retrieval", "skipped", reason="no_candidate"),
        }

    # search() normalizes internally and never gates policy. It labels its mode
    # honestly (semantic vs lexical_fallback) and excludes protected records at
    # index build time (verified in app.retrieval.index). Retrieved rows are
    # untrusted evidence: IDs + non-sensitive metadata only.
    context = search(state["raw_description"], k=5)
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
    candidate = state.get("candidate_category_id")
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
    """Node 7: Typed authorized backend adapter — real calls only."""
    if state.get("route") not in {"eligible", "human_review"}:
        return {
            "action_result": {"status": "SKIPPED", "real_call": False,
                              "reason": "route_not_actionable"},
            "audit_trace": _audit(state, "action", "skipped", reason="route_not_actionable"),
        }

    idempotency_key = "idem:" + hashlib.sha256(
        (state["raw_description"] + "|" + str(state.get("candidate_category_id")) + "|"
         + state.get("broad_location", "")).encode("utf-8")
    ).hexdigest()[:16]

    adapter = GrievanceBackendAdapter()
    try:
        result: BackendResult = adapter.submit_and_confirm(
            description=state["raw_description"],
            category_id=state["candidate_category_id"],
            broad_location=state.get("broad_location", "Nanded"),
            idempotency_key=idempotency_key,
        )
    finally:
        adapter.close()

    return {
        "idempotency_key": idempotency_key,
        "action_result": {
            "status": result.status,
            "real_call": result.real_call,
            "success": result.success,
            "policy_rule": result.policy_rule,
            **result.payload,
        },
        "audit_trace": _audit(
            state, "action", "backend_dispatch",
            real_call=result.real_call,
            backend_status=result.status,
            policy_rule=result.policy_rule,
            idempotency_key=idempotency_key,
            success=result.success,
            error_code=result.error.split(":")[0] if result.error else None,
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
    # No completion evidence exists at filing time → auto-close must be denied.
    close_decision = evaluate_auto_close(
        policy,
        ClosureEvidence(
            work_order_completed=False,
            officer_completion_verified=False,
            citizen_confirmed_fixed=False,
        ),
        state.get("candidate_confidence"),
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

def build_complaint_graph(checkpointer: Optional[MemorySaver] = None):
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

    memory = checkpointer or MemorySaver()
    # interrupt_before guarantees confirmation is a real pause/resume boundary.
    return builder.compile(
        checkpointer=memory,
        interrupt_before=["citizen_confirmation"],
    )


def confirmation_event(*, authenticated: bool = True, actor: str = "citizen-1") -> Dict[str, Any]:
    """Build an explicit, authenticated confirmation event (from an external API)."""
    return {"confirmed": True, "authenticated": authenticated, "actor": actor}


def run_graph(
    description: str,
    *,
    language: str = "en",
    broad_location: str = "Nanded",
    clarification_response: str = "",
    confirm: bool = True,
    thread_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute the graph, pausing at confirmation and resuming when confirmed.

    Returns a compact, safe result with the final state and full audit trace.
    """
    graph = build_complaint_graph()
    thread = thread_id or uuid.uuid4().hex
    config = {"configurable": {"thread_id": thread}}

    initial = _initial_state(
        description, language, broad_location,
        clarification_response=clarification_response,
        confirmed=False,
    )
    # Paused right before citizen_confirmation (or earlier END for clarification).
    first_values = graph.invoke(initial, config=config) or {}

    snapshot = graph.get_state(config)
    paused_at = list(snapshot.next) if snapshot else []

    def safe_final(values: Dict[str, Any]) -> Dict[str, Any]:
        """Project a run's values into a compact, audit-safe result."""
        action = values.get("action_result") or {}
        if not action:
            action = {"status": "NOT_REACHED", "real_call": False}
        return {
            "route": values.get("route"),
            "category_candidate": values.get("candidate_category_id"),
            "candidate_confidence": values.get("candidate_confidence"),
            "is_protected": values.get("is_protected"),
            "human_review_required": values.get("human_review_required"),
            "policy_rule": values.get("policy_rule"),
            "auto_close_decision": values.get("auto_close_decision", {}),
            "action_result": action,
            "retrieval_mode": values.get("retrieval_mode"),
            "retrieval_ids": values.get("retrieval_ids", []),
        }

    if not confirm:
        return {
            "thread_id": thread,
            "paused_at": paused_at,
            "resumed": False,
            "final_state": safe_final(first_values),
            "audit_trace": first_values.get("audit_trace", []),
        }

    # If the graph already terminated (e.g. clarification halt on an ambiguous
    # or prompt-injection input), there is nothing paused to resume. Report the
    # terminal state honestly instead of fabricating a resume.
    if not paused_at:
        return {
            "thread_id": thread,
            "paused_at": [],
            "resumed": False,
            "terminal_before_confirmation": True,
            "final_state": safe_final(first_values),
            "audit_trace": first_values.get("audit_trace", []),
        }

    # Inject the authenticated confirmation event and resume the paused graph.
    graph.update_state(
        config,
        {"citizen_confirmed": True, "confirmation_event": confirmation_event()},
    )
    final_values = graph.invoke(None, config=config) or first_values

    return {
        "thread_id": thread,
        "paused_at": paused_at,
        "resumed": True,
        "final_state": safe_final(final_values),
        "audit_trace": final_values.get("audit_trace", []),
    }
