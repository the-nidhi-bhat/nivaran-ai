"""M1 semantic retrieval tests (app/retrieval).

Runs everywhere: ingestion/normalization/fallback tests are numpy-free so they execute in
CI (which installs only backend/requirements.txt). Embedding-dependent tests skip honestly
when sentence-transformers is absent instead of claiming a pass.
"""
import ast
import json
import unicodedata
from pathlib import Path

import pytest

from app.retrieval import embed, index, query

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _eligible_ids() -> set:
    corpus = index.build_corpus(DATA_DIR)
    return set(corpus["ids"])


def _semantic_search(text, **kwargs):
    result = query.search(text, **kwargs)
    if not result["is_semantic_rag"]:
        pytest.skip(f"embedding model unavailable: {result.get('fallback_reason')}")
    return result


def test_history_ingested_with_canonical_flags():
    rows, stats = index.load_history(DATA_DIR)
    assert stats["history_rows"] == 800 == len(rows)
    assert len({r["grievance_id"] for r in rows}) == 800
    assert stats["unknown_category_rows"] == 0
    assert stats["flag_mismatch_rows"] == 0  # history columns agree with Category Master
    assert all(isinstance(r["sensitive"], bool) for r in rows)
    assert all(isinstance(r["identity_hiding"], bool) for r in rows)


def test_protected_records_excluded_from_general_corpus():
    rows, _ = index.load_history(DATA_DIR)
    expected = {r["grievance_id"] for r in rows if not (r["sensitive"] or r["identity_hiding"])}
    protected = {r["grievance_id"] for r in rows if r["sensitive"] or r["identity_hiding"]}
    assert protected, "fixture must contain protected records"
    corpus = index.build_corpus(DATA_DIR)
    assert set(corpus["ids"]) == expected
    assert corpus["stats"]["excluded_protected"] == len(protected)
    assert corpus["stats"]["eligible_records"] == 800 - len(protected)


def test_grievance_ids_preserved_verbatim():
    rows, _ = index.load_history(DATA_DIR)
    corpus = index.build_corpus(DATA_DIR)
    assert all(i.startswith("GRV-") for i in corpus["ids"])
    assert set(corpus["ids"]).issubset({r["grievance_id"] for r in rows})


def test_redact_masks_phone_and_email():
    assert index.redact("call me on 9876543210 or a@b.com") == "call me on [PHONE] or [EMAIL]"
    corpus = index.build_corpus(DATA_DIR)
    assert corpus["passages"], "indexed passages must exist"
    assert all(isinstance(p, str) and p for p in corpus["passages"])


def test_normalize_preserves_devanagari_and_nfc():
    text = "सड़क पर\t गड्ढा है।  मराठी"
    out = embed.normalize_text(text)
    assert "गड्ढा" in out
    assert "मराठी" in out
    assert "\t" not in out
    assert "  " not in out
    assert unicodedata.is_normalized("NFC", out)
    assert embed.normalize_text("a\x00b") == "a b"
    # ZWJ/ZWNJ (Cf) must survive: they carry Devanagari conjunct meaning
    zwj = "\u0915\u094d\u200d\u0930"
    assert "\u200d" in embed.normalize_text(zwj)


def test_empty_query_returns_explicit_status():
    for blank in ("", "   ", "\n\t"):
        result = query.search(blank)
        assert result["retrieval_status"] == "EMPTY_QUERY"
        assert result["results"] == []
        assert result["is_semantic_rag"] is False


def test_model_unavailable_is_labelled_lexical_fallback(monkeypatch):
    monkeypatch.setattr(embed, "available", lambda: False)
    monkeypatch.setattr(embed, "_encoder", None)
    result = query.search("The water supply pipe has been leaking for several days", k=5)
    assert result["mode"] == "lexical_fallback"
    assert result["is_semantic_rag"] is False
    assert result["retrieval_status"] == "FALLBACK_LEXICAL"
    assert result["fallback_reason"]
    assert result["model"] is None
    assert result["results"], "lexical baseline should still answer a water complaint"
    for row in result["results"]:
        assert "LEXICAL" in row["basis"]
        assert "NOT semantic RAG" in row["basis"]
        assert "resolution_text" not in row and "complaint_text" not in row


