"""Offline synthetic acceptance probe. See docs/integration/TEST_RESULTS.md."""
from pathlib import Path
import os, sqlite3
import sys
from tempfile import TemporaryDirectory
from datetime import datetime
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.agents.backend_adapter import GrievanceBackendAdapter
from app.retrieval.query import search, _lexical_fallback
from app.voice.transcribe import VoiceTranscriber, to_intake_input
from backend.tests.auth_support import attach_test_case_scope, create_test_staff
with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    os.environ['NIVARAN_DB_PATH'] = str(Path(tmp) / 'demo.db')
    a = GrievanceBackendAdapter()
    staff_headers = create_test_staff(a.client)
    access_token = staff_headers['Authorization'].removeprefix('Bearer ')
    case = a.submit_and_confirm(description='The water supply pipe is leaking.', category_id='C003', broad_location='Bhokar', correlation_key='fixture')
    assert case.success, case.safe_dict()
    gid = case.payload['grievance_id']
    attach_test_case_scope(a.client, gid)
    a.close()
    a = GrievanceBackendAdapter()
    c = a.client
    staff_headers = {'Authorization': f'Bearer {access_token}'}
    assert any((w['grievance_id'] == gid for w in c.get('/api/officer/queue', headers=staff_headers).json()['work_orders']))
    print('Independent adapter reopened assigned work order:', gid)
    draft = c.post('/api/grievances', json=dict(description='The water supply pipe is still leaking.', category_id='C003', broad_location='Bhokar')).json()
    g = draft['grievance_id']
    attach_test_case_scope(c, g)
    token = {'citizen_token': draft['citizen_token']}
    r = c.post(f'/api/grievances/{g}/confirm', json=token)
    assert r.status_code == 200
    assert c.post(f'/api/grievances/{g}/confirm', json=token).status_code == 409
    con = sqlite3.connect(os.environ['NIVARAN_DB_PATH'])
    sla, confirmed, due = con.execute('select sla_days,confirmed_at,due_at from grievances join categories using(category_id) where grievance_id=?', (g,)).fetchone()
    assert abs((datetime.fromisoformat(due) - datetime.fromisoformat(confirmed)).total_seconds() - sla * 86400) < 1
    for attempt in range(2):
        assert c.post('/api/notifications', headers=staff_headers, json=dict(grievance_id=g, channel='local_sla_review')).status_code == 201
    print('SLA days', sla, 'outbox rows on retry', con.execute('select count(*) from notifications where grievance_id=?', (g,)).fetchone()[0])
    group = {'incident_id': 'review-1', 'rationale': 'Officer reviewed synthetic pipeline reports'}
    assert c.post('/api/incident-groups', json=group).status_code == 401
    assert c.post('/api/incident-groups', headers=staff_headers, json=group).status_code == 201
    for i in [g, gid, g]:
        assert c.post('/api/incident-members', headers=staff_headers, json={'incident_id': 'review-1', 'grievance_id': i}).status_code == 201
    assert {m['grievance_id'] for m in c.get('/api/incident-groups/review-1', headers=staff_headers).json()['members']} == {g, gid}
    for review_key, expected in [("not-a-valid-session", False), (access_token, True),
                                 (access_token, True)]:
        review = a.persist_reviewed_group(access_token=review_key, grievance_ids=[gid, g])
        assert review.success is expected, review.safe_dict()
    print("Officer group adapter verified denial, persistence and retry.")
    from fastapi.testclient import TestClient
    c = TestClient(c.app, raise_server_exceptions=False)
    clear = {'action': 'clear_dispute', 'payload': {'grievance_id': g}}
    print('Clear without dispute', c.post('/api/agent/run', headers=staff_headers, json=clear).status_code)
    response = c.post(f'/api/grievances/{g}/feedback', json={**token, 'fixed': False, 'note': 'Synthetic outage persists'})
    print('Feedback', response.status_code, response.json().get('status'))
    assert con.execute('select citizen_feedback from grievances where grievance_id=?', (g,)).fetchone()[0] == 'Synthetic outage persists'
    print('Clear and retry', [c.post('/api/agent/run', headers=staff_headers, json=clear).status_code for _ in range(2)])
    con.close()
    a.close()
q = 'Water supply pipe leaking in Bhokar'
for result in [search(q, k=3), _lexical_fallback(q, 3, None, 'comparison')]:
    print(result['mode'], [(r['historical_grievance_id'], r['score']) for r in result['results']])
if 'SPRINT_WAV' not in os.environ:
    print('Voice sample not supplied. Set SPRINT_WAV to a synthetic spoken WAV file.')
    raise SystemExit(0)
v = VoiceTranscriber().transcribe(os.environ['SPRINT_WAV'])
print('Synthetic spoken English', v.status, v.real_call, v.transcript)
if v.transcript:
    print('Edited intake', bool(to_intake_input(v, 'The street light has stopped working.')))
