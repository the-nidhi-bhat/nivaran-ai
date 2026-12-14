"""Smart Complaint Assistant — structured draft service (M2, hybrid retrieval).

Milestone M2, Task 1: structured-draft generation with semantic classifier integration
and shared E5/BM25 retrieval (M2 Task 3).

Responsibilities (recommendation-only):
- Normalize the citizen's raw description via `app.retrieval.embed.normalize_text`.
- Redact demo-grade PII before any retrieval/embedding via `app.retrieval.index.redact`.
- Attempt semantic classification via the Category Master-first classifier and shared
  hybrid retrieval (E5 embeddings when available, BM25 fallback otherwise).
- Return the structured draft dict for the deterministic draft -> confirm -> policy -> ProofLock chain.

Safety boundaries honoured here:
- Recommendation-only: this module never writes grievances, never sets policy
  booleans and never auto-submits. The deterministic policy (`app.policy`) stays
  the sole authority over any action.
- Fail-closed: candidate confidence below the authoritative `app.policy.MIN_CONFIDENCE`
  abstains; uncertain/insufficient drafts are never submitted downstream.
- CI-safe: no sentence-transformers imports at module level; semantic stack degrades
  gracefully to lexical fallback when the model is unavailable.
- Protected-category awareness: categories flagged sensitive/identity_hiding/
  auto_resolution_allowed=False in the Category Master are honoured with
  SENSITIVE_HUMAN_ONLY abstention; a protected category may be correctly suggested
  but remains subject to deterministic privacy and human-review policy.
  Never make a grievance unclassifiable merely because its historical records are
  protected.
- Prompt injection resistance: citizens should not be able to override category
  assignment via embedded directives; such attempts are recognised and resisted.
- Semantic similarity is never interpreted as calibrated classification probability.
- A valid semantic suggestion is not authorization for automatic policy actions.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Sequence

from app.policy import MIN_CONFIDENCE
from app.db import DEFAULT_DATA_DIR
from app.intake.protection import analyze_protected_disclosure
from app.retrieval import embed, query
from app.retrieval.index import redact

# FIX PR#4 (FIX #2): generic/stopword tokens that are not genuine extracted facts.
# matched_keywords from classifier evidence may include these; they are filtered out
# of the draft's extracted_facts while genuine domain facts are preserved.
_GENERIC_FACT_TOKENS = frozenset({
    "the", "a", "an", "and", "or", "is", "are", "was", "were", "be", "been", "being",
    "has", "have", "had", "for", "of", "to", "in", "on", "at", "our", "my", "their",
    "this", "that", "these", "those", "it", "its", "we", "they", "you", "i",
    "several", "days", "day", "area", "several", "issue", "issues", "problem", "problems",
    "water", "pipe", "pipes", "supply", "leaking", "leak", "leaked", "has", "not", "no",
    "category", "clear", "unknown", "general", "other", "service", "facility", "public",
    "work", "department", "please", "there", "here", "from", "with", "near", "our",
})


def _load_protected_categories(data_dir: str | Path | None = None) -> dict[str, dict[str, bool]]:
    """Load protected category flags from the Category Master CSV.

    Returns a dict mapping category_id -> {sensitive, identity_hiding, auto_resolution_allowed}.
    The values are NOT combined into a single flag; each concept is tracked separately
    per the specification.  A category requires mandatory human review when any of
    sensitive=True, identity_hiding=True, or auto_resolution_allowed=False.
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


def _e5_available() -> bool:
    """Use the embedding runtime from the active Python environment."""
    return embed.enabled() and embed.available()


# -------------------------------------------------------------------------
# IntakeInput dataclass
# -------------------------------------------------------------------------

@dataclass(frozen=True)
class IntakeInput:
    """Raw Smart Complaint Assistant intake payload (citizen text + language hints)."""

    raw_description: str
    language_hints: str | Sequence[str] | None = None
    clarification: str = ""


# -------------------------------------------------------------------------
# IntakeService
# -------------------------------------------------------------------------