def test_retrieval_trace_contains_sanitized_retrieved_ids(tmp_path, monkeypatch):
    trace_dir = tmp_path / "traces"
    monkeypatch.setenv("NIVARAN_TRACE_DIR", str(trace_dir))
    monkeypatch.setenv("NIVARAN_USE_E5", "0")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "")
    monkeypatch.setenv("NIVARAN_OTLP_ENDPOINT", "")
    monkeypatch.setattr(embed, "available", lambda: False)
    monkeypatch.setattr(embed, "_encoder", None)
    monkeypatch.setattr(embed, "model_cache_fingerprint", lambda: "test-cache-fingerprint")

    result = query.search("The water supply pipe has been leaking for several days", k=5)
    retrieved_ids = [
        row["historical_grievance_id"] for row in result["results"]
    ]
    assert retrieved_ids

    records = [
        json.loads(line)
        for line in (trace_dir / "nivaran_trace.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    retrieval_trace = next(record for record in records if record["event"] == "retrieval_search")
    assert retrieval_trace["retrieved_case_ids"] == retrieved_ids
    assert set(retrieval_trace) <= {
        "ts", "event", "component", "scenario", "retrieval_status", "retrieval_mode",
        "ranking_method", "mode", "retrieved_case_ids", "result_count", "fallback_used",
        "latency_ms", "trace_id",
    }


def test_fallback_never_returns_protected_records(monkeypatch):
    monkeypatch.setattr(embed, "available", lambda: False)
    monkeypatch.setattr(embed, "_encoder", None)
    eligible = _eligible_ids()
    result = query.search("water supply pipe leaking street repair", k=10)
    assert result["mode"] == "lexical_fallback"
    for row in result["results"]:
        assert row["historical_grievance_id"] in eligible


def test_bm25_unicode_and_category_location_filters():
    built = {
        "records": [
            {
                "grievance_id": "GRV-001",
                "category_id": "C003",
                "broad_location_taluka": "Bhokar",
                "status": "OPEN",
            },
            {
                "grievance_id": "GRV-002",
                "category_id": "C008",
                "broad_location_taluka": "Bhokar",
                "status": "OPEN",
            },
            {
                "grievance_id": "GRV-003",
                "category_id": "C003",
                "broad_location_taluka": "Hadgaon",
                "status": "OPEN",
            },
        ],
        "passages": [
            "पाइपलाइन से पानी लगातार लीक हो रहा है",
            "नाली जाम है और बारिश का पानी सड़क पर जमा है",
            "पानी की पाइपलाइन में रिसाव की मरम्मत चाहिए",
        ],
    }

    results, stats = query._rank_candidates(
        "पाइपलाइन से पानी लीक हो रहा है",
        built,
        None,
        k=5,
        threshold=0.8,
        category_id="C003",
        allowed_locations=["Bhokar"],
        strategy="bm25",
    )

    assert [row["historical_grievance_id"] for row in results] == ["GRV-001"]
    assert results[0]["dense_score"] is None
    assert "LEXICAL" in results[0]["basis"]
    assert results[0]["bm25_score"] > 0
    assert stats["eligible_records"] == 1


def test_bm25_minimum_score_abstains_on_weak_overlap():
    built = {
        "records": [{
            "grievance_id": "GRV-001",
            "category_id": "C003",
            "broad_location_taluka": "Bhokar",
            "status": "OPEN",
        }],
        "passages": ["a distant star is visible"],
    }

    results, _ = query._rank_candidates(
        "a star is far away",
        built,
        None,
        k=5,
        threshold=query.DEFAULT_MIN_COSINE,
        strategy="bm25",
        min_bm25_score=query.MIN_BM25_SCORE,
    )

    assert results == []


def test_rrf_combines_dense_and_bm25_without_exposing_text():
    np = pytest.importorskip("numpy")
    built = {
        "records": [
            {
                "grievance_id": "GRV-001",
                "category_id": "C003",
                "broad_location_taluka": "Bhokar",
                "status": "OPEN",
            },
            {
                "grievance_id": "GRV-002",
                "category_id": "C003",
                "broad_location_taluka": "Bhokar",
                "status": "OPEN",
            },
        ],
        "passages": ["water pipe leakage", "water supply disruption"],
        "matrix": np.asarray([[0.94, 0.1], [0.85, 0.2]], dtype="float32"),
    }

    results, stats = query._rank_candidates(
        "water pipe leaking",
        built,
        np.asarray([1.0, 0.0], dtype="float32"),
        k=2,
        threshold=0.8,
    )

    assert stats["ranking_method"] == "reciprocal_rank_fusion"
    assert results
    assert results[0]["dense_score"] >= 0.8
    assert results[0]["bm25_score"] > 0
    assert results[0]["rrf_score"] == results[0]["score"]
    assert all("complaint_text" not in row and "resolution_text" not in row for row in results)


def test_package_contains_no_network_or_llm_imports():
    package = Path(index.__file__).parent
    forbidden = {
        "requests",
        "httpx",
        "urllib",
        "socket",
        "openai",
        "langchain",
        "langgraph",
        "anthropic",
    }
    seen = set()
    for py in package.glob("*.py"):
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                seen.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                seen.add(node.module.split(".")[0])
    assert not (seen & forbidden), f"unexpected network/LLM imports: {seen & forbidden}"


def test_api_contract_has_no_new_retrieval_route(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import create_app

    app = create_app(str(tmp_path / "contract.sqlite3"))
    paths = {getattr(r, "path", None) for r in app.routes}
    assert "/api/officer/case-memory/{gid}" in paths  # unchanged contract surface
    assert not any(p and ("retrieval" in p or "embed" in p) for p in paths)
    with TestClient(app) as client:  # module imports did not break the running server
        assert client.get("/health").json()["ok"]


def test_semantic_ranking_returns_ranked_source_ids():
    eligible = _eligible_ids()
    result = _semantic_search(
        "The water supply pipe has been leaking for several days in the village.", k=5
    )
    assert result["mode"] == "semantic"
    assert result["retrieval_status"] == "OK"
    assert result["model"] == embed.MODEL_NAME
    assert 1 <= len(result["results"]) <= 5
    ids = [r["historical_grievance_id"] for r in result["results"]]
    assert len(set(ids)) == len(ids), "no duplicate citations"
    assert set(ids) <= eligible
    scores = [r["score"] for r in result["results"]]
    assert scores == sorted(scores, reverse=True)
    assert all(
        row["dense_score"] is None or row["dense_score"] >= result["threshold"]
        for row in result["results"]
    )
    assert result["ranking_method"] == "reciprocal_rank_fusion"
    assert all(r["category_id"].startswith("C") for r in result["results"])
    for row in result["results"]:
        assert "complaint_text" not in row and "resolution_text" not in row


def test_multilingual_queries_return_semantic_results():
    queries = {
        "hi": "सड़क पर बदहाल गड्ढा है, पानी से लोग लोग रहे हैं।",
        "mr": "पाण्याच्या पाइपलाइनमधून सतत गळती होत आहे.",
        "mixed": "Bhokar mein paani ki pipeline toot gayi hai, पानी की सड़क से लीक हो रही है.",
    }
    for language, text in queries.items():
        result = _semantic_search(text, k=5)
        assert result["retrieval_status"] == "OK", f"{language}: {result['retrieval_status']}"
        assert result["results"], language
        assert all(
            r["dense_score"] is None or r["dense_score"] >= result["threshold"]
            for r in result["results"]
        )


def test_unrelated_query_returns_no_relevant_results():
    result = _semantic_search(
        "Quantum entanglement in semiconductor devices for spacecraft navigation and "
        "orbital mechanics.",
        k=5,
    )
    assert result["is_semantic_rag"] is True  # semantic ran, it just found nothing usable
    assert result["retrieval_status"] == "NO_RELEVANT_RESULTS"
    assert result["results"] == []


def test_repeated_index_loading_uses_cache(monkeypatch, tmp_path):
    numpy = pytest.importorskip("numpy")  # optional vector-cache dependency

    def encode_once(passages, prefix):
        assert prefix == "passage"
        return numpy.ones((len(passages), 2), dtype=numpy.float32)

    monkeypatch.setattr(embed, "encode", encode_once)
    monkeypatch.setenv("NIVARAN_RETRIEVAL_CACHE_DIR", str(tmp_path))
    first = index.load_or_build(DATA_DIR)
    assert first["stats"]["cache_hit"] is False
    assert (tmp_path / f"index-{first['stats']['dataset_digest'][:24]}.npz").exists()
    monkeypatch.setattr(embed, "encode", lambda *_: pytest.fail("cache hit re-encoded corpus"))
    second = index.load_or_build(DATA_DIR)
    assert second["stats"]["cache_hit"] is True
    assert second["matrix"].shape == first["matrix"].shape
    assert [r["grievance_id"] for r in second["records"]] == [
        r["grievance_id"] for r in first["records"]
    ]
    assert Path(second["stats"]["cache_path"]).is_absolute()
    assert "projects main" not in second["stats"]["cache_path"], "cache must stay outside repo"


def test_lexical_tokens_preserve_indic_vowels():
    from app.retrieval.query import _tokens
    assert _tokens("पाणी, पानी!") == ["पाणी", "पानी"]


@pytest.mark.parametrize("query_text, passage", [
    ("पानी की पाइपलाइन लीक है", "water leaking from pipeline"),
    ("नाली जाम है", "blocked drain"),
    ("कचरा उचलला नाही", "waste has not been collected"),
])
def test_local_lexical_expansion(query_text, passage):
    scores = query._bm25_scores(query_text, [passage, "unrelated vehicle registration"])
    assert scores[0] > 0
    assert scores[1] == 0


def test_one_scoped_record_retains_text_relevance_and_excludes_holds():
    from app.retrieval import query
    built = {
        "records": [dict(grievance_id=str(i), category_id="C003",
                         broad_location_taluka="A" if i < 2 else "B",
                         protected_disclosure_review=i == 0) for i in range(22)],
        "passages": ["blocked drain stagnant water"] * 2 + ["streetlight fault"] * 20,
    }
    results, _ = query._rank_candidates("blocked drain stagnant water", built, None, k=5,
        threshold=0, strategy="bm25", allowed_locations=["A"], min_bm25_score=query.MIN_BM25_SCORE)
    assert [r["historical_grievance_id"] for r in results] == ["1"]


def test_nonfinite_dense_ranking_falls_back_to_real_bm25(monkeypatch):
    np = pytest.importorskip("numpy")
    from app.retrieval import embed
    corpus = index.build_corpus()
    corpus["matrix"] = np.full((len(corpus["records"]), 1), np.nan)
    monkeypatch.setattr(embed, "enabled", lambda: True)
    monkeypatch.setattr(embed, "encode", lambda *args: np.ones((1, 1)))
    monkeypatch.setattr(index, "load_or_build", lambda *a, **kw: corpus)
    result = query.search("bus shelter damaged roof Bhokar Town")
    assert result["ranking_method"] == "bm25"
    assert result["fallback_reason"] == "INVALID_DENSE_RANKING:ValueError"
    assert result["results"][0]["historical_grievance_id"] == "GRV-00001"
    assert not result["is_semantic_rag"]
