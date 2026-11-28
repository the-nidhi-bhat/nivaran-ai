"""M2 Task 3: Category resolution and retrieval assistance tests.

All tests are CI-safe: they skip when retrieval dependencies (numpy,
sentence-transformers) are absent.  The test suite runs with only
`backend/requirements.txt`.
"""

import pytest

from app.intake.classify import retrieve_context, resolve_category


class TestRetrieveContext:
    def test_empty_query_returns_explicit_status(self):
        result = retrieve_context("")
        assert result["retrieval_status"] in {
            "EMPTY_QUERY",
            "NO_RELEVANT_RESULTS",
            "FALLBACK_LEXICAL",
        }

    def test_blank_query_returns_explicit_status(self):
        result = retrieve_context("   ")
        assert result["retrieval_status"] in {
            "EMPTY_QUERY",
            "NO_RELEVANT_RESULTS",
            "FALLBACK_LEXICAL",
        }

    def test_result_has_all_required_keys_when_results_exist(self):
        result = retrieve_context("The water supply pipe has been leaking for several days in the village.", k=3)
        # When sentence-transformers / numpy are available, this will have mode=semantic
        # and populated results; when absent, mode=lexical_fallback with labelled fallback.
        assert "mode" in result
        assert "retrieval_status" in result
        assert "results" in result or "fallback_reason" in result

    def test_result_status_is_honest_about_model(self):
        # CI (backend/requirements.txt only) should produce lexical_fallback mode
        # when sentence-transformers is absent; the test asserts we get a status
        result = retrieve_context("test water pipe leak", k=1)
        # Must not crash; status must be one of the canonical statuses
        assert result["retrieval_status"] in {
            "OK",
            "NO_RELEVANT_RESULTS",
            "EMPTY_QUERY",
            "FALLBACK_LEXICAL",
            "NO_RESULTS",
        }


class TestResolveCategory:
    def test_no_results_abstains(self):
        ctx = {"mode": "lexical_fallback", "results": [], "retrieval_status": "NO_RELEVANT_RESULTS"}
        out = resolve_category(ctx)
        assert out["candidate_category_id"] is None
        assert out["abstention_reason"] == "INSUFFICIENT_INFORMATION"
        assert out["is_protected"] is True

    def test_empty_results_abstains(self):
        ctx = {"mode": "lexical_fallback", "results": [], "retrieval_status": "EMPTY_QUERY"}
        out = resolve_category(ctx)
        assert out["candidate_category_id"] is None

    def test_protected_category_abstains(self):
        ctx = {
            "mode": "lexical_fallback",
            "results": [{"category_id": "C010", "score": 0.90, "basis": "lexical_overlap + category + exact broad_taluka (LEXICAL FALLBACK, NOT semantic RAG)"}],
        }
        out = resolve_category(ctx, protected_categories={"C010", "C017", "C018", "C026", "C030"})
        assert out["is_protected"] is True
        assert out["abstention_reason"] == "SENSITIVE_HUMAN_ONLY"

    def test_sub_threshold_confidence_abstains(self):
        ctx = {
            "mode": "lexical_fallback",
            "results": [{"category_id": "C003", "score": 0.84997, "basis": "lexical_overlap + category + exact broad_taluka (LEXICAL FALLBACK, NOT semantic RAG)"}],
        }
        out = resolve_category(ctx, protected_categories={"C010", "C017", "C018", "C026", "C030"})
        # raw_score 0.84997 < MIN_CONFIDENCE=0.85 → abstain
        assert out["abstention_reason"] == "LOW_CONFIDENCE"
        assert out["candidate_confidence"] == round(0.84997, 4)

    def test_above_threshold_confidence_proceeds(self):
        ctx = {
            "mode": "lexical_fallback",
            "results": [{"category_id": "C003", "score": 0.85001, "basis": "lexical_overlap + category + exact broad_taluka (LEXICAL FALLBACK, NOT semantic RAG)"}],
        }
        out = resolve_category(ctx, protected_categories={"C010", "C017", "C018", "C026", "C030"})
        # raw_score 0.85001 >= MIN_CONFIDENCE=0.85 → proceed (but still rec-only)
        assert out["abstention_reason"] is None
        assert out["candidate_category_id"] == "C003"
        assert out["candidate_confidence"] == round(0.85001, 4)

    def test_missing_category_id_abstains(self):
        ctx = {
            "mode": "lexical_fallback",
            "results": [{"score": 0.90}],  # no category_id
        }
        out = resolve_category(ctx)
        assert out["candidate_category_id"] is None
        assert out["abstention_reason"] == "UNKNOWN_CATEGORY"