"""Abstention decision for Smart Complaint Assistant (M2 Task 2).

Responsibilities:
- Given extracted facts and open questions, decide whether the assistant
  should abstain (produce no draft submission) or proceed to recommendation.
- Fail-closed: any uncertainty or low confidence → abstain.
- Recommendation-only: never writes grievances, never sets policy.
- CI-safe: no heavy imports; uses only policy constant MIN_CONFIDENCE.

Safety boundaries (from Global Constraints):
- Protected categories (C010, C017, C018, C026, C030) → human-only, never auto-close.
- Assistant is recommendation-only; never writes grievances; no auto-submit.
- Fail-closed: candidate confidence below policy MIN_CONFIDENCE abstains;
  uncertain/insufficient drafts are never submitted downstream.
"""

from __future__ import annotations

from app.policy import MIN_CONFIDENCE


def should_abstain(
    *,
    confidence: float,
    abstention_reason: str | None = None,
    protected_category: bool = False,
    open_question_count: int = 0,
) -> tuple[bool, str | None]:
    """Determine whether the assistant should abstain from producing a draft.

    Returns (abstain, reason) where:
    - abstain=True  → do not submit a draft; present safe fallback to citizen.
    - abstain=False → proceed to recommendation (still recommendation-only).

    Fail-closed rules (any one triggers abstention):
    1. confidence < MIN_CONFIDENCE (0.85) → LOW_CONFIDENCE
    2. protected_category=True  → SENSITIVE_HUMAN_ONLY
    3. open_question_count > 0  → insufficient information; need clarification
    4. abstention_reason already set (non-None) → use it

    Recommendation-only: even when abstain=False, the output is a recommendation
    only; the deterministic policy (app.policy) remains the sole authority over
    any action, including grievance creation and closure.
    """
    # Rule 1: confidence below threshold → abstain
    if confidence < MIN_CONFIDENCE:
        return True, "LOW_CONFIDENCE"

    # Rule 2: protected category → human-only
    if protected_category:
        return True, "SENSITIVE_HUMAN_ONLY"

    # Rule 3: open questions → need clarification; abstain
    if open_question_count > 0:
        return True, "INSUFFICIENT_INFORMATION"

    # Rule 4: explicit abstention reason
    if abstention_reason is not None:
        return True, abstention_reason

    # Default: proceed (but still recommendation-only)
    return False, None