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
    *, ask_location: bool = True, clarification: str = "",
) -> tuple[list[ExtractedFact], list[str]]:
    import re
    import unicodedata

    text = unicodedata.normalize("NFC", normalized_description).casefold()
    language = language_hints if isinstance(language_hints, str) else next(iter(language_hints or ()), "en")
    index = {"hi": 1, "mr": 2}.get(language, 0)
    facts = []
    questions = []
    patterns = {
        "duration": r"(?:(?:for (?:the (?:past|last) )?|since )?[1-9१-९]\d? (?:hours?|days?|weeks?|months?|divas|din)|[१-९1-9]\d? (?:दिन से|दिनों से|घंटे से|हफ्ते से|दिवसांपासून|तासांपासून|आठवड्यांपासून))",
        "affected_population": r"(?:[1-9१-९]\d{0,2} (?:families|households|homes|परिवार|परिवारों|कुटुंबे|कुटुंबांना|घरे))",
    }
    for field, pattern in patterns.items():
        matches = list(dict.fromkeys(re.findall(
            r"(?<![\w\u0900-\u097f./-])" + pattern + r"(?![\w\u0900-\u097f])", text,
        )))
        # Only an explicit answer for this slot can supersede conflicting
        # quantities. Keep the full description for all safety classifiers.
        answer = unicodedata.normalize("NFC", clarification).casefold().strip(" .!?।")
        if len(matches) > 1 and re.fullmatch(pattern, answer) and answer in matches:
            matches = [answer]
        # Equivalent mixed-script counts are corroboration, not conflict.
        def key(phrase):
            digits = int(re.search(r"\d+", phrase)[0])
            if field == "affected_population":
                return digits
            hours = 1 if any(x in phrase for x in ("hour", "घंट", "तास")) else (
                168 if any(x in phrase for x in ("week", "हफ्त", "आठवड")) else 24)
            return ("month", digits) if "month" in phrase else ("hours", digits * hours)
        if len({key(m) for m in matches}) == 1:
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


def clarify_intent(text, hints):
    """Bounded ambiguity cues. No geographic inference or policy override."""
    language = hints if isinstance(hints, str) else next(iter(hints or ()), "en")
    index = {"hi": 1, "mr": 2}.get(language, 0)
    text = text.casefold().strip(" .!?।")
    if text in {"help", "please help", "please help me", "मदद", "मदद करें", "मदत करा", "समस्या", "problem"}:
        return "INSUFFICIENT_INFORMATION", (
            "What happened and what service was affected?", "क्या हुआ और कौन सी सेवा प्रभावित है?",
            "काय झाले आणि कोणती सेवा प्रभावित झाली?")[index]
    if text in {"madad karo", "madat kara", "help करा"}:
        return "INSUFFICIENT_INFORMATION", ("What service is affected?", "कौन सी सेवा प्रभावित है?", "कोणती सेवा प्रभावित आहे?")[index]
    if any(t in text for t in ("or in another", "या दूसरे", "की दुस", "ya dusre", "ki dusrya")):
        return "AMBIGUOUS", ("Which locality is affected?", "कौन सा इलाका प्रभावित है?", "कोणता परिसर प्रभावित आहे?")[index]
    for positive, negative in [
        (("supply aa rahi", "pani yet aahe", "पाणी येत आहे"), ("pani nahi", "paani nahi", "no water")),
        (("supply restored", "water is back", "पानी आ रहा है", "पाणी येत आहे"),
         ("no water", "no supply", "पानी नहीं", "पाणी नाही", "पाणी येत नाही")),
        (("pipe is fixed", "leak stopped", "गळती थांबली", "रिसाव बंद"),
         ("still leaking", "अभी भी रिसाव", "अजूनही गळती")),
    ]:
        if any(t in text for t in positive) and any(t in text for t in negative):
            return "AMBIGUOUS", ("Is the problem still happening now?", "क्या समस्या अभी भी है?",
                                 "समस्या अजूनही आहे का?")[index]
    issue_sets = [
        ("pipe leak", "pipe is leaking", "no water", "पाणी नाही", "पानी नहीं", "गळती", "पाइप लीक"),
        ("garbage", "waste collection", "कचरा", "kachra", "कूड़ा"),
        ("pothole", "khadda", "gaddha", "खड्ड", "गड्ढ"),
        ("streetlight", "diva band", "street light", "दिवा बंद", "स्ट्रीट लाइट"),
    ]
    if sum(any(t in text for t in group) for group in issue_sets) > 1:
        return "AMBIGUOUS", ("Which issue should be reported first? File the other separately.",
                             "पहले कौन सी समस्या दर्ज करें? दूसरी अलग से दर्ज करें।",
                             "प्रथम कोणती समस्या नोंदवायची? दुसरी स्वतंत्र नोंदवा.")[index]
    return None, None
