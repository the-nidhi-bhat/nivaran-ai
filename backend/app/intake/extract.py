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


def _script_tag(text: str) -> str:
    """Return a simple script identifier: 'latn', 'deva', or 'unknown'."""
    if not text:
        return "unknown"
    # Check for Devanagari range (U+0900–U+097F)
    if any("\u0900" <= ch <= "\u097F" for ch in text):
        return "deva"
    # Check for basic Latin range
    if any(ch.isascii() and ch.isalpha() for ch in text):
        return "latn"
    return "unknown"


def _is_neighborhood_deva(token: str) -> bool:
    """Tentative Devanagari locale heuristic: token starts with a Devanagari
    capitalized character and has length > 1."""
    if len(token) <= 1:
        return False
    # Check if first char is in Devanagari range
    return "\u0900" <= token[0] <= "\u097F"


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
    uses only the standard library (regex, unicodedata).  Script detection
    is minimal: 'latn' (Latin/English) or 'deva' (Devanagari/Hindi/Marathi);
    other scripts are treated as opaque.

    The function does NOT perform OCR or full NLU — it performs lightweight
    keyword-style extraction suitable for a deterministic baseline.  The
    Category Master is authoritative for category resolution; these facts
    are advisory only.
    """
    import re
    import unicodedata

    # --- Script detection ----------------------------------------------------
    script = _script_tag(normalized_description)

    # --- Normalization -------------------------------------------------------
    if script == "deva":
        # For Devanagari: normalize NFC, keep Devanagari characters and spaces,
        # but strip combining marks (Mn) that may appear with vowel signs.
        normalized = unicodedata.normalize("NFC", normalized_description)
        kept = "".join(
            ch for ch in normalized
            if unicodedata.category(ch) != "Mn"
            and (ch.isprintable() or "\u0900" <= ch <= "\u097F")
        )
        # Collapse repeated whitespace
        kept = re.sub(r"\s+", " ", kept).strip()
    else:
        # Latin/ASCII path (existing behavior)
        normalized = unicodedata.normalize("NFD", normalized_description)
        ascii_text = "".join(
            ch for ch in normalized
            if unicodedata.category(ch) != "Mn"
            and ch.isprintable()
        )
        ascii_text = re.sub(r"[^\w\s]", " ", ascii_text)  # remove punctuation
        ascii_text = re.sub(r"\s+", " ", ascii_text).strip()
        kept = ascii_text

    # --- Language-agnostic keyword extraction --------------------------------
    # Split on whitespace, lowercase (casefold for Devanagari), strip.
    if script == "deva":
        # Casefold Devanagari tokens loosely: keep the character,
        # compare case-insensitively via Unicode downcase where applicable.
        tokens = {tok.casefold() for tok in re.findall(r"[\u0900-\u097F]+", kept)}
    else:
        tokens = {tok.lower() for tok in re.findall(r"[\w]+", kept, flags=re.UNICODE) if len(tok) > 2}

    facts: list[ExtractedFact] = []
    open_questions: list[str] = []

    # --- Negation detection (very lightweight, language-agnostic) ----------
    negation_tokens = {"not", "no", "none", "nothing", "never", "n't",
                       "नहीं", "नहीं", "नहीं"}
    has_negation = any(tok in negation_tokens for tok in tokens)

    # --- Broad location (taluka) inference -----------------------------------
    if script == "deva":
        # Devanagari: look for capitalized-like tokens (first char in Devanagari range)
        location_tokens = [tok for tok in tokens if _is_neighborhood_deva(tok)]
    else:
        location_tokens = [tok for tok in tokens if tok[0].isupper() and len(tok) > 1]

    if location_tokens:
        # Take up to 3 tokens as the broad location
        selected = location_tokens[:3]
        # For Devanagari, re-compose from original characters if needed
        value = " ".join(selected)
        facts.append(ExtractedFact(
            field="broad_location",
            value=value,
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

    # --- Category hint (no hard-coded keywords; Category Master authoritative) --
    # Lightweight detection: if the description contains tokens that strongly
    # suggest a category field, flag it as a hint with very low confidence.
    # The Category Master is authoritative.
    category_hint_tokens = tokens & {"shikayat", "shikayat", "complaint",
                                     "problem", "issue", "giri", "vikalp"}
    if category_hint_tokens:
        facts.append(ExtractedFact(
            field="category",
            value=" ".join(sorted(category_hint_tokens)),
            source="keyword",
            confidence=0.1,     # very low — Category Master required
        ))
        open_questions.append(
            "Verify category against the Category Master; no hard-coded mapping."
        )

    # --- Open questions driven by confidence --------------------------------
    # Any fact with confidence < 0.5 should trigger an open question; the
    # caller (service.py) will use the abstention decision to avoid submitting.

    # --- Urgency detection (language-agnostic keywords) --------------------
    urgency_tokens = {"urgent", "asap", "immediately", "critical", "pressing",
                      "तेज", "आपात", "आपातकाल"}
    has_urgency = any(tok in urgency_tokens for tok in tokens)
    if has_urgency:
        open_questions.append(
            "Confirm urgency and whether immediate action is required."
        )

    # --- Severity detection (language-agnostic keywords) -------------------
    severity_tokens = {"serious", "severe", "significant", "major", "minor",
                      "गंभीर", "गम्भीर", "हल्की"}
    has_severity = any(tok in severity_tokens for tok in tokens)
    if has_severity:
        open_questions.append(
            "Confirm severity and impact level."
        )

    # --- Time-reference inference (language-agnostic) ----------------------
    time_tokens = {"today", "yesterday", "last week", "last month", "recently",
                   "some days", "for several", "for many"}
    time_matches = [tok for tok in tokens if tok in time_tokens]
    if time_matches:
        open_questions.append(
            f"Confirm time frame: {', '.join(time_matches)}."
        )

    # --- Affected-population inference (language-agnostic) ----------------
    affected_tokens = {"elderly", "children", "many people", "families",
                      "बुजुर्ग", "बच्चे", "बहुत सारे लोग"}
    affected_matches = [tok for tok in tokens if tok in affected_tokens]
    if affected_matches:
        open_questions.append(
            f"Confirm affected population: {', '.join(affected_matches)}."
        )

    # --- Advisory sentiment (lightweight, language-agnostic) -------------
    sentiment_tokens = {"concerned", "frustrated", "angry", "worried",
                       "चिंतित", "नाराज", "चिंतित"}
    has_sentiment = any(tok in sentiment_tokens for tok in tokens)
    if has_sentiment:
        open_questions.append(
            "Confirm citizen's emotional state and whether advisory tone is needed."
        )

    return facts, open_questions