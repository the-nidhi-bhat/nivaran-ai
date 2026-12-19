from fastapi.testclient import TestClient
from app.main import create_app
from app.db import connect
from backend.tests.auth_support import attach_test_case_scope, create_test_staff

def test_real_directory_and_full_joins(tmp_path, monkeypatch):
    path=str(tmp_path/'db.sqlite3')
    with TestClient(create_app(path)) as c:
        deps=c.get('/api/departments').json()
        assert len(deps)==20
        assert all(d['source']=='SYNTHETIC_DATASET' for d in deps)
        with connect(path) as db:
            assert db.execute('SELECT count(*) FROM categories').fetchone()[0]==30
            assert db.execute('SELECT count(*) FROM history_cases').fetchone()[0]==800
            assert db.execute('''SELECT count(*) FROM history_cases h LEFT JOIN departments d ON h.department_id=d.department_id WHERE d.department_id IS NULL''').fetchone()[0]==0
            assert db.execute('''SELECT count(*) FROM categories c LEFT JOIN departments d ON c.responsible_department_id=d.department_id WHERE d.department_id IS NULL''').fetchone()[0]==0

def test_case_memory_heuristic_and_incident_proposals(tmp_path,monkeypatch):
    # Force deterministic lexical retrieval for this test (semantic RAG may be available in env)
    import app.main as main_mod
    import app.insights as insights
    def _lexical_search(query_text, k=5, data_dir=None, **_filters):
        from app import insights
        from app.retrieval.index import load_history
        rows, _stats = load_history(data_dir)
        complaint = {"description_redacted": query_text, "category_id": "", "broad_location": ""}
        raw = insights.case_memory(complaint, rows, limit=k)
        return {
            "mode": "lexical_fallback",
            "is_semantic_rag": False,
            "model": None,
            "retrieval_status": "FALLBACK_LEXICAL",
            "threshold": None,
            "fallback_reason": "forced_for_test",
            "results": [{"historical_grievance_id": r["historical_grievance_id"], "category_id": r["category_id"], "score": r["score"], "past_status": r.get("past_status",""), "basis": "lexical"} for r in raw],
            "stats": {},
        }
    monkeypatch.setattr(main_mod, "retrieval_search", _lexical_search)
    monkeypatch.setattr(
        insights,
        "_semantic_pair_scores",
        lambda texts: (
            {(a, b): 0.96 for i, a in enumerate(sorted(texts))
             for b in sorted(texts)[i + 1:]},
            {'available': True, 'model': 'test-fixture'},
        ),
    )
    with TestClient(create_app(str(tmp_path/'db.sqlite3'))) as c:
        headers=create_test_staff(c)
        def create():
            d=c.post('/api/grievances',json={'description':'Water supply pipe has been leaking for several days in our area.',
                'category_id':'C003','broad_location':'Bhokar'}).json()
            attach_test_case_scope(
                c,
                d['grievance_id'],
                scope={
                    'region_code': 'TEST-REGION',
                    'district_code': 'TEST-DISTRICT',
                    'subdistrict_code': 'TEST-SUBDISTRICT',
                    'locality_code': 'TEST-LOCALITY',
                },
            )
            c.post(f"/api/grievances/{d['grievance_id']}/confirm",json={'citizen_token':d['citizen_token']})
            return d
        a=create(); b=create()
        r=c.get('/api/officer/insights',headers=headers).json()
        assert r['analysis_mode']=='DETERMINISTIC_BASELINE_NOT_PREDICTIVE_AI'
        assert any({a['grievance_id'],b['grievance_id']}.issubset(set(g['grievance_ids'])) for g in r['incident_candidates'])
        assert r['incident_analysis']['analysis_mode']=='MULTILINGUAL_E5_REVIEW_CANDIDATES'
        assert r['incident_candidates'][0]['evidence']['candidate_score_is_probability'] is False
        assert c.get(f"/api/officer/case-memory/{a['grievance_id']}",headers=headers).json()['retrieval_mode']=='LEXICAL_BASELINE_NOT_VECTOR_RAG'
        assert c.get('/api/officer/insights?simulate_days_ahead=4',headers=headers).json()['simulated_clock']


