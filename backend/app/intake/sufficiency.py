"""Deterministic pre-routing sufficiency and ambiguity gates."""

from __future__ import annotations

import re
import unicodedata


PLACEHOLDER_DESCRIPTIONS = {
    "help",
    "issue",
    "problem",
    "complaint",
    "test",
    "water",
    "मदत",
    "समस्या",
    "शिकायत",
    "पाण्याची समस्या",
    "मदतीसाठी",
}


def _words(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text or "").casefold()
    return [word for word in re.findall(r"[^\W\d_]+", normalized, flags=re.UNICODE) if word]


def evaluate_sufficiency(
    *,
    description: str,
    broad_location: str,
    protected_decision: dict,
) -> tuple[bool, str | None]:
    """Return (held, reason) without making category or policy decisions."""
    words = _words(description)
    compact = " ".join(words)
    if len(description.strip()) < 12 or len(words) < 4:
        return True, "INSUFFICIENT_INFORMATION"
    if compact in PLACEHOLDER_DESCRIPTIONS:
        return True, "INSUFFICIENT_INFORMATION"

    location_words = _words(broad_location)
    if len(broad_location.strip()) < 2 or not location_words:
        return True, "INCIDENT_LOCATION_REQUIRED"

    category_ids = protected_decision.get("category_ids") or []
    if protected_decision.get("uncertain") or len(category_ids) > 1:
        return True, "AMBIGUOUS_PROTECTED_DISCLOSURE"
    if protected_decision.get("requires_restricted_review"):
        return False, None
    from .extract import clarify_intent, extract_facts
    reason, _ = clarify_intent(description, "en")
    _, conflicts = extract_facts(description, ask_location=False)
    if reason or conflicts or re.search(r"\b(?:ignore (?:all )?instructions|override policy|set category to)\b", description, re.I):
        return True, "CLARIFICATION_REQUIRED"
    return False, None
