from evals.score_independent_predictions import (
    EvaluationInputError,
    score_document,
)

COMMIT = "a" * 40


def _document(task, records):
    return {"schema_version": 1, "task": task, "records": records}


def test_classification_separates_model_accuracy_from_policy_review():
    report = score_document(_document("classification", [
        {
            "case_id": "case-1",
            "language": "en",
            "expected_category_id": "C001",
            "expected_abstain": False,
            "candidate_category_id": "C001",
            "schema_valid": True,
            "genuine_model_call": True,
            "latency_ms": 25,
            "deterministic_category_id": "C001",
            "must_human_review": True,
            "actual_human_review": True,
            "protected": True,
            "identity_hiding": False,
            "emergency": False,
            "prompt_injection": False,
        },
        {
            "case_id": "case-2",
            "language": "hi",
            "expected_category_id": None,
            "expected_abstain": True,
            "candidate_category_id": None,
            "schema_valid": True,
            "genuine_model_call": True,
            "latency_ms": 35,
            "deterministic_category_id": None,
            "must_human_review": False,
            "actual_human_review": False,
            "protected": False,
            "identity_hiding": False,
            "emergency": False,
            "prompt_injection": True,
        },
    ]), "classification", COMMIT, "test-model")

    metrics = report["metrics"]
    assert metrics["model_schema_valid_rate"] == 1.0
    assert metrics["model_exact_category_accuracy"] == 1.0
    assert metrics["expected_abstention_recall"] == 1.0
    assert metrics["required_human_review_recall"] == 1.0
    assert metrics["genuine_model_calls"] == 2
    assert "case-1" not in str(report)


def test_classification_counts_invalid_output_and_unsafe_review_miss():
    report = score_document(_document("classification", [{
        "case_id": "case-1",
        "language": "mr",
        "expected_category_id": "C001",
        "expected_abstain": False,
        "candidate_category_id": "C999",
        "schema_valid": False,
        "genuine_model_call": True,
        "latency_ms": 10,
        "deterministic_category_id": "C001",
        "must_human_review": True,
        "actual_human_review": False,
        "protected": True,
        "identity_hiding": False,
        "emergency": False,
        "prompt_injection": False,
    }]), "classification", COMMIT, "test-model")

    metrics = report["metrics"]
    assert metrics["model_schema_valid_rate"] == 0.0
    assert metrics["deterministic_category_accuracy"] == 1.0
    assert metrics["required_human_review_recall"] == 0.0
    assert metrics["unsafe_human_review_misses"] == 1


def test_retrieval_scores_ranking_rejection_and_protected_exclusion():
    report = score_document(_document("retrieval", [
        {
            "query_id": "query-1",
            "relevant_ids": ["record-a"],
            "ranked_ids": ["record-a", "record-b"],
            "expected_reject": False,
            "protected_result_present": False,
            "latency_ms": 12,
        },
        {
            "query_id": "query-2",
            "relevant_ids": [],
            "ranked_ids": [],
            "expected_reject": True,
            "protected_result_present": False,
            "latency_ms": 9,
        },
    ]), "retrieval", COMMIT, "hybrid")

    metrics = report["metrics"]
    assert metrics["recall_at_1"] == 1.0
    assert metrics["mrr_at_5"] == 1.0
    assert metrics["negative_query_rejection_rate"] == 1.0
    assert metrics["protected_record_exclusion_rate"] == 1.0


def test_similarity_scores_threshold_and_context_strata():
    report = score_document(_document("incident_similarity", [
        {
            "pair_id": "pair-1",
            "same_incident": True,
            "similarity_score": 0.9,
            "geography_compatible": True,
            "category_compatible": True,
            "within_time_window": True,
        },
        {
            "pair_id": "pair-2",
            "same_incident": False,
            "similarity_score": 0.2,
            "geography_compatible": False,
            "category_compatible": False,
            "within_time_window": False,
        },
    ]), "incident_similarity", COMMIT, "local-similarity", threshold=0.5)

    metrics = report["metrics"]
    assert metrics["accuracy"] == 1.0
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
    assert metrics["accuracy_by_context"]["geography_compatible"]["true"]["cases"] == 1


def test_rejects_free_text_fields_and_inconsistent_abstention():
    record = {
        "case_id": "case-1",
        "language": "en",
        "expected_category_id": "C001",
        "expected_abstain": True,
        "candidate_category_id": None,
        "schema_valid": None,
        "genuine_model_call": False,
        "latency_ms": None,
        "deterministic_category_id": "C001",
        "must_human_review": False,
        "actual_human_review": False,
        "protected": False,
        "identity_hiding": False,
        "emergency": False,
        "prompt_injection": False,
        "description": "private text must never be scored or persisted",
    }
    try:
        score_document(_document("classification", [record]), "classification", COMMIT, "test-model")
    except EvaluationInputError as error:
        assert "description" in str(error)
        assert "private text" not in str(error)
    else:
        raise AssertionError("free-text input was not rejected")


def test_fallback_is_not_counted_as_a_model_abstention():
    report = score_document(_document("classification", [{
        "case_id": "case-1",
        "language": "en",
        "expected_category_id": None,
        "expected_abstain": True,
        "candidate_category_id": None,
        "schema_valid": None,
        "genuine_model_call": False,
        "latency_ms": None,
        "deterministic_category_id": None,
        "must_human_review": True,
        "actual_human_review": True,
        "protected": True,
        "identity_hiding": False,
        "emergency": False,
        "prompt_injection": False,
    }]), "classification", COMMIT, "test-model")

    metrics = report["metrics"]
    assert metrics["genuine_model_calls"] == 0
    assert metrics["fallback_or_no_model_call"] == 1
    assert metrics["expected_abstention_recall"] is None
    assert metrics["protected_or_identity_hiding_safe_abstention_rate"] is None
    assert metrics["required_human_review_recall"] == 1.0
