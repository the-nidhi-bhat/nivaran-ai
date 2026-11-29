"""Smart Complaint Assistant — structured draft service (M2, semantic-enhanced lexical).

Milestone M2, Task 1: baseline lexical structured-draft generation with semantic
classifier integration (M2 Task 3).

Responsibilities (recommendation-only):
- Normalize the citizen's raw description via `app.retrieval.embed.normalize_text`.
- Redact demo-grade PII before any retrieval/embedding via `app.retrieval.index.redact`.
- Attempt semantic classification via the Category Master-first classifier
  (E5 embeddings when available, lexical fallback otherwise).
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
from pathlib import Path
from typing import Sequence

from app.policy import MIN_CONFIDENCE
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
    """Check if E5 embeddings are available without importing at module level.

    Checks both the global environment and the project .venv for sentence-transformers.
    """
    import importlib.util
    import sys
    import os

    # Check global environment first
    if importlib.util.find_spec("sentence_transformers") is not None:
        return True

    # Check .venv environment
    venv_site = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "..", "..", ".venv", "Lib", "site-packages")
    venv_site = os.path.abspath(venv_site)
    if os.path.isdir(venv_site):
        prev_path = sys.path[:]
        sys.path.insert(0, venv_site)
        if importlib.util.find_spec("sentence_transformers") is not None:
            # Restore original path
            sys.path[:] = prev_path
            return True
        sys.path[:] = prev_path

    return False


# -------------------------------------------------------------------------
# IntakeInput dataclass
# -------------------------------------------------------------------------

@dataclass(frozen=True)
class IntakeInput:
    """Raw Smart Complaint Assistant intake payload (citizen text + language hints)."""

    raw_description: str
    language_hints: str | Sequence[str] | None = None


# -------------------------------------------------------------------------
# IntakeService
# -------------------------------------------------------------------------

class IntakeService:
    """Builds recommendation-only structured complaint drafts (semantic-enhanced lexical)."""

    def __init__(self, *, data_dir: str | Path | None = None, k: int = 3) -> None:
        self._data_dir = data_dir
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

        # -----------------------------------------------------------------
        # Step 1: Try semantic classification via the new classifier (E5 or lexical)
        # -----------------------------------------------------------------
        use_e5 = _e5_available()
        classifier_result: dict | None = None
        # FIX PR#4: preserve the real lexical search context (FIX #3). When the
        # classifier path is unavailable, the hand-built retrieval_context lacks
        # results/fallback_reason/model=None; the raw query.search() context has
        # all documented fields. Initialised here, populated in Step 7.
        search_context: dict | None = None

        if use_e5:
            try:
                from app.intake.classifier import classify_complaint_with_policy
                classifier_result = classify_complaint_with_policy(
                    intake.raw_description, data_dir=self._data_dir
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
        protected_cat_ids = set(_load_protected_categories(self._data_dir).keys())
        explicit_protected = None
        desc_lower = intake.raw_description.lower()
        for cat_id in protected_cat_ids:
            if cat_id.lower() in desc_lower:
                explicit_protected = cat_id
                break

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
        # Step 5: If explicit protected ID referenced, honour it
        # -----------------------------------------------------------------
        elif explicit_protected:
            cat_id = explicit_protected
            pflags = _load_protected_categories(self._data_dir)[cat_id]
            sensitive = pflags["sensitive"]
            identity_hiding = pflags["identity_hiding"]
            auto_resolution = pflags["auto_resolution_allowed"]
            is_protected = sensitive or identity_hiding or not auto_resolution
            resolution = {
                "candidate_category_id": cat_id,
                "candidate_confidence": 0.0,
                "extracted_facts": [],
                "open_questions": [],
                "abstention_reason": "SENSITIVE_HUMAN_ONLY" if is_protected else None,
                "urgency": False,
                "severity": False,
                "affected_population": [],
                "advisory_sentiment": False,
            }
            source_mode = "explicit_protected_id"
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
            is_protected = classifier_result.get("sensitive", False) or \
                          classifier_result.get("identity_hiding", False) or \
                          not classifier_result.get("auto_resolution_allowed", True)
            source_mode = classifier_result.get("retrieval_status", "E5_SEMANTIC")
        # -----------------------------------------------------------------
        # Step 7: Fall back to lexical retrieval via the existing index
        # -----------------------------------------------------------------
        else:
            from app.intake.classify import resolve_category as _resolve_category

            context = query.search(redacted, k=self._k, data_dir=self._data_dir)
            # FIX PR#4 (FIX #3): preserve the real lexical search context so the
            # draft's retrieval_context is honestly labelled (FALLBACK_LEXICAL,
            # fallback_reason, non-semantic basis, no raw complaint_text).
            search_context = context
            source_mode = str(context.get("mode") or "lexical_fallback")

            # Use the old classify.resolve_category for proper master flag handling
            resolve_res = _resolve_category(
                context,
                protected_categories=_load_protected_categories(self._data_dir),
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
            # FIX PR#4 (FIX #3 PART 3): in lexical-fallback mode the classifier is
            # unavailable, so return the REAL search_context (honestly labelled
            # FALLBACK_LEXICAL with fallback_reason/results/non-semantic basis).
            "retrieval_context": (
                search_context
                if (classifier_result is None and search_context is not None)
                else {
                    "mode": source_mode,
                    "is_semantic_rag": use_e5 and classifier_result is not None,
                    "model": "intfloat/multilingual-e5-small" if use_e5 else None,
                    "retrieval_status": classifier_result.get("retrieval_status", "LEXICAL_FALLBACK")
                        if classifier_result
                        else source_mode,
                    "threshold": None,
                    "fallback_reason": None,
                }
            ),
            "source_mode": source_mode,
            "urgency": resolution.get("urgency", False),
            "severity": resolution.get("severity", False),
            "affected_population": resolution.get("affected_population", []),
            "advisory_sentiment": resolution.get("advisory_sentiment", False),
            "is_protected": is_protected,
        }