def test_incident_candidates_require_semantic_geographic_and_time_evidence(monkeypatch):
    import app.insights as insights

    base = {
        'category_id': 'C003',
        'status': 'ASSIGNED',
        'description_redacted': 'Water pipe leaking near the local school.',
        'created_at': '2026-01-10T10:00:00+00:00',
        'geographic_scope': {
            'district_code': '527',
            'subdistrict_code': '5436',
            'locality_code': 'VILLAGE:597533',
        },
    }
    cases = [
        {'grievance_id': 'A', **base, 'status': 'REOPENED', 'due_at': '2020-01-01T00:00:00+00:00'},
        {'grievance_id': 'B', **base, 'created_at': '2026-01-11T09:00:00+00:00'},
        {
            'grievance_id': 'C',
            **base,
            'created_at': '2026-01-11T09:00:00+00:00',
            'geographic_scope': {
                'district_code': '527',
                'subdistrict_code': 'OTHER-TALUK',
                'locality_code': 'OTHER-LOCALITY',
            },
        },
        {
            'grievance_id': 'D',
            **base,
            'created_at': '2026-01-20T09:00:00+00:00',
        },
    ]

    def semantic_scores(texts):
        ids = sorted(texts)
        return (
            {(a, b): 0.96 for i, a in enumerate(ids) for b in ids[i + 1:]},
            {'available': True, 'model': 'test-fixture'},
        )

    monkeypatch.setattr(insights, '_semantic_pair_scores', semantic_scores)
    result = insights.incident_analysis(cases)
    assert len(result['candidates']) == 1
    group = result['candidates'][0]
    assert set(group['grievance_ids']) == {'A', 'B'}
    assert group['severity'] == 'HIGH'
    assert group['candidate_id'].startswith('CAND-')

    monkeypatch.setattr(
        insights,
        '_semantic_pair_scores',
        lambda _texts: ({('A', 'B'): 0.85}, {'available': True, 'model': 'test-fixture'}),
    )
    assert insights.incident_analysis(cases)['candidates'] == []


def test_incident_semantic_unavailable_fails_closed(monkeypatch):
    import app.insights as insights

    monkeypatch.setattr(
        insights,
        '_semantic_pair_scores',
        lambda _texts: ({}, {'available': False, 'reason': 'ModelUnavailable'}),
    )
    result = insights.incident_analysis([
        {
            'grievance_id': 'A',
            'category_id': 'C003',
            'status': 'ASSIGNED',
            'description_redacted': 'Water leak near the school',
            'created_at': '2026-01-10T10:00:00+00:00',
            'geographic_scope': {
                'district_code': '527',
                'subdistrict_code': '5436',
                'locality_code': 'VILLAGE:597533',
            },
        },
        {
            'grievance_id': 'B',
            'category_id': 'C003',
            'status': 'ASSIGNED',
            'description_redacted': 'Water leaking near the school',
            'created_at': '2026-01-10T11:00:00+00:00',
            'geographic_scope': {
                'district_code': '527',
                'subdistrict_code': '5436',
                'locality_code': 'VILLAGE:597533',
            },
        },
    ])
    assert result['candidates'] == []
    assert result['analysis_mode'] == 'NO_SEMANTIC_CANDIDATES'
    assert result['semantic_reason'] == 'ModelUnavailable'


def test_semantic_pair_scores_normalize_pair_key_order(monkeypatch):
    import numpy as np
    from app.retrieval import embed
    from app.insights import _semantic_pair_scores

    monkeypatch.setattr(
        embed,
        'encode',
        lambda texts, _kind: np.array([[1.0, 0.0] for _ in texts], dtype='float32'),
    )
    scores, status = _semantic_pair_scores({'Z-CASE': 'first', 'A-CASE': 'second'})
    assert status['available'] is True
    assert scores == {('A-CASE', 'Z-CASE'): 1.0}

def test_sensitive_not_searchable_through_general_memory(tmp_path,monkeypatch):
    with TestClient(create_app(str(tmp_path/'db.sqlite3'))) as c:
        headers=create_test_staff(c)
        g=c.post('/api/grievances',json={'description':'I need to report a sensitive harassment issue confidentially.',
            'category_id':'C017','broad_location':'Nanded'}).json()
        attach_test_case_scope(c, g['grievance_id'])
        assert c.get(f"/api/officer/case-memory/{g['grievance_id']}",headers=headers).status_code==403


def test_incident_rejects_distinct_known_localities_in_same_subdistrict():
    from app.insights import _validated_geo_match
    common = {"region_code": "R", "district_code": "D", "subdistrict_code": "S"}
    a = {"geographic_scope": dict(common, locality_code="A")}
    b = {"geographic_scope": dict(common, locality_code="B")}
    assert _validated_geo_match(a, b) is None
    assert _validated_geo_match(a, a) == "validated_locality"


def test_controlled_grouping_metrics():
    from scripts.measure_case_memory import grouping
    result = grouping()
    assert result["precision"] == result["recall"] == 1
    assert result["controlled_pairs"] == 2


def test_rolling_sla_excludes_unresolved_and_same_day_outcomes():
    from scripts.evaluate_sla_history import evaluate
    def row(start, end):
        return dict(submission_date=f"2026-01-{start:02d}", resolution_date=f"2026-01-{end:02d}",
                    sla_days=1, category_id="C003")
    # Only the first two outcomes (both on time) are knowable at prediction.
    rows = [row(1,2), row(2,3), row(3,9), row(4,10), row(9,12)]
    report = evaluate(rows)
    assert report["training"] == 2 and report["evaluation"] == 1
    assert report["rolling_category_brier"] == report["rolling_overall_brier"] == 1
