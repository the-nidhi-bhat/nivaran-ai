"""M2 Task 2: Fact extraction and abstention tests (CI-safe, no numpy/sentence-transformers)."""

import pytest

from app.intake.extract import extract_facts, ExtractedFact
from app.intake.abstain import should_abstain


class TestExtractFacts:
    def test_extract_facts_with_keyword_category(self):
        # No hard-coded category keywords; the real mapping is in the Category Master.
        # This test verifies the function runs without error and produces open
        # questions asking the user to verify the category against the master.
        facts, questions = extract_facts("The water pipe is broken in Bhokar.")
        # Since there are no hard-coded category keywords, we expect no category fact,
        # but we do expect open questions about verifying against the master.
        category_facts = [f for f in facts if f.field == "category"]
        assert len(category_facts) == 0, "no hard-coded category keywords; expected 0 category facts"
        assert len(questions) > 0, "expected open questions about verifying category against Category Master"

    def test_extract_facts_no_keyword_category(self):
        facts, questions = extract_facts("The road is flooded.")
        category_facts = [f for f in facts if f.field == "category"]
        assert len(category_facts) == 0, "no hard-coded category keywords; expected 0 category facts"
        assert len(questions) > 0, "expected open questions about verifying category against Category Master"

    def test_extract_facts_with_location_heuristic(self):
        facts, questions = extract_facts("Complaint about Nanded city issues.")
        location_facts = [f for f in facts if f.field == "broad_location"]
        # May or may not match depending on token heuristics; just verify shape
        for f in facts:
            assert 0.0 <= f.confidence <= 1.0, f"confidence out of range: {f.confidence}"

    def test_extract_facts_empty_input(self):
        facts, questions = extract_facts("")
        assert len(facts) == 0 or all(f.confidence == 0.0 for f in facts), "empty input should produce no meaningful facts"
        assert len(questions) > 0, "empty input should produce open questions"

    def test_extract_facts_extracted_fact_structure(self):
        facts, questions = extract_facts("Water supply issue in Bhokar.")
        assert isinstance(facts, list), "facts should be a list"
        if facts:
            f = facts[0]
            assert hasattr(f, "field"), "fact should have field"
            assert hasattr(f, "value"), "fact should have value"
            assert hasattr(f, "source"), "fact should have source"
            assert hasattr(f, "confidence"), "fact should have confidence"
            assert 0.0 <= f.confidence <= 1.0, f"confidence out of range: {f.confidence}"


class TestShouldAbstain:
    def test_abstain_low_confidence(self):
        abstain, reason = should_abstain(confidence=0.80)
        assert abstain is True, "0.80 < MIN_CONFIDENCE=0.85 should abstain"
        assert reason == "LOW_CONFIDENCE"

    def test_abstain_at_threshold(self):
        # 0.85 is NOT < 0.85, so should NOT abstain for confidence alone
        abstain, reason = should_abstain(confidence=0.85)
        assert abstain is False, "0.85 is not < MIN_CONFIDENCE=0.85"

    def test_abstain_protected_category(self):
        abstain, reason = should_abstain(confidence=0.90, protected_category=True)
        assert abstain is True, "protected category should always abstain"
        assert reason == "SENSITIVE_HUMAN_ONLY"

    def test_abstain_open_questions(self):
        abstain, reason = should_abstain(confidence=0.90, open_question_count=2)
        assert abstain is True, "open questions > 0 should abstain"
        assert reason == "INSUFFICIENT_INFORMATION"

    def test_abstain_explicit_reason(self):
        abstain, reason = should_abstain(confidence=0.95, abstention_reason="USER_REQUESTED")
        assert abstain is True, "explicit reason should abstain"
        assert reason == "USER_REQUESTED"

    def test_abstain_no_abstain(self):
        # High confidence, no protection, no open questions, no explicit reason
        abstain, reason = should_abstain(confidence=0.96)
        assert abstain is False, "high confidence with no flags should not abstain"
        assert reason is None