import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root))
sys.path.insert(0, str(root / 'backend'))
out = root / 'test-results' / ('officer-v4-' + secrets.token_hex(4))
out.mkdir(parents=True)
geography = out / 'geography.sqlite3'
os.environ.update(NIVARAN_CORS_ORIGINS='http://127.0.0.1:3000,http://127.0.0.1:3100',
                  NATIONAL_DB_PATH=str(geography), NIVARAN_DB_PATH=str(out / 'demo.sqlite3'),
                  NIVARAN_RESOLUTION_EVIDENCE='{"C017":["text"]}', NIVARAN_LLM_PROVIDER='none', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
                  NIVARAN_AUTH_BOOTSTRAP_TOKEN=secrets.token_urlsafe(40))

from backend.tests.test_auth import _create_geography_snapshot
from fastapi.testclient import TestClient
from app.main import app
from app.db import connect
import uvicorn

_create_geography_snapshot(geography)
with sqlite3.connect(geography) as con:
    # Keep the Nanded region on page two of the alphabetical pagination exercise.
    con.execute("UPDATE regions SET name_en='Alternate demo region' WHERE official_code='R002'")
    for table, name in [('regions', 'Maharashtra'), ('districts', 'Nanded'), ('subdistricts', 'Nanded Taluka'), ('localities', 'Nanded Town')]:
        con.execute(f'UPDATE {table} SET name_en=? WHERE geo_id=(SELECT min(geo_id) FROM {table})', (name,))
password = secrets.token_urlsafe(32)
staff = {'username': 'officer-v4-qa', 'email': 'officer-v4-qa@example.test', 'password': password,
         'display_name': 'Demo Water Supply Officer', 'authorized_district_code': 'D001',
         'role': 'officer', 'department_assignment': 'D002'}
citizen = {'username': 'citizen-v4-qa', 'email': 'citizen-v4-qa@example.test', 'password': password}

def auth(response):
    return {'Authorization': 'Bearer ' + response.json()['access_token']}

def require(response, expected):
    assert response.status_code == expected, (response.request.url.path, response.status_code)
    return response

