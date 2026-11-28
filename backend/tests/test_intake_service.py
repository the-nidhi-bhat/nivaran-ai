"""M2 Task 1 — Smart Complaint Assistant structured-draft service (baseline lexical, CI-safe).

Covers the approved Task 1 contract:
- Consumes intake inputs (raw description, language hints) via `IntakeInput`.
- Produces a structured draft dict with exactly:
  candidate_category_id, candidate_confidence, normalized_description,
  extracted_facts, open_questions, abstention_reason, retrieval_context, source_mode.
- Baseline lexical retrieval via the existing labelled lexical fallback (no numpy needed).
- Fail-closed abstention below the authoritative policy confidence threshold.
"""

from pathlib import Path

import pytest

from app.intake.service import IntakeInput, IntakeService
from app.policy import MIN_CONFIDENCE
from app.retrieval import embed

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

DRAFT_KEYS = {
    "candidate_category_id",
    "candidate_confidence",
    "normalized_description",
    "extracted_facts",
    "open_questions",
    "abstention_reason",
    "retrieval_context",
    "source_mode",
}


def force_lexical_fallback(monkeypatch):
    """CI-safe: embeddings are optional; force the labelled lexical baseline."""
    monkeypatch.setattr(embed, "available", lambda: False)
    monkeypatch.setattr(embed, "_encoder", None)


@pytest.fixture
def service():
    return IntakeService()


def test_draft_has_exact_structured_keys(service):
    draft = service.build_structured_draft(
        IntakeInput(raw_description="The water supply pipe has been leaking for several days in our area.")
    )
    assert set(draft) == DRAFT_KEYS
    assert draft["extracted_facts"] == []
    assert draft["open_questions"] == []


def test_source_mode_is_lexical_fallback_and_context_is_labelled(service, monkeypatch):
    force_lexical_fallback(monkeypatch)
    draft = service.build_structured_draft(
        IntakeInput(raw_description="The water supply pipe has been leaking for several days in our area.")
    )
    context = draft["retrieval_context"]
    assert draft["source_mode"] == "lexical_fallback"
    assert context["mode"] == "lexical_fallback"
    assert context["is_semantic_rag"] is False
    assert context["retrieval_status"] == "FALLBACK_LEXICAL"
    assert context["fallback_reason"]
    assert context["model"] is None
    assert context["results"], "lexical baseline should still answer a water complaint"
    for row in context["results"]:
        assert "LEXICAL" in row["basis"]
        assert "NOT semantic RAG" in row["basis"]
        assert "complaint_text" not in row
        assert "resolution_text" not in row


def test_normalized_description_is_normalized(service):
    raw = "  The   water supply pipe has been leaking for several days in our area.  "
    draft = service.build_structured_draft(IntakeInput(raw_description=raw))
    assert draft["normalized_description"] == "The water supply pipe has been leaking for several days in our area."


def test_candidate_confidence_fail_closed_below_policy_minimum(service, monkeypatch):
    force_lexical_fallback(monkeypatch)
    draft = service.build_structured_draft(
        IntakeInput(raw_description="The water supply pipe has been leaking for several days in our area.")
    )
    assert isinstance(draft["candidate_confidence"], float)
    assert 0.0 <= draft["candidate_confidence"] <= 1.0
    assert draft["candidate_confidence"] < MIN_CONFIDENCE
    assert draft["abstention_reason"] == "LOW_CONFIDENCE"
    assert draft["candidate_category_id"], "candidate may still surface for human review"


def test_blank_input_abstains_without_candidate(service):
    draft = service.build_structured_draft(IntakeInput(raw_description="   "))
    assert draft["normalized_description"] == ""
    assert draft["candidate_category_id"] is None
    assert draft["abstention_reason"] == "INSUFFICIENT_INFORMATION"


def test_intake_input_dataclass_holds_raw_description_and_language_hints():
    intake = IntakeInput(raw_description="Streetlight not working near the school gate.", language_hints=["hi", "mr"])
    assert intake.raw_description == "Streetlight not working near the school gate."
    assert list(intake.language_hints) == ["hi", "mr"]


def test_draft_is_recommendation_only(service):
    draft = service.build_structured_draft(
        IntakeInput(raw_description="The water supply pipe has been leaking for several days in our area.")
    )
    assert "grievance_id" not in draft
    assert "status" not in draft
    assert "auto_closed" not in draft
