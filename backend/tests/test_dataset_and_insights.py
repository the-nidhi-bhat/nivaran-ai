from fastapi.testclient import TestClient
from app.main import create_app
from app.db import connect

def test_real_directory_and_full_joins(tmp_path, monkeypatch):
    monkeypatch.setenv('NIVARAN_DEMO_ADMIN_KEY','local-test-key')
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
    monkeypatch.setenv('NIVARAN_DEMO_ADMIN_KEY','local-test-key')
    # Force deterministic lexical retrieval for this test (semantic RAG may be available in env)
    import app.main as main_mod
    def _lexical_search(query_text, k=5, data_dir=None):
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
    with TestClient(create_app(str(tmp_path/'db.sqlite3'))) as c:
        headers={'X-Demo-Admin-Key':'local-test-key'}
        def create():
            d=c.post('/api/grievances',json={'description':'Water supply pipe has been leaking for several days in our area.',
                'category_id':'C003','broad_location':'Bhokar'}).json()
            c.post(f"/api/grievances/{d['grievance_id']}/confirm",json={'citizen_token':d['citizen_token']})
            return d
        a=create(); b=create()
        r=c.get('/api/officer/insights',headers=headers).json()
        assert r['analysis_mode']=='DETERMINISTIC_BASELINE_NOT_PREDICTIVE_AI'
        assert any({a['grievance_id'],b['grievance_id']}.issubset(set(g['grievance_ids'])) for g in r['incident_candidates'])
        assert c.get(f"/api/officer/case-memory/{a['grievance_id']}",headers=headers).json()['retrieval_mode']=='LEXICAL_BASELINE_NOT_VECTOR_RAG'
        assert c.get('/api/officer/insights?simulate_days_ahead=4',headers=headers).json()['simulated_clock']

def test_sensitive_not_searchable_through_general_memory(tmp_path,monkeypatch):
    monkeypatch.setenv('NIVARAN_DEMO_ADMIN_KEY','local-test-key')
    with TestClient(create_app(str(tmp_path/'db.sqlite3'))) as c:
        g=c.post('/api/grievances',json={'description':'I need to report a sensitive harassment issue confidentially.',
            'category_id':'C017','broad_location':'Nanded'}).json()
        assert c.get(f"/api/officer/case-memory/{g['grievance_id']}",headers={'X-Demo-Admin-Key':'local-test-key'}).status_code==403
