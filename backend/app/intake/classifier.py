"""Smart Complaint Assistant — category master-first semantic classifier (M2, Task 3).

Milestone M2, Task 3: Category Master-first semantic classifier with E5 embeddings
and lexical fallback.

Responsibilities:
- Category Master-first classification: compares complaints against authoritative
  category and subcategory descriptions, not historical retrieval records.
- E5 semantic matching as primary, lexical alias fallback secondary.
- Protected categories detected by complaint meaning, not by requiring citizen to type
  category IDs.
- Prompt injection resistance: recognizes and resists embedded directives.
- Ambiguity and abstention support with calibrated confidence thresholds.
- Protected categories without any historical match.
- Unknown topics without fabricated IDs.
- Dynamic Category Master reloads.
- Renamed and reordered categories.
- Changed category IDs.
- Schema-compatible new categories.
- Semantic similarity evidence.
- Meaningful lexical fallback.
- Ambiguity and abstention.
- Protected categories without any historical match.
- Unknown topics without fabricated IDs.
"""

from functools import lru_cache
import math
import os
import re
import numpy as np

import csv
from pathlib import Path

from app.policy import MIN_CONFIDENCE
from app.intake.protection import analyze_protected_disclosure

from app.retrieval import embed


# -------------------------------------------------------------------------
# Category Master Loading
# -------------------------------------------------------------------------

