"""Fail-closed deterministic safety rules. No LLM is authorized to override these.

Important: caller MUST load CategoryPolicy from the authoritative category table.
The evidence booleans MUST be derived from trusted server-side persisted events,
not accepted directly from a citizen or an LLM tool argument.
"""
from dataclasses import dataclass
from typing import Optional

MIN_CONFIDENCE = 0.85

@dataclass(frozen=True)
class CategoryPolicy:
    category_id: str
    sensitive: bool
    identity_hiding: bool
    auto_resolution_allowed: bool

@dataclass(frozen=True)
class ClosureEvidence:
    work_order_completed: bool
    officer_completion_verified: bool
    citizen_confirmed_fixed: bool
    has_unresolved_dispute: bool = False

@dataclass(frozen=True)
class Decision:
    allowed: bool
    rule: str
    reason: str
    human_review: bool = False
    redact_identity: bool = False


def evaluate_auto_close(
    policy: Optional[CategoryPolicy],
    evidence: ClosureEvidence,
    category_confidence: Optional[float],
) -> Decision:
    """Conservatively allow auto-closure only with complete verified evidence."""
    if policy is None:
        return Decision(False, 'CATEGORY_UNKNOWN', 'Unknown category: manual review required.', True, True)
    if policy.sensitive:
        return Decision(False, 'SENSITIVE_HUMAN_ONLY', 'Sensitive grievance: automatic closure forbidden.', True, policy.identity_hiding)
    if policy.identity_hiding:
        return Decision(False, 'IDENTITY_PROTECTED_HUMAN', 'Identity-protected case requires a human.', True, True)
    if not policy.auto_resolution_allowed:
        return Decision(False, 'AUTO_RESOLUTION_DISABLED', 'The category master forbids auto-resolution.', True)
    if category_confidence is None or not 0 <= category_confidence <= 1 or category_confidence < MIN_CONFIDENCE:
        return Decision(False, 'LOW_CONFIDENCE', 'Category confidence is insufficient.', True)
    if evidence.has_unresolved_dispute:
        return Decision(False, 'OPEN_DISPUTE', 'Citizen dispute prevents closure.', True)
    if not evidence.work_order_completed:
        return Decision(False, 'WORK_INCOMPLETE', 'Creating or assigning a work order is not a resolution.')
    if not evidence.officer_completion_verified:
        return Decision(False, 'EVIDENCE_MISSING', 'No authorized officer completion confirmation.')
    if not evidence.citizen_confirmed_fixed:
        return Decision(False, 'CITIZEN_NOT_CONFIRMED', 'Citizen has not confirmed resolution.')
    return Decision(True, 'PROOFLOCK_PASSED', 'Policy and completion checks satisfied.')


def requires_human_review(policy: Optional[CategoryPolicy], category_confidence: Optional[float]) -> Decision:
    if policy is None:
        return Decision(False, 'CATEGORY_UNKNOWN', 'Unknown category: officer review required.', True, True)
    if policy.sensitive:
        return Decision(False, 'SENSITIVE_HUMAN_ONLY', 'Sensitive grievance: human queue.', True, policy.identity_hiding)
    if policy.identity_hiding:
        return Decision(False, 'IDENTITY_PROTECTED_HUMAN', 'Identity-protected case: human queue.', True, True)
    if category_confidence is None or not 0 <= category_confidence <= 1 or category_confidence < MIN_CONFIDENCE:
        return Decision(False, 'LOW_CONFIDENCE', 'Uncertain classification: human review.', True)
    return Decision(True, 'ROUTING_PERMITTED', 'Routine category can be assigned by the workflow.')
