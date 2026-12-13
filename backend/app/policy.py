"""Fail-closed deterministic safety rules. No LLM is authorized to override these.

Important: caller MUST load CategoryPolicy from the authoritative category table.
The evidence booleans MUST be derived from trusted server-side persisted events,
not accepted directly from a citizen or an LLM tool argument.
"""
from dataclasses import dataclass
import csv
import re
from pathlib import Path
from typing import Optional

MIN_CONFIDENCE = 0.85
_DEFAULT_CATEGORY_MASTER = Path(__file__).resolve().parents[2] / 'data' / 'grievance_category_master.csv'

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
    simulated_routing_verified: bool = False

@dataclass(frozen=True)
class Decision:
    allowed: bool
    rule: str
    reason: str
    human_review: bool = False
    redact_identity: bool = False


def evaluate_category_policy(category_id: str, data_dir: str | Path | None = None) -> dict:
    """Return policy metadata for one category from the authoritative Category Master."""
    normalized_id = str(category_id or '').strip().upper()
    if not re.fullmatch(r'C\d{3,}', normalized_id):
        raise ValueError('Invalid category ID')

    csv_path = Path(data_dir) / 'grievance_category_master.csv' if data_dir else _DEFAULT_CATEGORY_MASTER
    with csv_path.open(encoding='utf-8-sig', newline='') as fp:
        for row in csv.DictReader(fp):
            if str(row.get('category_id') or '').strip().upper() != normalized_id:
                continue
            try:
                sla_days = int(row['sla_days'])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f'Invalid SLA for category {normalized_id}') from exc
            if sla_days < 1:
                raise ValueError(f'Invalid SLA for category {normalized_id}')
            return {
                'category_id': normalized_id,
                'sensitive': str(row.get('sensitive', '')).strip().lower() == 'true',
                'identity_hiding': str(row.get('identity_hiding', '')).strip().lower() == 'true',
                'auto_resolution_allowed': str(row.get('auto_resolution_allowed', '')).strip().lower() == 'true',
                'sla_days': sla_days,
                'responsible_department_id': str(row.get('responsible_department_id') or '').strip(),
            }
    raise ValueError(f'Unknown category {normalized_id}')


def evaluate_auto_close(
    policy: Optional[CategoryPolicy],
    evidence: ClosureEvidence,
    category_confidence: Optional[float],
    *,
    citizen_category_confirmed: bool = False,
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
    if not citizen_category_confirmed and (
        category_confidence is None
        or not 0 <= category_confidence <= 1
        or category_confidence < MIN_CONFIDENCE
    ):
        return Decision(False, 'LOW_CONFIDENCE', 'Category confidence is insufficient.', True)
    if evidence.has_unresolved_dispute:
        return Decision(False, 'OPEN_DISPUTE', 'Citizen dispute prevents closure.', True)
    if not evidence.work_order_completed:
        return Decision(False, 'WORK_INCOMPLETE', 'Creating or assigning a work order is not a resolution.')
    if not (evidence.officer_completion_verified or evidence.simulated_routing_verified):
        return Decision(False, 'EVIDENCE_MISSING', 'No authorized officer completion confirmation.')
    if not evidence.citizen_confirmed_fixed:
        return Decision(False, 'CITIZEN_NOT_CONFIRMED', 'Citizen has not confirmed resolution.')
    return Decision(True, 'PROOFLOCK_PASSED', 'Policy and completion checks satisfied.')


def requires_human_review(
    policy: Optional[CategoryPolicy],
    category_confidence: Optional[float],
    *,
    citizen_category_confirmed: bool = False,
) -> Decision:
    if policy is None:
        return Decision(False, 'CATEGORY_UNKNOWN', 'Unknown category: officer review required.', True, True)
    if policy.sensitive:
        return Decision(False, 'SENSITIVE_HUMAN_ONLY', 'Sensitive grievance: human queue.', True, policy.identity_hiding)
    if policy.identity_hiding:
        return Decision(False, 'IDENTITY_PROTECTED_HUMAN', 'Identity-protected case: human queue.', True, True)
    if not citizen_category_confirmed and (
        category_confidence is None
        or not 0 <= category_confidence <= 1
        or category_confidence < MIN_CONFIDENCE
    ):
        return Decision(False, 'LOW_CONFIDENCE', 'Uncertain classification: human review.', True)
    return Decision(True, 'ROUTING_PERMITTED', 'Routine category can be assigned by the workflow.')
