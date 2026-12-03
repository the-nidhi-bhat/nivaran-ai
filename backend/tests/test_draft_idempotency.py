import pytest
from fastapi.testclient import TestClient
from app.main import create_app

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('NIVARAN_DEMO_ADMIN_KEY', 'test-key-not-for-production')
    app = create_app(str(tmp_path / 'test.sqlite3'))
    with TestClient(app) as c:
        yield c

PAYLOAD = {
    'description': 'Streetlight not working near the main road for three days.',
    'category_id': 'C003',
    'broad_location': 'Bhokar',
    'request_id': 'req-11111111-1111-1111-1111-111111111111',
    'request_secret': 'secret-11111111-1111-1111-1111-111111111111',
}


def test_draft_idempotent_replay_returns_same_draft_and_rotated_token(client):
    r1 = client.post('/api/grievances', json=PAYLOAD)
    assert r1.status_code == 201
    d1 = r1.json()
    r2 = client.post('/api/grievances', json=PAYLOAD)
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2['grievance_id'] == d1['grievance_id']
    assert d2['status'] == 'DRAFT'
    assert d2['citizen_token'] != d1['citizen_token']
    # Rotated token should work; old token should not.
    ok = client.get(f"/api/grievances/{d1['grievance_id']}", headers={'X-Citizen-Token': d2['citizen_token']})
    assert ok.status_code == 200
    old = client.get(f"/api/grievances/{d1['grievance_id']}", headers={'X-Citizen-Token': d1['citizen_token']})
    assert old.status_code == 403


def test_draft_idempotency_conflicts_on_different_payload(client):
    r1 = client.post('/api/grievances', json=PAYLOAD)
    assert r1.status_code == 201
    bad = dict(PAYLOAD)
    bad['broad_location'] = 'Nanded'
    r2 = client.post('/api/grievances', json=bad)
    assert r2.status_code == 409


def test_draft_idempotency_conflicts_after_confirm(client):
    r1 = client.post('/api/grievances', json=PAYLOAD)
    assert r1.status_code == 201
    d1 = r1.json()
    c = client.post(f"/api/grievances/{d1['grievance_id']}/confirm", json={'citizen_token': d1['citizen_token']})
    assert c.status_code == 200
    r2 = client.post('/api/grievances', json=PAYLOAD)
    assert r2.status_code == 409


def test_draft_without_request_id_preserves_distinct_submissions(client):
    p = {k: v for k, v in PAYLOAD.items() if k != 'request_id'}
    r1 = client.post('/api/grievances', json=p)
    r2 = client.post('/api/grievances', json=p)
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()['grievance_id'] != r2.json()['grievance_id']


def test_draft_replay_requires_secret_not_just_request_id(client):
    r1 = client.post('/api/grievances', json=PAYLOAD)
    assert r1.status_code == 201
    no_secret = {k: v for k, v in PAYLOAD.items() if k != 'request_secret'}
    r2 = client.post('/api/grievances', json=no_secret)
    assert r2.status_code in (403, 409)
    assert r2.json().get('detail')
    wrong_secret = dict(PAYLOAD)
    wrong_secret['request_secret'] = 'wrong-secret-11111111-111111111111'
    r3 = client.post('/api/grievances', json=wrong_secret)
    assert r3.status_code == 403