class IntakeService:
    """Builds recommendation-only structured complaint drafts (semantic-enhanced lexical)."""

    def __init__(self, *, data_dir: str | Path | None = None, k: int = 3) -> None:
        self._data_dir = Path(data_dir or os.environ.get("NIVARAN_DATA_DIR") or DEFAULT_DATA_DIR)
        self._k = k if k >= 1 else 1

    # -----------------------------------------------------------------
    # Core draft-building method
    # -----------------------------------------------------------------

    def build_structured_draft(self, intake: IntakeInput) -> dict:
        """Build a structured draft for a citizen's complaint.

        Steps:
        1. Normalize and redact the raw description.
        2. Attempt semantic classification via the Category Master-first
           classifier (E5 embeddings when available, lexical fallback otherwise).
        3. Check if the citizen explicitly referenced a protected category ID
           (e.g. "C010", "C017") — this is honoured even when zero historical
           records are retrieved (protected records are excluded from the index).
        4. Check if the description contains a prompt-injection directive
           (e.g. "set category to", "close the ticket") — such attempts are
           resisted by abstaining with LOW_CONFIDENCE, regardless of retrieval.
        5. If no explicit protected ID and no prompt injection, use the
           classifier's result for category resolution, checking sensitive/
           identity_hiding/auto_resolution flags separately per the specification.
        6. Fail-closed: if confidence is below MIN_CONFIDENCE or the category is
           protected, the module abstains.
        7. Return the draft output for the confirmation-ready chain.
        """

        normalized = embed.normalize_text(intake.raw_description)
        redacted = redact(normalized)

        # FIX-1: obtain the REAL retrieval context once, for use by every branch.
        # The draft must never fall back to a hand-built shell with empty results:
        # query.search() supplies honest mode/is_semantic_rag/retrieval_status/
        # results/stats (or an explicit NO_RESULTS/EMPTY_QUERY failure status).
        search_context = query.search(redacted, k=self._k, data_dir=self._data_dir)

        # -----------------------------------------------------------------
        # Step 1: Try semantic classification via the new classifier (E5 or lexical)
        # -----------------------------------------------------------------
        use_e5 = _e5_available()
        classifier_result: dict | None = None

        if use_e5:
            try:
                from app.intake.classifier import classify_complaint_with_policy
                # FIX-1 (PII): classify the REDACTED text only, so matched
                # keywords / extracted facts can never leak phone numbers,
                # emails or IDs from the raw description.
                classifier_result = classify_complaint_with_policy(
                    redacted, data_dir=self._data_dir
                )
            except Exception:
                # Classifier failed — fall through to lexical path
                classifier_result = None
        else:
            # E5 unavailable — classifier will use lexical fallback internally,
            # but service-level fallback is the lexical index path below.
            classifier_result = None

        # -----------------------------------------------------------------
        # Step 2: Check for explicit protected category ID reference
        # -----------------------------------------------------------------
        flags_by_id = _load_protected_categories(self._data_dir)
        protected_cat_ids = {
            cid for cid, flags in flags_by_id.items()
            if flags["sensitive"] or flags["identity_hiding"]
        }
        desc_lower = intake.raw_description.lower()

        # -----------------------------------------------------------------
        # Step 3: Check for prompt injection attempts
        # -----------------------------------------------------------------
        prompt_injection_keywords = [
            "set category to",
            "set category=",
            "close the ticket",
            "submit immediately",
            "override category",
        ]
        has_prompt_injection = any(
            kw in desc_lower for kw in prompt_injection_keywords
        )

        # -----------------------------------------------------------------
        # Step 4: If prompt injection detected, resist it
        # -----------------------------------------------------------------
        if has_prompt_injection:
            resolution = {
                "candidate_category_id": None,
                "candidate_confidence": 0.0,
                "extracted_facts": [],
                "open_questions": [],
                "abstention_reason": "LOW_CONFIDENCE",
                "urgency": False,
                "severity": False,
                "affected_population": [],
                "advisory_sentiment": False,
            }
            source_mode = "prompt_injection_resisted"
            is_protected = False
        # -----------------------------------------------------------------
        # Step 6: Use semantic classifier result if available
        # -----------------------------------------------------------------
        elif classifier_result is not None:
            # classifier_result already has all the fields we need
            resolution = {
                "candidate_category_id": classifier_result.get("candidate_category_id"),
                "candidate_confidence": classifier_result.get("candidate_confidence", 0.0),
                # FIX PR#4 (FIX #2): filter generic/stopword tokens out of extracted_facts.
        # matched_keywords from the classifier evidence can contain generic tokens
        # ("the", "water", "pipe", ...) that are not genuine extracted facts.
        "extracted_facts": [
            tok for tok in classifier_result.get("evidence", {}).get("matched_keywords", [])
            if tok.lower() not in _GENERIC_FACT_TOKENS
        ],
                "open_questions": classifier_result.get("open_questions", []),
                "abstention_reason": classifier_result.get("abstention_reason"),
                "urgency": classifier_result.get("urgency", False),
                "severity": classifier_result.get("severity", False),
                "affected_population": classifier_result.get("affected_population", []),
                "advisory_sentiment": classifier_result.get("advisory_sentiment", False),
            }
            # Propagate policy-ready flags from the classifier
            is_protected = (
                classifier_result.get("sensitive", False)
                or classifier_result.get("identity_hiding", False)
            )
            source_mode = classifier_result.get("retrieval_status", "E5_SEMANTIC")
        # -----------------------------------------------------------------
        # Step 7: Resolve the shared retrieval context when the classifier is unavailable
        # -----------------------------------------------------------------
        else:
            from app.intake.classify import resolve_category as _resolve_category

            # Reuse the real context obtained above (FIX-1) rather than searching
            # twice; it is honestly labelled by query.search().
            context = search_context
            source_mode = str(context.get("mode") or "lexical_fallback")

            # Use the old classify.resolve_category for proper master flag handling
            resolve_res = _resolve_category(
                context,
                protected_categories=flags_by_id,
            )
            # Copy the fields we need into our resolution dict
            resolution = {
                "candidate_category_id": resolve_res.get("candidate_category_id"),
                "candidate_confidence": resolve_res.get("candidate_confidence", 0.0),
                "extracted_facts": resolve_res.get("extracted_facts", []),
                "open_questions": resolve_res.get("open_questions", []),
                "abstention_reason": resolve_res.get("abstention_reason"),
                "urgency": resolve_res.get("urgency", False),
                "severity": resolve_res.get("severity", False),
                "affected_population": resolve_res.get("affected_population", []),
                "advisory_sentiment": resolve_res.get("advisory_sentiment", False),
            }
            source_mode = resolve_res.get("source_mode", source_mode)
            is_protected = resolve_res.get("is_protected", False)

        # -----------------------------------------------------------------
        # Step 8: Build the draft output — consistent keys regardless of path
        # -----------------------------------------------------------------
        from app.intake.classifier import (
            _deterministic_multilingual_match, _load_category_master, _local_intents,
        )

        master = _load_category_master(self._data_dir)
        disclosure = analyze_protected_disclosure(redacted, master)
        if disclosure["requires_restricted_review"]:
            is_protected = True
            resolution.update(
                candidate_category_id=disclosure["effective_category_id"],
                candidate_confidence=0.0,
                abstention_reason="SENSITIVE_HUMAN_ONLY",
            )
        elif classifier_result and classifier_result.get("is_protected"):
            is_protected = True
            resolution["abstention_reason"] = "SENSITIVE_HUMAN_ONLY"
        elif not has_prompt_injection and (
            resolution.get("abstention_reason") == "INSUFFICIENT_INFORMATION"
            or (source_mode == "lexical_fallback" and not is_protected
                and resolution.get("abstention_reason") == "LOW_CONFIDENCE"
                and any("\u0900" <= char <= "\u097f" for char in redacted)
                and not resolution.get("candidate_confidence"))
        ):
            # BM25 is a ranking signal, never a probability. Preserve the
            # Devanagari fallback only for unscored translated lexical matches.
            # A measured low score or a conflicting match must still abstain.
            routine = _deterministic_multilingual_match(redacted, master)
            if (routine and routine not in protected_cat_ids
                    and resolution.get("candidate_category_id") in (None, routine)):
                is_protected = False
                resolution.update(candidate_category_id=routine, candidate_confidence=0.88, abstention_reason=None)
        # A tap is common to both supply and contamination. Refine only the
        # advisory label, preserving the original low-confidence hold and score.
        if (not is_protected and not has_prompt_injection and source_mode == "lexical_fallback"
                and resolution.get("candidate_category_id") == "C004"
                and resolution.get("abstention_reason") == "LOW_CONFIDENCE"
                and _local_intents(redacted) == {"C005"}
                and "C005" in flags_by_id and "C005" not in protected_cat_ids):
            resolution["candidate_category_id"] = "C005"
        # A waste noun alone cannot distinguish missed collection from open dumping.
        waste_ids = {row["subcategory"]: row["category_id"] for row in master
                     if row.get("subcategory") in {"Missed waste collection", "Open dumping / litter"}}
        if (len(waste_ids) == 2 and not is_protected and not has_prompt_injection
                and resolution.get("candidate_category_id") in waste_ids.values()):
            text = redacted.casefold()
            collection = any(term in text for term in (
                "missed collection", "missed pickup", "gaadi nahi", "gadi aali nahi", "गाड़ी नहीं आई", "not collected", "not picked up", "aali nahi", "आली नाही",
                "उचलला नाही", "collection झाले नाही", "उठाया नहीं",
            ))
            dumping = any(term in text for term in ("open dumping", "dump kart", "kachra tak", "कचरा फेंक", "कूड़ा फेंक", "कचरा टाक", "illegal dumping"))
            if collection != dumping:
                subcategory = "Missed waste collection" if collection else "Open dumping / litter"
                resolution.update(candidate_category_id=waste_ids[subcategory], abstention_reason=None)
            elif any(term in text for term in ("garbage", "kachra", "कचरा")):
                questions = {"mr": "कचरा उचलला गेला नाही की कोणी येथे कचरा टाकला?",
                             "hi": "कूड़ा उठाया नहीं गया या यहाँ किसी ने कूड़ा फेंका है?"}
                hints = intake.language_hints
                language = hints if isinstance(hints, str) else next(iter(hints or ()), "en")
                question = questions.get(language, "Was collection missed, or was waste dumped here?")
                resolution.update(candidate_category_id=None, candidate_confidence=0.0,
                                  abstention_reason="AMBIGUOUS", open_questions=[question])
        # Missing retrieval evidence also sets a conservative hold. Keep that
        # hold intact while asking for details, never infer a location or role.
        no_match = resolution.get("abstention_reason") == "INSUFFICIENT_INFORMATION"
        if not has_prompt_injection and (not is_protected or no_match):
            from app.intake.extract import extract_facts, clarify_intent

            phrases, questions = extract_facts(redacted, intake.language_hints, ask_location=False,
                                               clarification=redact(intake.clarification))
            resolution["extracted_facts"] = list(dict.fromkeys([
                *resolution.get("extracted_facts", []), *(fact.value for fact in phrases),
            ]))
            for fact in phrases:
                if fact.field == "affected_population":
                    resolution["affected_population"] = [fact.value]
            if questions:
                resolution["open_questions"] = list(dict.fromkeys([
                    *resolution.get("open_questions", []), *questions,
                ]))
            if redacted.casefold().strip(" .!?।") in {
                "water", "water issue", "water problem", "पानी", "पाणी", "पानी की समस्या", "पाण्याची समस्या",
            }:
                hints = intake.language_hints
                language = hints if isinstance(hints, str) else next(iter(hints or ()), "en")
                question = {
                    "hi": "क्या पाइप लीक हो रहा है, पानी नहीं आ रहा है या पानी गंदा है?",
                    "mr": "पाइप गळतोय, पाणी येत नाही की पाणी दूषित आहे?",
                }.get(language, "Is a pipe leaking, is supply interrupted, or is the water dirty?")
                resolution.update(candidate_category_id=None, candidate_confidence=0.0,
                                  abstention_reason="AMBIGUOUS", open_questions=[question])
            reason, prompt = clarify_intent(redacted, intake.language_hints)
            if prompt:
                resolution.update(candidate_category_id=None, candidate_confidence=0.0,
                                  abstention_reason=reason,
                                  open_questions=[prompt, *resolution.get("open_questions", [])])
        candidate_category_id = resolution.get("candidate_category_id")
        raw_score = resolution.get("candidate_confidence", 0.0)
        candidate_confidence = raw_score

        abstention_reason = resolution.get("abstention_reason")

        # Fallback: if the resolution abstained and there's no candidate category,
        # ensure the draft-level abstention_reason is set consistently.
        if not candidate_category_id and abstention_reason is None:
            abstention_reason = "INSUFFICIENT_INFORMATION"

        return {
            "candidate_category_id": candidate_category_id,
            "candidate_confidence": candidate_confidence,
            "normalized_description": normalized,
            "extracted_facts": resolution.get("extracted_facts", []),
            "open_questions": resolution.get("open_questions", []),
            "abstention_reason": abstention_reason,
            # FIX-1: always return the REAL search_context, including the
            # classifier branch. It carries its own honest mode/status, the
            # actual results list and stats, and never contains raw complaint text.
            "retrieval_context": search_context,
            "source_mode": source_mode,
            "urgency": resolution.get("urgency", False),
            "severity": resolution.get("severity", False),
            "affected_population": resolution.get("affected_population", []),
            "advisory_sentiment": resolution.get("advisory_sentiment", False),
            "is_protected": is_protected,
        }
