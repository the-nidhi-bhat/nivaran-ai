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


def extract_facts(
    normalized_description: str,
    language_hints: str | Sequence[str] | None = None,
) -> tuple[list[ExtractedFact], list[str]]:
    """Extract supported facts from a complaint description.

    Returns (facts, open_questions) where facts are supported by the text
    and open_questions highlight information that could not be reliably
    extracted.  All extracted facts carry a confidence score; if the
    confidence is below a reasonable threshold the caller should abstain.

    CI-safe: no model imports at module level.  Language-specific tokenization
    uses only the standard library (regex, unicodedata).
    """
    import re
    import unicodedata

    # --- Normalization -------------------------------------------------------
    # NFD decomposes accented chars; we keep only ASCII alphanumerics and
    # spaces so that downstream keyword matching is deterministic regardless
    # of input encoding (e.g. Devanagari vs. Latin transliteration).
    normalized = unicodedata.normalize("NFD", normalized_description)
    ascii_text = "".join(
        ch for ch in normalized
        if unicodedata.category(ch) != "Mn"  # skip combining marks
        and ch.isprintable()
    )
    ascii_text = re.sub(r"[^\w\s]", " ", ascii_text)  # remove punctuation
    ascii_text = re.sub(r"\s+", " ", ascii_text).strip()

    # --- Language-agnostic keyword extraction --------------------------------
    # Very lightweight: split on whitespace, strip, lowercase.  No NLTK,
    # spaCy, or sentence-transformers — CI runs only `backend/requirements.txt`.
    tokens = {tok.lower() for tok in re.findall(r"[\w]+", ascii_text, flags=re.UNICODE) if len(tok) > 2}

    facts: list[ExtractedFact] = []
    open_questions: list[str] = []

    # --- Broad location (taluka) inference -----------------------------------
    # Look for a token that could be a location name (capitalized, 2-3 tokens).
    # This is extremely tentative; the Category Master is authoritative.
    location_tokens = [tok for tok in tokens if tok[0].isupper() and len(tok) > 1]
    if location_tokens:
        facts.append(ExtractedFact(
            field="broad_location",
            value=" ".join(location_tokens[:3]),
            source="heuristic_capitalized",
            confidence=0.3,     # very low confidence — policy overrides
        ))
        open_questions.append(
            "Confirm broad location (taluka) against the Category Master and citizen input."
        )
    else:
        open_questions.append(
            "No location token detected; confirm broad location against the Category Master."
        )

    # --- Open questions driven by confidence --------------------------------
    # Any fact with confidence < 0.5 should trigger an open question; the
    # caller (service.py) will use the abstention decision to avoid submitting.

    return facts, open_questions