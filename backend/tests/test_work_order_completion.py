import threading
import sqlite3
from fastapi.testclient import TestClient
from app.main import create_app

ADMIN = {'X-Demo-Admin-Key': 'test-key-not-for-production'}


def test_concurrent_work_order_completion_independent_connections(tmp_path, monkeypatch):
    monkeypatch.setenv('NIVARAN_DEMO_ADMIN_KEY', 'test-key-not-for-production')
    db = str(tmp_path / 'concurrent.sqlite3')
    app = create_app(db)
    with TestClient(app) as client:
        g = client.post('/api/grievances', json={
            'description': 'Streetlight not working near the main road for three days.',
            'category_id': 'C003', 'broad_location': 'Bhokar'
        }).json()
        gid = g['grievance_id']
        token = g['citizen_token']
        r = client.post(f'/api/grievances/{gid}/confirm', json={'citizen_token': token})
        assert r.status_code == 200
        q = client.get('/api/officer/queue', headers=ADMIN).json()
        oid = q['work_orders'][0]['work_order_id']

    results = []
    errors = []

    def complete_once():
        try:
            app2 = create_app(db)
            with TestClient(app2) as c2:
                resp = c2.post(f'/api/officer/work-orders/{oid}/complete', headers=ADMIN,
                               json={'completion_note': 'Verified completion with independent connection.'})
                results.append(resp.status_code)
        except Exception as e:
            errors.append(str(e))

    t1 = threading.Thread(target=complete_once)
    t2 = threading.Thread(target=complete_once)
    t1.start(); t2.start(); t1.join(); t2.join()

    assert not errors, errors
    assert sorted(results) in ([200, 200], [200, 409])
    # Final state: exactly one completion, grievance awaiting citizen.
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    wo = con.execute('SELECT state, officer_verified FROM work_orders WHERE work_order_id=?', (oid,)).fetchone()
    g_row = con.execute('SELECT status FROM grievances WHERE grievance_id=?', (gid,)).fetchone()
    audits = con.execute("SELECT action FROM audit_events WHERE grievance_id=? AND action='WORK_COMPLETED'", (gid,)).fetchall()
    con.close()
    assert wo['state'] == 'COMPLETED'
    assert wo['officer_verified'] == 1
    assert g_row['status'] == 'AWAITING_CITIZEN'
    assert len(audits) >= 1
