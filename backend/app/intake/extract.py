"""Fact extraction and normalization for Smart Complaint Assistant (M2 Task 2).

Responsibilities:
- Extract supported facts from a normalized, redacted complaint description.
- Produce open questions for missing/uncertain information.
- Defer to the deterministic policy for abstention decisions.
- CI-safe: no numpy / sentence-transformers at module level.

Safety boundaries:
- Recommendation-only: never writes grievances, never sets policy booleans.
- Fail-closed: if extraction cannot confidently support a fact, abstain.
- Redaction applied before any text analysis (handled upstream by service.py).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


# Extracted fact with provenance
@dataclass(frozen=True)
class ExtractedFact:
    field: str          # e.g. "category", "broad_location", "description"
    value: str         # the extracted/normalized value
    source: str        # e.g. "exact_match", "keyword", "lexical", "unclear"
    confidence: float  # 0.0–1.0; 1.0 means exact/deduced, lower means inferred


# Match only bounded statements. Never guess a locality from capitalization or
# Devanagari script, which would convert ordinary words or names into places.
def extract_facts(
    normalized_description: str,
    language_hints: str | Sequence[str] | None = None,
    *, ask_location: bool = True,
) -> tuple[list[ExtractedFact], list[str]]:
    import re
    import unicodedata

    text = unicodedata.normalize("NFC", normalized_description).casefold()
    language = language_hints if isinstance(language_hints, str) else next(iter(language_hints or ()), "en")
    index = {"hi": 1, "mr": 2}.get(language, 0)
    facts = []
    questions = []
    patterns = {
        "duration": r"(?:for (?:the (?:past|last) )?[1-9]\d? (?:hours?|days?|weeks?)|[१-९1-9]\d? (?:दिन से|घंटे से|दिवसांपासून|तासांपासून))",
        "affected_population": r"(?:[1-9१-९]\d{0,2} (?:families|households|परिवार|कुटुंबे|घरे))",
    }
    for field, pattern in patterns.items():
        matches = list(dict.fromkeys(re.findall(
            r"(?<![\w\u0900-\u097f./-])" + pattern + r"(?![\w\u0900-\u097f])", text,
        )))
        if len(matches) == 1:
            facts.append(ExtractedFact(field, matches[0], "explicit_phrase", 1.0))
        elif len(matches) > 1:
            prompts = {
                "duration": ("How long has this issue lasted?", "यह समस्या कब से है?", "ही समस्या किती काळापासून आहे?"),
                "affected_population": ("How many households are affected?", "कितने परिवार प्रभावित हैं?", "किती कुटुंबे प्रभावित आहेत?"),
            }
            questions.append(prompts[field][index])
    if not text.strip():
        questions.append(("What happened?", "क्या हुआ?", "काय झाले?")[index])
    elif ask_location and not facts and not questions:
        questions.append(("Where did this happen?", "यह कहाँ हुआ?", "हे कुठे घडले?")[index])
    return facts, questions