# Optional disposable UI fixture only. Production policy and ordinary suite data are unchanged.
expanded = '--expanded-controls' in sys.argv
with TestClient(app) as client:
    admin = require(client.post('/api/auth/bootstrap-admin', json={
        **({'delegated_roles': ['officer', 'auditor', 'regional_admin']} if expanded else {}),
        'username': 'admin-v4-qa', 'email': 'admin-v4-qa@example.test', 'password': password,
        'authorized_district_code': 'D001',
    }, headers={'X-Auth-Bootstrap-Token': os.environ['NIVARAN_AUTH_BOOTSTRAP_TOKEN']}), 201)
    require(client.post('/api/auth/staff', json=staff, headers=auth(admin)), 201)
    officer = require(client.post('/api/auth/login', json={'identifier': staff['username'], 'password': password}), 200)
    citizen_login = require(client.post('/api/auth/register', json=citizen), 201)
    ids = []
    for i, locality in enumerate(['Workshop Road','Market Extension','Station Approach','River Road','East Service Lane','Canal Road',
                                  'Industrial Layout','Depot Approach','Temple Road','School Lane','College Road','Municipal Market','West Junction']):
        location = {'district_code': 'D001', 'subdistrict_code': 'S001', 'locality_code': 'L001'}
        if expanded:
            location = {'district_code': 'D001'}
        if i == 11:
            location = {'district_code': 'D002', 'subdistrict_code': 'S002', 'locality_code': 'L002'}
        draft = require(client.post('/api/grievances', headers=auth(citizen_login), json={
            'description': f'Synthetic visual test: a damaged water pipeline is leaking near {locality}.',
            'category_id': 'C003', 'broad_location': locality, **location,
        }), 201).json()
        gid = draft['grievance_id']
        require(client.post(f'/api/grievances/{gid}/confirm', headers=auth(citizen_login),
                           json={'citizen_token': draft['citizen_token']}), 200)
        ids.append(gid)
    with connect(app.state.db_path) as con:
        order = con.execute('SELECT work_order_id FROM work_orders WHERE grievance_id=?', (ids[-1],)).fetchone()['work_order_id']
    require(client.post(f'/api/officer/work-orders/{order}/claim', headers=auth(officer)), 200)
    require(client.post(f'/api/officer/work-orders/{order}/evidence', headers=auth(officer),
                        json={'idempotency_key': 'visual-check-evidence', 'evidence_type': 'text', 'caption': 'Synthetic site inspection recorded for the leaking valve.'}), 201)
    with connect(app.state.db_path) as con:
        con.execute("UPDATE grievances SET due_at='2020-01-01T00:00:00+00:00' WHERE grievance_id=?", (ids[-1],))
    for index, feedback in [(8, None), (9, {'fixed': True}), (10, {'fixed': False})]:
        with connect(app.state.db_path) as con:
            order_id = con.execute('SELECT work_order_id FROM work_orders WHERE grievance_id=?', (ids[index],)).fetchone()['work_order_id']
        require(client.post(f'/api/officer/work-orders/{order_id}/complete', headers=auth(officer),
                            json={'completion_note': 'Synthetic completion assertion for the officer interface checks.'}), 200)
        if feedback is not None:
            require(client.post(f'/api/grievances/{ids[index]}/feedback', headers=auth(citizen_login), json=feedback), 200)
    queue = require(client.get('/api/officer/queue', headers=auth(officer)), 200).json()
    assert queue['pagination']['total'] == 12
    assert all(item['grievance_id'] != ids[11] for item in queue['cases'])
    reviewer = require(client.post('/api/auth/staff', headers=auth(admin), json={
        **staff, 'username': 'protected-v4-qa', 'email': 'protected-v4-qa@example.test',
        'display_name': 'Demo Protected Reviewer', 'department_assignment': 'D017',
    }), 201).json()['user']
    require(client.post(f"/api/auth/staff/{reviewer['user_id']}/review-delegations", headers=auth(admin), json={
        'district_code': 'D001', 'reason': 'Synthetic test delegation for protected case review.',
    }), 201)
    protected = require(client.post('/api/grievances', headers=auth(citizen_login), json={
        'description': 'Synthetic confidential complaint. Private marker: only-owner@example.test.',
        'category_id': 'C017', 'broad_location': 'Protected synthetic locality',
        'district_code': 'D001', 'subdistrict_code': 'S001', 'locality_code': 'L001',
    }), 201).json()
    protected_id = protected['grievance_id']
    require(client.post(f'/api/grievances/{protected_id}/confirm', headers=auth(citizen_login),
                       json={'citizen_token': protected['citizen_token']}), 200)
    require(client.get(f'/api/officer/grievances/{protected_id}/workbench', headers=auth(officer)), 403)
    if expanded:
        for role in ('regional_admin', 'auditor'):
            username = 'fixture-' + role.replace('_', '-')
            require(client.post('/api/auth/staff', headers=auth(admin), json={
                **({'authorized_subdistrict_code': 'S001'} if role == 'regional_admin' else {}),
                'username': username, 'email': username+'@example.test', 'role': role,
                'password': password, 'authorized_district_code': 'D001',
            }), 201)
        for i in range(23):
            location = 'Sample Square' if i < 2 else f'Sample Street {i}'
            report = require(client.post('/api/grievances', headers=auth(citizen_login), json={
                'description': ('A burst drinking water pipe is flooding the bus stop outside the public library.'
                                if i < 2 else f'Synthetic water supply interruption in street number {i}.'),
                'category_id': 'C003', 'broad_location': location, 'district_code': 'D001',
                **({'subdistrict_code': 'S001', 'locality_code': 'L001'} if i < 2 else {}),
            }), 201).json()
            key = report['grievance_id']
            require(client.post(f'/api/grievances/{key}/confirm', headers=auth(citizen_login),
                                json={'citizen_token': report['citizen_token']}), 200)
            with connect(app.state.db_path) as con:
                con.execute("UPDATE grievances SET due_at='2020-01-01T00:00:00+00:00' WHERE grievance_id=?", (key,))
    else:
        print('Seeded 12 authorized cases and one out-of-scope case.', flush=True)
    (out / 'browser-input.json').write_text(json.dumps({'officer': staff['username'], 'citizen': citizen['username'], 'password': password,
                                                        'evidenceCase': ids[-1], 'outsideCase': ids[11], 'disputedCase': ids[10],
                                                        'closedCase': ids[9], 'protectedCase': protected_id,
                                                        'protectedOfficer': reviewer['username'], 'admin': 'admin-v4-qa'}), encoding='utf-8')
print(f'Browser fixture input: {out / "browser-input.json"}', flush=True)
uvicorn.run(app, host='127.0.0.1', port=8124, log_level='warning')