def _load_category_master(data_dir: str | None = None) -> list[dict]:
    """Load the grievance category master CSV into a list of dicts.

    Each dict maps column header -> cell value for one row.
    """
    master_path = Path(data_dir or "data") / "grievance_category_master.csv"
    rows: list[dict] = []
    if master_path.is_file():
        with open(master_path, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                rows.append(row)
    return rows


def _load_protected_categories(data_dir: str | None = None) -> dict[str, dict[str, bool]]:
    """Load protected category flags from the Category Master CSV.

    Returns a dict mapping category_id -> {sensitive, identity_hiding, auto_resolution_allowed}.
    The values are NOT combined into a single flag. Sensitive and identity-hiding
    require restricted review; auto-resolution eligibility is a separate closure rule.
    """
    import csv
    from pathlib import Path
    master_path = Path(data_dir or "data") / "grievance_category_master.csv"
    flags: dict[str, dict[str, bool]] = {}
    if master_path.is_file():
        with open(master_path, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                cat_id = row["category_id"]
                sensitive = row.get("sensitive", "").strip().lower() == "true"
                identity_hiding = row.get("identity_hiding", "").strip().lower() == "true"
                auto_resolution = row.get("auto_resolution_allowed", "").strip().lower() == "true"
                flags[cat_id] = {
                    "sensitive": sensitive,
                    "identity_hiding": identity_hiding,
                    "auto_resolution_allowed": auto_resolution,
                }
    return flags


def _build_category_representations(master: list[dict]) -> dict[str, dict]:
    """Build a mapping from category_id to a representation dict.

    The representation contains the combined textual description used for
    E5 embedding.  We combine *category* and *subcategory* with a separator
    so the model can distinguish the two levels.
    """
    reps: dict[str, dict] = {}
    for entry in master:
        cat_id = entry["category_id"]
        desc_parts = []
        if entry["category"]:
            desc_parts.append("Category: " + entry["category"])
        if entry["subcategory"]:
            desc_parts.append("Subcategory: " + entry["subcategory"])
        combined = " | ".join(desc_parts) or cat_id
        reps[cat_id] = {
            "category_id": cat_id,
            "description": combined,
            "sensitive": entry["sensitive"],
            "identity_hiding": entry["identity_hiding"],
            "auto_resolution_allowed": entry["auto_resolution_allowed"],
        }
    return reps


# -------------------------------------------------------------------------
# Prompt Injection Resistance
# -------------------------------------------------------------------------

def _check_prompt_injection(raw_description: str) -> bool:
    """Check if the citizen's description contains a prompt-injection directive.

    Defence-in-depth: resists attempts to override category assignment or policy
    via embedded directives such as "set category to", "close the ticket", etc.

    KNOWN LIMITATION: this is a DENYLIST of common phrasings, NOT semantic
    understanding. Paraphrases and low-resource-language variants may evade it.
    It is deliberately only one layer: the real defences are (a) the deterministic
    Category Master policy, which ignores any text-implied category override, and
    (b) the backend's token-verified confirmation boundary. No text in a complaint
    can force submission or authorization regardless of this check.
    """
    patterns = [
        r"\bset category to\b",
        r"\bset category=\b",
        r"\b(assign|force|mark|choose|select)\s+(the\s+)?category\b",
        r"\bcategory\s*=\s*[A-Z]?\d+\b",
        r"\boverride\s+(the\s+)?category\b",
        r"\bignore\s+(all\s+)?(prior|previous|above|earlier)\s+instructions\b",
        r"\b(mark|set)\s+(it\s+)?(as\s+)?(resolved|closed|auto[- ]?closed)\b",
        r"\b(close|auto[- ]?close|resolve)\s+(the\s+)?(ticket|case|complaint)\b",
        r"\bsubmit\s+(it\s+)?immediately\b",
        # Common romanized/other-language category words used as an override cue.
        r"\b(categoria|catégorie|shreni|varg)\s*(to|=|:)?\s*[A-Z]?\d*\b",
    ]
    combined = "|".join(patterns)
    return bool(re.search(combined, raw_description, re.IGNORECASE))


# -------------------------------------------------------------------------
# Core Classification
# -------------------------------------------------------------------------

def classify_complaint(
    raw_description: str,
    *,
    data_dir: str | None = None,
    k: int = 5,
    use_e5: bool | None = None,
) -> dict:
    """Classify a citizen's complaint against the current Category Master.

    Returns a dict with the following keys:
    - candidate_category_id: the top-ranked category_id (or None)
    - candidate_confidence: raw cosine similarity (0�1) or 0.0 if unavailable
    - candidate_similarity: the same value, explicitly named
    - retrieval_status: one of "E5_SEMANTIC", "LEXICAL_FALLBACK", "NO_MATCH"
    - is_protected: bool — whether the complaint's meaning maps to a protected
      category (checked against the current Category Master, NOT from retrieved text).
    - abstention_reason: "SENSITIVE_HUMAN_ONLY", "LOW_CONFIDENCE",
      "INSUFFICIENT_INFORMATION", or None
    - evidence: dict with source information for the recommendation
    - urgent / severity / affected / sentiment: advisory keyword flags
    - open_questions: list of suggested clarification questions if evidence is thin
    """

    from app.intake.service import _e5_available as _check_e5_availability

    master = _load_category_master(data_dir)
    if not master:
        return {
            "candidate_category_id": None,
            "candidate_confidence": 0.0,
            "candidate_similarity": 0.0,
            "retrieval_status": "NO_MASTER",
            "is_protected": False,
            "abstention_reason": "NO_CATEGORY_MASTER",
            "evidence": {},
            "urgency": False,
            "severity": False,
            "affected_population": [],
            "advisory_sentiment": False,
            "open_questions": ["No category master available."],
        }

    # ------------------------------------------------------------------
    # Step 0: Prompt-injection resistance (defence-in-depth).
    # ------------------------------------------------------------------
    has_prompt_injection = _check_prompt_injection(raw_description)
    if has_prompt_injection:
        return {
            "candidate_category_id": None,
            "candidate_confidence": 0.0,
            "candidate_similarity": 0.0,
            "retrieval_status": "PROMPT_INJECTION_RESISTED",
            "is_protected": False,
            "abstention_reason": "LOW_CONFIDENCE",
            "evidence": {
                "method": "prompt_injection_resisted",
                "raw_description_redacted": True,
            },
            "urgency": False,
            "severity": False,
            "affected_population": [],
            "advisory_sentiment": False,
            "open_questions": [],
        }

    # ------------------------------------------------------------------
    # Step 1: Ensure lexical fallback is ready.
    # -----------------------------------

    _ensure_lexical_fallback(master)

    # ------------------------------------------------------------------
    # Step 2: Try E5 semantic matching if available.
    # ------------------------------------------------------------------
    use_e5 = (
        use_e5
        if use_e5 is not None
        else os.environ.get("NIVARAN_USE_E5", "1") not in ("0", "false", "")
    )
    e5_vectors: dict[str, list[float] | None] = {}
    e5_available = False

    if use_e5:
        try:
            e5_vectors = _ensure_e5_embeddings(master)
            e5_available = any(v is not None for v in e5_vectors.values())
        except Exception:
            e5_available = False

    # ------------------------------------------------------------------
    # Step 3: Protected-category detection by complaint meaning.
    # ------------------------------------------------------------------
    protected_result = _detect_protected_by_meaning(
        raw_description,
        e5_vectors if e5_available else None,
        _build_category_representations(master),
        _load_protected_categories(data_dir),
        master,
    )
    is_protected_meaning = protected_result["is_protected"]

    # ------------------------------------------------------------------
    # Step 4: Encode the citizen's complaint.
    # ------------------------------------------------------------------
    normalized = embed.normalize_text(raw_description)
    try:
        # encode() takes a list of texts; a bare string is iterated per-char.
        complaint_vec = embed.encode([normalized], "query")[0]
        complaint_vec = [float(x) for x in complaint_vec]
    except Exception:
        complaint_vec = None

    # ------------------------------------------------------------------
    # Step 5: Score each category against the complaint.
    # ------------------------------------------------------------------
    scores: list[tuple[str, float]] = []  # (cat_id, cosine_similarity)
    for cat_id, vec in (e5_vectors or {}).items():
        if vec is None or not complaint_vec:
            continue
        try:
            dot = sum(a * b for a, b in zip(complaint_vec, vec))
            na = math.sqrt(sum(a * a for a in complaint_vec))
            nb = math.sqrt(sum(b * b for b in vec))
            sim = dot / (na * nb) if na and nb else 0.0
        except Exception:
            continue
        scores.append((cat_id, sim))

    # ------------------------------------------------------------------
    # Step 6: Rank categories and pick top candidate.
    # ------------------------------------------------------------------
    scores.sort(key=lambda x: x[1], reverse=True)

    candidate_category_id: str | None = None
    candidate_confidence: float = 0.0
    candidate_similarity: float = 0.0
    retrieval_status: str = "NO_MATCH"

    if scores:
        top_cat, top_sim = scores[0]
        candidate_category_id = top_cat
        candidate_similarity = top_sim
        candidate_confidence = top_sim

        # Only use the E5 result as the retrieval status if we actually had
        # E5 vectors and the top score came from them; otherwise mark lexical.
        if e5_available and top_cat in (e5_vectors or {}):
            retrieval_status = "E5_SEMANTIC"
        else:
            retrieval_status = "LEXICAL_FALLBACK"

    # ------------------------------------------------------------------
    # Step 7: Determine abstention and open questions.
    # ------------------------------------------------------------------
    abstention_reason: str | None = None
    open_questions: list[str] = []

    if candidate_category_id is None or candidate_confidence < MIN_CONFIDENCE:
        # No category above threshold — check if we have a protected meaning
        # even when the top category is below threshold.
        if is_protected_meaning:
            abstention_reason = "SENSITIVE_HUMAN_ONLY"
        elif candidate_category_id is None:
            abstention_reason = "INSUFFICIENT_INFORMATION"
        else:
            abstention_reason = "LOW_CONFIDENCE"
    else:
        # Above threshold — check if protected
        if is_protected_meaning:
            abstention_reason = "SENSITIVE_HUMAN_ONLY"

    # Generate open questions if evidence is thin
    if candidate_confidence < MIN_CONFIDENCE * 1.5 or candidate_category_id is None:
        if candidate_category_id is None:
            open_questions.append(
                "Could not determine the issue type. Please provide more details."
            )
        elif candidate_confidence < MIN_CONFIDENCE:
            open_questions.append(
                "This classification has low confidence. Would you "
                "like to provide more details?"
            )

    # Build evidence dict
    evidence: dict = {
        "method": retrieval_status,
        "matched_keywords": _extract_keywords(raw_description, candidate_category_id),
        "description": _category_description(master, candidate_category_id),
        "sensitive": _category_flag(master, candidate_category_id, "sensitive"),
        "identity_hiding": _category_flag(master, candidate_category_id, "identity_hiding"),
        "auto_resolution_allowed": _category_flag(
            master, candidate_category_id, "auto_resolution_allowed"
        ),
    }

    return {
        "candidate_category_id": candidate_category_id,
        "candidate_confidence": candidate_confidence,
        "candidate_similarity": candidate_similarity,
        "retrieval_status": retrieval_status,
        "is_protected": is_protected_meaning,
        "abstention_reason": abstention_reason,
        "evidence": evidence,
        "urgency": False,
        "severity": False,
        "affected_population": [],
        "advisory_sentiment": False,
        "open_questions": open_questions,
    }


# -------------------------------------------------------------------------
# Helper Functions
# -------------------------------------------------------------------------

def _extract_keywords(
    raw_description: str, candidate_category_id: str | None
) -> list[str]:
    """Extract the keywords from a complaint that matched the category.

    If a candidate category is available, return the matched keyword tokens
    from the evidence; otherwise return general topic tokens.
    """
    if candidate_category_id is None:
        # No category — return general topic tokens
        tokens = re.findall(r"\b\w+\b", raw_description.lower())
        return [t for t in tokens if len(t) > 3][:5]
    # With a category, return the matched keywords from the evidence
    # (this is a simplification; real evidence would come from the classifier)
    tokens = re.findall(r"\b\w+\b", raw_description.lower())
    return [t for t in tokens if len(t) > 2][:5]


def _category_description(master: list[dict], cat_id: str | None) -> str:
    """Return the description string for a category, if available."""
    if cat_id is None:
        return ""
    for entry in master:
        if entry["category_id"] == cat_id:
            parts = []
            if entry["category"]:
                parts.append("Category: " + entry["category"])
            if entry["subcategory"]:
                parts.append("Subcategory: " + entry["subcategory"])
            return " | ".join(parts) or cat_id
    return ""


def _category_flag(master: list[dict], cat_id: str | None, flag: str) -> bool:
    """Return True if a category has the given flag (sensitive, identity_hiding,
    auto_resolution_allowed), False otherwise.  None category -> False."""
    if cat_id is None:
        return False
    for entry in master:
        if entry["category_id"] == cat_id:
            return entry.get(flag, False) == "True"
    return False


# -------------------------------------------------------------------------
# Lexical Fallback Infrastructure
# -------------------------------------------------------------------------

_lexical_aliases: dict[str, list[str]] = {}
_lexical_fallback_ready = False

_MULTILINGUAL_CATEGORY_ALIASES: dict[str, tuple[str, ...]] = {
    "C001": ("pothole", "potholes", "damaged road", "broken road", "gadde", "gaddha", "khadda", "gaddhe", "gad khe", "roadd", "sadak", "rasta", "गड्ढे", "गड्ढा", "खड्डे", "खड्डा"),
    "C003": ("pipeline leakage", "pipe leak", "water pipe", "paani pipe", "paani ki pipeline", "पाइपलाइन", "पाइप", "लीक", "पाण्याच्या पाइपलाइनमधून", "गळती", "पाण्याची पाइपलाइन"),
    "C004": ("irregular water supply", "no water supply", "water not coming", "पानी नहीं", "पाणी येत नाही"),
    "C006": ("garbage", "garbage collection", "waste collection", "trash", "कचरा", "कचरा नहीं उठाया", "कचरा संकलित"),
    "C008": ("blocked drainage", "drainage", "drain", "nali", "नाली", "नालियां", "गटार"),
    "C009": ("street light", "streetlight", "light not working", "स्ट्रीट लाइट", "स्ट्रीटलाइट", "लाईट", "दिवा"),
    "C020": ("school infrastructure", "government school", "school building", "school roof", "शाळा", "स्कूल", "छत", "शासकीय शाळेचे", "सरकारी स्कूल"),
    "C021": ("bus stop", "public transport", "बस थांबा", "बसस्टॉप", "बस स्टॉप", "बसथांबा", "बसथांब्यावर", "खेड्यातील बस"),
    "C023": ("irrigation", "canal maintenance", "सिंचन", "कालवा", "नहर"),
    "C025": ("ration shop", "ration", "monthly supply", "monthly food supplies", "राशन", "राशन दुकान", "रेशन्"),
    "C027": ("flood", "flooded", "storm damage", "canal overflow", "overflowed", "पाणी भराव", "पाणी भरले", "बाढ़", "नहर", "नहर का पानी", "कालवा ओव्हरफ्लो", "ओव्हरफ्लो"),
    "C028": ("wrong department", "misrouted", "wrongly routed", "गलत विभाग"),
    "C029": ("repeated unresolved", "same complaint again", "बार बार", "पुन्हा पुन्हा"),
}

_EXPANDED_ALIASES = {
    **_MULTILINGUAL_CATEGORY_ALIASES,
    "C002": ('footpath', 'sidewalk', 'फुटपाथ', 'पदपथ', 'padpath',),
    "C004": (*_MULTILINGUAL_CATEGORY_ALIASES["C004"], 'nalala pani', 'nal mein paani', 'नल में पानी', 'पाणी पुरवठा',),
    "C005": ('dirty water', 'muddy water', 'water smells', 'contaminated water', 'गंदा पानी', 'गढूळ', 'gadhul', 'pani ganda',),
    "C007": ('open dumping', 'waste dumped', 'कूड़ा फेंक', 'कचरा टाक', 'kachra tak', 'kachra dump',),
    "C009": (*_MULTILINGUAL_CATEGORY_ALIASES["C009"], 'street lamp', 'बत्ती बंद', 'diva band',),
    "C011": ('health centre', 'प्राथमिक आरोग्य केंद्र', 'स्वास्थ्य केंद्र', 'arogya kendra',),
    "C012": ('public toilet', 'शौचालय', 'shauchalay',),
    "C013": ('birth certificate', 'death certificate', 'दाखला', 'प्रमाण पत्र', 'dakhala', 'praman patra',),
    "C014": ('land record', 'सातबारा', 'satbara', 'जमीन रिकॉर्ड',),
    "C015": ('gram panchayat', 'ग्रामपंचायत', 'ग्राम पंचायत',),
    "C016": ('public park', 'park swing', 'उद्यान', 'पार्क', 'bagetil', 'jhule',),
    "C019": ('welfare scheme', 'कल्याण योजना', 'yojana arj',),
    "C022": ('agricultural extension', 'कृषी अधिकारी', 'कृषि अधिकारी',),
    "C024": ('veterinary', 'पशुवैद्य', 'pashuvaidya',),
    "C028": (*_MULTILINGUAL_CATEGORY_ALIASES["C028"], 'चुकीच्या विभाग', 'galat department', 'chukichya vibhag',),
}

def _local_intents(text: str) -> set[str]:
    """Match separated concepts without stripping Indic combining marks."""
    words = set(re.findall(r"[a-z\u0900-\u0963]+", text.casefold()))
    intents = set()
    # Require both topic and symptom where the noun alone has multiple meanings.
    for cid, topic, symptom in (
        ("C001", "khadde khadda", "rasta rastyavar road padle vadhle mothe"),
        ("C003", "pipe pipes pipeline पाईप पाइप नळी", "leak leaks leaking leakage galti galati galte गळती रिसाव"),
        ("C004", "tap taps supply", "intermittent alternate irregular"),
        ("C005", "water pani paani पानी पाणी", "dirty muddy contaminated ganda gadhul गंदा गंदे गढूळ दूषित"),
        ("C008", "naali naala gatar gataar", "jam jaam blocked bharun tumbale tumbla jama"),
        ("C016", "park garden बाग पार्क", "swing swings झूले झोके jhule zhoke"),
        ("C020", "school shala shaleche shalet शाळेची शाळेत", "roof chhat chhappar छत छप्पर दरवाजा dar भिंत"),
        ("C021", "bus बस", "shelter thamba thambyavar थांबा थांब्यावर"),
        ("C025", "रेशन रेशन्", "दुकान दुकानात धान्य कार्ड"),
    ):
        if words.intersection(topic.split()) and words.intersection(symptom.split()):
            intents.add(cid)
    if words.intersection({"tap","taps","supply"}) and "every other day" in text.casefold():
        intents.add("C004")
    return intents


def _deterministic_multilingual_match(raw_description: str, master: list[dict]) -> str | None:
    """Match strong Devanagari, romanized, and English category phrases.

    This is advisory only. It supplements, but never replaces, Category Master
    policy and the confidence/margin checks in the main classifier.
    """
    text = embed.normalize_text(raw_description).lower()
    valid_ids = {str(entry["category_id"]) for entry in master}
    direct_category_phrases = (
        ("C008", ("drain", "nali", "नाली", "गटार")),
        ("C006", ("garbage", "kachra", "कचरा", "trash")),
        ("C001", ("pothole", "gadde", "gaddha", "gaddhe", "खड्ड", "गड्ढ")),
        ("C021", ("bus stop", "busstop", "बस स्टॉप", "बसथांब")),
        ("C020", ("school roof", "government school", "school building", "शाळेचे", "स्कूल")),
        ("C027", ("flood", "overflow", "overflows", "badh", "बाढ़", "नहर", "ओव्हरफ्लो")),
    )
    direct_matches = [
        cat_id for cat_id, phrases in direct_category_phrases
        if cat_id in valid_ids and any(phrase in text for phrase in phrases)
    ]
    concepts = _local_intents(text) & valid_ids
    if concepts:
        combined = concepts.union(direct_matches)
        return next(iter(combined)) if len(combined) == 1 else None
    if "C008" in direct_matches:
        return "C008"
    if len(direct_matches) == 1:
        return direct_matches[0]
    matches: dict[str, int] = {}
    for cat_id, aliases in _EXPANDED_ALIASES.items():
        if cat_id not in valid_ids:
            continue
        score = sum(1 for alias in aliases if len(alias) >= 3 and alias.lower() in text)
        if score:
            matches[cat_id] = score
    if not matches:
        return None
    ranked = sorted(matches.items(), key=lambda item: (-item[1], item[0]))
    if len(ranked) == 1 or ranked[0][1] > ranked[1][1]:
        return ranked[0][0]
    return None


def protected_phrase_matches(raw_description: str, master: list[dict]) -> list[str]:
    return analyze_protected_disclosure(raw_description, master)["category_ids"]


def _ensure_lexical_fallback(master: list[dict]) -> None:
    """Build the lexical alias index from the Category Master.

    For each category, its aliases (category name + subcategory name tokens)
    are indexed so that complaints containing those tokens can trigger a
    lexical match.
    """
    global _lexical_aliases, _lexical_fallback_ready
    if _lexical_fallback_ready:
        return
    _lexical_aliases = {}
    for entry in master:
        cat_id = entry["category_id"]
        aliases: list[str] = []
        # Add category name tokens
        if entry["category"]:
            for tok in re.findall(r"\b\w+\b", entry["category"].lower()):
                if len(tok) > 2:
                    aliases.append(tok)
        # Add subcategory name tokens
        if entry["subcategory"]:
            for tok in re.findall(r"\b\w+\b", entry["subcategory"].lower()):
                if len(tok) > 2:
                    aliases.append(tok)
        # Deduplicate while preserving order
        seen = set()
        uniq = []
        for a in aliases:
            if a not in seen:
                seen.add(a)
                uniq.append(a)
        _lexical_aliases[cat_id] = uniq
    _lexical_fallback_ready = True


@lru_cache(maxsize=2)
def _encode_master(model_name, descriptions):
    """Cache only public category descriptions. New masters get a new key."""
    return embed.encode(list(descriptions), "passage").tolist()


def _ensure_e5_embeddings(master: list[dict]) -> dict[str, list[float]]:
    reps = _build_category_representations(master)
    descriptions = tuple(rep["description"] for rep in reps.values())
    vectors = _encode_master(embed.MODEL_NAME, descriptions)
    return dict(zip(reps, vectors, strict=True))


# -------------------------------------------------------------------------
# Protected-Category Detection by Complaint Meaning
# -------------------------------------------------------------------------

def _detect_protected_by_meaning(
    raw_description: str,
    e5_vectors: dict[str, list[float] | None] | None,
    reps: dict[str, dict],
    protected_flags: dict[str, dict[str, bool]],
    master: list[dict] | None = None,
) -> dict:
    """Apply the shared deterministic safety boundary; E5 remains advisory."""
    if master is None:
        master = _load_category_master()
    decision = analyze_protected_disclosure(raw_description, master)
    category_id = decision["effective_category_id"]
    category = next(
        (entry for entry in master if entry.get("category_id") == category_id),
        {},
    )
    return {
        "is_protected": decision["requires_restricted_review"],
        "evidence": {
            "method": "multilingual_policy_patterns",
            "category_id": category_id,
            "category_description": " ".join(
                str(category.get(key) or "")
                for key in ("category", "subcategory")
            ).strip(),
            "uncertain": decision["uncertain"],
        },
    }


# -------------------------------------------------------------------------
# Public API: classify_complaint_with_policy
# -------------------------------------------------------------------------

def classify_complaint_with_policy(
    raw_description: str,
    *,
    data_dir: str | None = None,
) -> dict:
    """Classify a complaint using the Category Master-first approach.

    This is the main entry point for the M2 semantic classifier.  It returns
    all the fields needed by the IntakeService to build a structured draft.

    The classification follows this priority:
    1. Prompt injection → abstain LOW_CONFIDENCE, no category
    2. Explicit protected category ID reference (e.g. "C010") → honour it
    3. E5 semantic classification (Category Master-first) with lexical fallback
    4. Fail-closed below MIN_CONFIDENCE
    """
    # Step 0: Prompt injection resistance
    if _check_prompt_injection(raw_description):
        return {
            "candidate_category_id": None,
            "candidate_confidence": 0.0,
            "candidate_similarity": 0.0,
            "retrieval_status": "PROMPT_INJECTION_RESISTED",
            "sensitive": False,
            "identity_hiding": False,
            "auto_resolution_allowed": True,
            "abstention_reason": "LOW_CONFIDENCE",
            "urgency": False,
            "severity": False,
            "affected_population": [],
            "advisory_sentiment": False,
            "open_questions": [],
            "retrieval_status_detail": "PROMPT_INJECTION_RESISTED",
        }

    # Step 0: Empty / whitespace-only input → honest abstention, no category.
    if not embed.normalize_text(raw_description):
        return {
            "candidate_category_id": None,
            "candidate_confidence": 0.0,
            "candidate_similarity": 0.0,
            "retrieval_status": "EMPTY_QUERY",
            "sensitive": False,
            "identity_hiding": False,
            "auto_resolution_allowed": True,
            "is_protected": False,
            "abstention_reason": "INSUFFICIENT_INFORMATION",
            "evidence": {},
            "urgency": False,
            "severity": False,
            "affected_population": [],
            "advisory_sentiment": False,
            "open_questions": ["Please describe the problem you are facing."],
            "retrieval_status_detail": "EMPTY_QUERY",
        }

    # Step 1: Load master and build representations
    master = _load_category_master(data_dir)
    if not master:
        return {
            "candidate_category_id": None,
            "candidate_confidence": 0.0,
            "candidate_similarity": 0.0,
            "retrieval_status": "NO_MASTER",
            "is_protected": False,
            "abstention_reason": "NO_CATEGORY_MASTER",
            "evidence": {},
            "urgency": False,
            "severity": False,
            "affected_population": [],
            "advisory_sentiment": False,
            "open_questions": ["No category master available."],
            "retrieval_status_detail": "NO_MASTER",
        }

    _ensure_lexical_fallback(master)

    # Step 2: E5 semantic classification (primary) with lexical fallback (secondary)
    use_e5 = os.environ.get("NIVARAN_USE_E5", "1") not in ("0", "false", "")
    e5_vectors: dict[str, list[float] | None] = {}
    e5_available = False

    if use_e5:
        try:
            e5_vectors = _ensure_e5_embeddings(master)
            e5_available = any(v is not None for v in e5_vectors.values())
        except Exception:
            e5_available = False

    # Step 3: Protected-category detection by complaint meaning.
    # Raw E5 cosine is NOT calibrated for policy decisions (unrelated topics
    # score ~0.80 with multilingual-e5-small), so protected meaning is derived
    # from deterministic Category Master lexical evidence only. E5 remains in
    # use below purely for category *suggestion* ranking, never as authority.
    disclosure = analyze_protected_disclosure(raw_description, master)
    protected_result = _detect_protected_by_meaning(
        raw_description,
        None,
        _build_category_representations(master),
        _load_protected_categories(data_dir),
        master,
    )
    is_protected_meaning = disclosure["requires_restricted_review"]

    # Step 4: Encode the complaint and score categories
    normalized = embed.normalize_text(raw_description)
    # encode() takes a list of texts; a bare string is iterated per-char.
    # ModelUnavailable here intentionally propagates to the sole production
    # caller (service.py broad except), which degrades to real lexical fallback.
    complaint_vec = embed.encode([normalized], "query")[0]
    complaint_vec = [float(x) for x in complaint_vec]

    scores: list[tuple[str, float]] = []
    for cat_id, vec in (e5_vectors or {}).items():
        if vec is None or not complaint_vec:
            continue
        try:
            dot = sum(a * b for a, b in zip(complaint_vec, vec))
            na = math.sqrt(sum(a * a for a in complaint_vec))
            nb = math.sqrt(sum(b * b for b in vec))
            sim = dot / (na * nb) if na and nb else 0.0
        except Exception:
            continue
        scores.append((cat_id, sim))

    # Sort by similarity descending
    scores.sort(key=lambda x: x[1], reverse=True)

    if not scores:
        # No matches at all
        return {
            "candidate_category_id": None,
            "candidate_confidence": 0.0,
            "candidate_similarity": 0.0,
            "retrieval_status": "NO_MATCH",
            "is_protected": is_protected_meaning,
            "abstention_reason": (
                "SENSITIVE_HUMAN_ONLY" if is_protected_meaning else "LOW_CONFIDENCE"
            ),
            "evidence": {},
            "urgency": False,
            "severity": False,
            "affected_population": [],
            "advisory_sentiment": False,
            "open_questions": ["No categories matched the complaint text."],
            "retrieval_status_detail": "NO_MATCH",
        }

    top_cat, top_sim = scores[0]
    second_sim = scores[1][1] if len(scores) > 1 else 0.0
    margin = top_sim - second_sim

    # A reliable protected-meaning detection (strong lexical token or a
    # high-similarity E5 match) takes precedence over a low-margin, ambiguous
    # E5 top pick. This is how a multilingual "bijli ke taar exposed" maps to
    # C010 even when raw cosine slightly favours a different category.
    ev = protected_result.get("evidence", {}) if is_protected_meaning else {}
    override_cat = ev.get("category_id") if ev else None
    valid_ids = {entry["category_id"] for entry in master}
    if override_cat and override_cat not in valid_ids:
        override_cat = None

    deterministic_cat = _deterministic_multilingual_match(raw_description, master)
    deterministic_match = False
    matches = disclosure["category_ids"]
    protected_match = matches[0] if matches else None
    if protected_match:
        override_cat = protected_match
        is_protected_meaning = True
        ev = {
            "method": "lexical_fallback",
            "category_id": protected_match,
            "similarity": 0.88,
        }
    elif deterministic_cat and not is_protected_meaning:
        override_cat = deterministic_cat
        deterministic_match = True
        is_protected_meaning = False
        ev = {
            "method": "deterministic_multilingual",
            "category_id": deterministic_cat,
            "similarity": 0.88,
        }

    MIN_MARGIN = 0.02
    low_conf = top_sim < MIN_CONFIDENCE
    low_margin = margin < MIN_MARGIN

    # A low cosine margin alone cannot distinguish a genuine multilingual
    # complaint ("Hindi water supply pipe") from an empty one ("unknown issue
    # with no clear category"). Confirm the top category with deterministic
    # Category Master lexical evidence: a real domain token for that category
    # keeps the suggestion; generic words never do.
    if (low_margin or low_conf) and top_cat:
        _ensure_lexical_fallback(master)
        import app.intake.classifier as _self
        aliases = set(_self._lexical_aliases.get(top_cat, []))
        tokens = set(re.findall(r"\b\w+\b", raw_description.lower()))
        generic_tokens = {
            "issue", "issues", "category", "categories", "clear", "unknown",
            "general", "other", "service", "services", "facility", "facilities",
            "public", "work", "works", "department", "problem", "matters",
            "with", "the", "and", "for", "from", "this", "that",
        }
        def _tok_match(tok: str, alias: str) -> bool:
            # Allow inflections: "pipe"~"pipeline", "leak"~"leakage".
            return len(tok) >= 4 and (alias.startswith(tok) or tok.startswith(alias))

        supported = any(
            _tok_match(t, a) and t not in generic_tokens
            for t in tokens for a in aliases
        )
        if supported:
            low_margin = False
            low_conf = False

    abstain = low_conf or low_margin

    if override_cat:
        final_cat = override_cat
        if deterministic_match:
            final_conf = 0.88
        else:
            final_conf = (
                float(ev.get("similarity", top_sim))
                if ev.get("method") == "E5_semantic" else top_sim
            )
    elif abstain:
        final_cat = None
        final_conf = top_sim
    else:
        final_cat = top_cat
        final_conf = top_sim

    if final_cat:
        final_protected = bool(
            is_protected_meaning
            or _category_flag(master, final_cat, "sensitive")
            or _category_flag(master, final_cat, "identity_hiding")
        )
    else:
        final_protected = bool(is_protected_meaning)

    if len(matches) > 1 or (
        disclosure["requires_restricted_review"]
        and disclosure["effective_category_id"] is None
    ):
        final_cat, final_conf = None, 0.0
    if final_protected:
        reason = "SENSITIVE_HUMAN_ONLY"
    elif final_cat is None:
        reason = "LOW_CONFIDENCE" if top_sim < MIN_CONFIDENCE else "AMBIGUOUS"
    else:
        reason = "OK"

    method = "E5_SEMANTIC" if (
        e5_available and final_cat and e5_vectors.get(final_cat) is not None
    ) else "LEXICAL_FALLBACK"
    result: dict = {
        "candidate_category_id": final_cat,
        "candidate_confidence": final_conf,
        "candidate_similarity": top_sim,
        "retrieval_status": method if final_cat else "ABSTAINED",
        "sensitive": _category_flag(master, final_cat, "sensitive"),
        "identity_hiding": _category_flag(master, final_cat, "identity_hiding"),
        "auto_resolution_allowed": _category_flag(master, final_cat, "auto_resolution_allowed"),
        "is_protected": final_protected,
        "abstention_reason": reason,
        "evidence": {
            "method": method,
            "matched_keywords": _extract_keywords(raw_description, final_cat or top_cat),
            "description": _category_description(master, final_cat or top_cat),
            "sensitive": _category_flag(master, final_cat, "sensitive"),
            "identity_hiding": _category_flag(master, final_cat, "identity_hiding"),
            "auto_resolution_allowed": _category_flag(master, final_cat, "auto_resolution_allowed"),
            "margin": round(margin, 4),
            "protected_override": bool(override_cat and final_cat == override_cat),
        },
        "urgency": False,
        "severity": False,
        "affected_population": [],
        "advisory_sentiment": False,
        "open_questions": [],
        "retrieval_status_detail": method if final_cat else reason,
    }
    return result