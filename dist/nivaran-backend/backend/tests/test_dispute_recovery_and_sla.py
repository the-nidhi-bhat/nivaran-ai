from datetime import datetime, timedelta, timezone
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.db import connect
from backend.tests.auth_support import attach_test_case_scope, create_test_staff


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('HF_HUB_OFFLINE', '1')
    app = create_app(str(tmp_path / 'test.sqlite3'))
    with TestClient(app) as c:
        c.admin_headers = create_test_staff(c)
        yield c


def _latest_work_order(client, gid):
    orders = [o for o in client.get('/api/officer/queue', headers=client.admin_headers).json()['work_orders'] if o['grievance_id'] == gid]
    assert orders, 'expected a work order'
    return orders[0]


def _create_confirmed(client):
    g = client.post('/api/grievances', json={
        'description': 'Streetlight not working near the main road for three days.',
        'category_id': 'C003',
        'broad_location': 'Bhokar',
    }).json()
    gid = g['grievance_id']
    attach_test_case_scope(client, gid)
    token = g['citizen_token']
    confirmed = client.post(f'/api/grievances/{gid}/confirm', json={'citizen_token': token})
    assert confirmed.status_code == 200, confirmed.text
    if confirmed.json()['status'] != 'ASSIGNED':
        approved = client.post(
            f'/api/officer/grievances/{gid}/review',
            headers=client.admin_headers,
            json={'decision': 'approve', 'reviewer': 'Test Officer', 'reason': 'Routine review approval'},
        )
        assert approved.status_code == 200, approved.text
    return gid, token, _latest_work_order(client, gid)


def _complete(client, order_id, note='Repair completed and verified on site by officer.'):
    r = client.post(
        f'/api/officer/work-orders/{order_id}/complete',
        headers=client.admin_headers,
        json={'completion_note': note},
    )
    assert r.status_code == 200, r.text
    return r.json()


def test_officer_corrective_work_order_after_cleared_dispute(client):
    gid, token, original = _create_confirmed(client)

    completed = _complete(client, original['work_order_id'])
    assert completed['grievance_status'] == 'AWAITING_CITIZEN'

    dispute = client.post(f'/api/grievances/{gid}/feedback', json={
        'citizen_token': token,
        'fixed': False,
        'note': 'Still dark; the repair did not fix the streetlight.',
    })
    assert dispute.status_code == 200, dispute.text
    assert dispute.json()['status'] == 'REOPENED'

    # The open-dispute guard must block completion of the already-completed order.
    blocked = client.post(
        f'/api/officer/work-orders/{original["work_order_id"]}/complete',
        headers=client.admin_headers,
        json={'completion_note': 'Attempt while dispute is open.'},
    )
    assert blocked.status_code == 409, blocked.text

    cleared = client.post('/api/agent/run', headers=client.admin_headers, json={
        'action': 'clear_dispute',
        'payload': {'grievance_id': gid},
    })
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()['status_preserved'] is True

    approved = client.post(f'/api/officer/grievances/{gid}/review', headers=client.admin_headers, json={
        'decision': 'approve',
        'reviewer': 'Test Officer',
        'reason': 'Dispute cleared; assign corrective work.',
    })
    assert approved.status_code == 200, approved.text
    data = approved.json()
    assert data['status'] == 'ASSIGNED'
    assert data['corrective_work_order'] is True
    assert data['work_order_id'] != original['work_order_id']

    # Prior evidence remains intact; the corrective order is separate.
    orders = [o for o in client.get('/api/officer/queue', headers=client.admin_headers).json()['work_orders'] if o['grievance_id'] == gid]
    old = next(o for o in orders if o['work_order_id'] == original['work_order_id'])
    assert old['state'] == 'COMPLETED'
    assert old['completion_note'] == 'Repair completed and verified on site by officer.'
    corrective = next(o for o in orders if o['work_order_id'] == data['work_order_id'])
    assert corrective['state'] == 'ASSIGNED'

    corrected = _complete(client, data['work_order_id'], 'Corrective repair replaced the faulty lamp and tested it.')
    assert corrected['grievance_status'] == 'AWAITING_CITIZEN'

    renewed = client.post(f'/api/grievances/{gid}/feedback', json={
        'citizen_token': token,
        'fixed': True,
        'note': 'Verified fixed after the corrective repair.',
    })
    assert renewed.status_code == 200, renewed.text
    assert renewed.json()['status'] == 'CLOSED'
    assert renewed.json()['auto_closed'] is True

    audit = client.get(f'/api/grievances/{gid}', headers={'X-Citizen-Token': token}).json()['audit']
    actions = [a['action'] for a in audit]
    assert actions.count('WORK_COMPLETED') == 2
    assert 'CORRECTIVE_WORK_ORDER' in actions
    assert 'CLEAR_DISPUTE' in actions


def test_agent_approve_review_creates_corrective_work_order(client):
    gid, token, original = _create_confirmed(client)
    _complete(client, original['work_order_id'])
    dispute = client.post(f'/api/grievances/{gid}/feedback', json={
        'citizen_token': token,
        'fixed': False,
        'note': 'The problem came back after the repair.',
    })
    assert dispute.status_code == 200, dispute.text
    cleared = client.post('/api/agent/run', headers=client.admin_headers, json={
        'action': 'clear_dispute',
        'payload': {'grievance_id': gid},
    })
    assert cleared.status_code == 200, cleared.text

    approved = client.post('/api/agent/run', headers=client.admin_headers, json={
        'action': 'approve_review',
        'payload': {'grievance_id': gid, 'reviewer': 'Agent Test Officer', 'reason': 'Corrective reassignment'},
    })
    assert approved.status_code == 200, approved.text
    data = approved.json()
    assert data['status'] == 'ASSIGNED'
    assert data['corrective_work_order'] is True
    assert data['work_order_id'] != original['work_order_id']

    completed = _complete(client, data['work_order_id'], 'Corrective work verified after agent reassignment.')
    assert completed['grievance_status'] == 'AWAITING_CITIZEN'


def test_sla_scan_persists_pre_breach_escalation_idempotently(client, tmp_path, monkeypatch):
    import json

    trace_dir = tmp_path / 'traces'
    monkeypatch.setenv('NIVARAN_TRACE_DIR', str(trace_dir))
    gid, _token, _order = _create_confirmed(client)
    first = client.post('/api/officer/sla/scan?simulate_days_ahead=3', headers=client.admin_headers)
    assert first.status_code == 200, first.text
    body = first.json()
    assert body['persisted_count'] == 1
    assert body['duplicate_count'] == 0
    assert body['model_trained'] is False
    alert = body['alerts'][0]
    assert alert['grievance_id'] == gid
    assert alert['severity'] == 'OVERDUE'
    assert alert['persisted'] is True
    assert alert['notification_id']
    assert alert['risk_score'] >= 50
    assert alert['risk_level'] in {'HIGH', 'MODERATE', 'LOW'}
    assert alert['uncertainty']

    second = client.post('/api/officer/sla/scan?simulate_days_ahead=3', headers=client.admin_headers)
    assert second.status_code == 200, second.text
    again = second.json()
    assert again['persisted_count'] == 0
    assert again['duplicate_count'] == 1
    assert again['alerts'][0]['persisted'] is False
    assert again['alerts'][0]['notification_id'] == alert['notification_id']

    notifications = client.get('/api/notifications?channel=sla_rescue', headers=client.admin_headers).json()['notifications']
    matching = [n for n in notifications if n['grievance_id'] == gid]
    assert len(matching) == 1
    assert matching[0]['event_key'].startswith(f'sla:{gid}:')
    assert matching[0]['state'] == 'PENDING'

    audit = client.get('/api/officer/audit', headers=client.admin_headers).json()
    assert len([a for a in audit if a['grievance_id'] == gid and a['action'] == 'SLA_ESCALATION']) == 1
    records = [
        json.loads(line)
        for line in (trace_dir / 'nivaran_trace.jsonl').read_text(encoding='utf-8').splitlines()
    ]
    scans = [record for record in records if record['event'] == 'sla_scan']
    assert len(scans) == 2
    assert all(record['alert_count'] == 1 for record in scans)
    assert all('grievance_id' not in record for record in scans)


def test_sla_insights_are_read_only_and_include_operational_risk_context(client, monkeypatch, tmp_path):
    import json
    import app.insights as insights

    trace_dir = tmp_path / 'traces'
    monkeypatch.setenv('NIVARAN_TRACE_DIR', str(trace_dir))
    monkeypatch.setattr(
        insights,
        '_semantic_pair_scores',
        lambda _texts: ({}, {'available': False, 'reason': 'ModelUnavailable'}),
    )
    scope = {
        'region_code': 'TEST-REGION',
        'district_code': 'TEST-DISTRICT',
        'subdistrict_code': 'TEST-SUBDISTRICT',
        'locality_code': 'TEST-LOCALITY',
    }
    first_gid, _token, first_order = _create_confirmed(client)
    second_gid, _token, _second_order = _create_confirmed(client)
    attach_test_case_scope(client, first_gid, scope=scope)
    attach_test_case_scope(client, second_gid, scope=scope)
    due = (datetime.now(timezone.utc) + timedelta(hours=6)).isoformat()
    with connect(client.app.state.db_path) as con:
        con.execute('UPDATE grievances SET due_at=? WHERE grievance_id=?', (due, first_gid))
        admin_id = con.execute(
            "SELECT user_id FROM users WHERE role='regional_admin' ORDER BY user_id LIMIT 1"
        ).fetchone()['user_id']
        current_department = first_order['department_id']
        other_department = con.execute(
            'SELECT department_id FROM departments WHERE department_id!=? ORDER BY department_id LIMIT 1',
            (current_department,),
        ).fetchone()['department_id']
        for previous, current in (
            (current_department, other_department),
            (other_department, current_department),
        ):
            con.execute(
                """INSERT INTO work_order_assignment_history(
                    assignment_id, work_order_id, grievance_id,
                    previous_assignee_user_id, assignee_user_id,
                    previous_department_id, department_id,
                    changed_by_user_id, reason, created_at
                ) VALUES (?, ?, ?, NULL, NULL, ?, ?, ?, ?, ?)""",
                (
                    uuid.uuid4().hex,
                    first_order['work_order_id'],
                    first_gid,
                    previous,
                    current,
                    admin_id,
                    'Synthetic transfer-loop test fixture.',
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        before_notifications = con.execute(
            "SELECT COUNT(*) FROM notifications WHERE channel='sla_rescue'"
        ).fetchone()[0]
        before_escalations = con.execute(
            "SELECT COUNT(*) FROM audit_events WHERE action='SLA_ESCALATION'"
        ).fetchone()[0]

    response = client.get('/api/officer/insights', headers=client.admin_headers)
    assert response.status_code == 200, response.text
    alert = next(
        item for item in response.json()['sla_alerts']
        if item['grievance_id'] == first_gid
    )
    assert alert['severity'] == 'DUE_SOON'
    assert 'DEPARTMENT_TRANSFER_LOOP' in alert['risk_reasons']
    assert 'REPEATED_LOCALITY_CATEGORY_REPORTS' in alert['risk_reasons']
    assert alert['operational_context']['department_workload'] == 2
    assert alert['operational_context']['recurrence_count'] == 1
    assert alert['operational_context']['department_transfer_loop_count'] == 1
    assert alert['uncertainty'][0] == 'HEURISTIC_NOT_CALIBRATED'
    with connect(client.app.state.db_path) as con:
        assert con.execute(
            "SELECT COUNT(*) FROM notifications WHERE channel='sla_rescue'"
        ).fetchone()[0] == before_notifications
        assert con.execute(
            "SELECT COUNT(*) FROM audit_events WHERE action='SLA_ESCALATION'"
        ).fetchone()[0] == before_escalations
        assert con.execute(
            'SELECT status FROM grievances WHERE grievance_id=?', (first_gid,)
        ).fetchone()['status'] == 'ASSIGNED'
    records = [
        json.loads(line)
        for line in (trace_dir / 'nivaran_trace.jsonl').read_text(encoding='utf-8').splitlines()
    ]
    incident = next(record for record in records if record['event'] == 'incident_analysis')
    insights_trace = next(record for record in records if record['event'] == 'sla_insights')
    assert incident['fallback_used'] is True
    assert insights_trace['scan_count'] == 2
    assert 'grievance_id' not in incident
    assert 'grievance_id' not in insights_trace


def test_sla_scan_requires_admin(client):
    r = client.post('/api/officer/sla/scan')
    assert r.status_code == 401


def test_health_reports_truthful_runtime_state(client):
    r = client.get('/health')
    assert r.status_code == 200
    data = r.json()
    assert data['ok'] is True
    assert data['phase'] == 'FUNCTIONAL_BASELINE'
    assert data['mock_only'] is True
    assert data['dataset_scope'] == 'SYNTHETIC_NANDED_DISTRICT'
    assert data['sla_model_trained'] is False
    assert data['db_schema_version'] == 6
    assert 'capabilities' in data
    caps = data['capabilities']
    for name in ('langgraph', 'semantic_rag', 'voice_asr', 'trust_trail', 'external_observability', 'sla'):
        assert name in caps
    assert caps['sla']['model_trained'] is False
    assert caps['sla']['mode'] == 'deterministic_historical_baseline'
    assert isinstance(data['langgraph_connected'], bool)
    assert isinstance(data['semantic_rag_connected'], bool)
    assert isinstance(data['voice_asr_connected'], bool)
    assert data['langgraph_connected'] == caps['langgraph']['dependency_available']
    assert data['semantic_rag_connected'] == caps['semantic_rag']['dependency_available']
    assert data['voice_asr_connected'] == caps['voice_asr']['dependency_available']
    # Never disclose credentials through health.
    assert 'test-key-not-for-production' not in str(data)
    assert 'LANGFUSE_SECRET_KEY' not in str(data)


def test_sla_alert_uses_real_due_date_and_baseline_evidence(client):
    gid, _token, _order = _create_confirmed(client)
    tracking = client.get(f'/api/grievances/{gid}', headers={'X-Citizen-Token': _token}).json()
    due = datetime.fromisoformat(tracking['due_at'])
    assert due > datetime.now(timezone.utc)
    scan = client.post('/api/officer/sla/scan?simulate_days_ahead=3', headers=client.admin_headers).json()
    alert = next(a for a in scan['alerts'] if a['grievance_id'] == gid)
    assert alert['hours_remaining'] < 24
    assert alert['historical_baseline']['model_trained'] is False
    assert alert['analysis_mode'] == 'DETERMINISTIC_BASELINE_NOT_PREDICTIVE_AI'


def test_officer_can_approve_incident_and_split_member(client):
    gid1, token1, _ = _create_confirmed(client)
    gid2, token2, _ = _create_confirmed(client)
    approved = client.post('/api/incident-groups/approve', headers=client.admin_headers, json={
        'category_id': 'C003',
        'broad_location': 'Bhokar',
        'grievance_ids': [gid1, gid2],
        'rationale': 'Two streetlight failures reported in the same locality within the review window.',
        'incident_id': 'INC-TEST-APPROVAL',
    })
    assert approved.status_code == 201, approved.text
    data = approved.json()
    assert data['incident_id'] == 'INC-TEST-APPROVAL'
    assert data['merged'] is False
    assert data['individual_identities_preserved'] is True
    assert {m['grievance_id'] for m in data['members']} == {gid1, gid2}

    group = client.get('/api/incident-groups/INC-TEST-APPROVAL', headers=client.admin_headers)
    assert group.status_code == 200, group.text
    assert {m['grievance_id'] for m in group.json()['members']} == {gid1, gid2}

    split = client.delete(f'/api/incident-members/INC-TEST-APPROVAL/{gid1}', headers=client.admin_headers)
    assert split.status_code == 200, split.text
    assert split.json()['removed'] is True
    assert split.json()['members_remaining'] == 1
    assert split.json()['grievance_preserved'] is True

    # The individual grievance remains fully available and unchanged.
    assert client.get(f'/api/grievances/{gid1}', headers={'X-Citizen-Token': token1}).status_code == 200
    assert client.get(f'/api/grievances/{gid2}', headers={'X-Citizen-Token': token2}).status_code == 200

    again = client.delete(f'/api/incident-members/INC-TEST-APPROVAL/{gid1}', headers=client.admin_headers)
    assert again.status_code == 404

    audit = client.get(f'/api/grievances/{gid1}', headers={'X-Citizen-Token': token1}).json()['audit']
    assert any(a['action'] == 'INCIDENT_MEMBER_ADDED' for a in audit)
    assert any(a['action'] == 'INCIDENT_MEMBER_SPLIT' for a in audit)


def test_incident_approval_rejects_protected_and_cross_location_members(client):
    routine1, _t1, _ = _create_confirmed(client)
    routine2, _t2, _ = _create_confirmed(client)
    cross = client.post('/api/incident-groups/approve', headers=client.admin_headers, json={
        'category_id': 'C003',
        'broad_location': 'Bhokar',
        'grievance_ids': [routine1],
        'rationale': 'Too few members for a group.',
    })
    assert cross.status_code == 422

    protected = client.post('/api/grievances', json={
        'description': 'Sensitive harassment complaint with private details.',
        'category_id': 'C017',
        'broad_location': 'Bhokar',
    }).json()
    attach_test_case_scope(client, protected['grievance_id'])
    client.post(f"/api/grievances/{protected['grievance_id']}/confirm", json={'citizen_token': protected['citizen_token']})
    rejected = client.post('/api/incident-groups/approve', headers=client.admin_headers, json={
        'category_id': 'C003',
        'broad_location': 'Bhokar',
        'grievance_ids': [routine1, protected['grievance_id']],
        'rationale': 'Attempt to include a protected case.',
    })
    assert rejected.status_code == 403

    # A different broad location must not be grouped with the candidate.
    other = client.post('/api/grievances', json={
        'description': 'Streetlight not working near the market for two days.',
        'category_id': 'C003',
        'broad_location': 'Hadgaon',
    }).json()
    attach_test_case_scope(client, other['grievance_id'])
    client.post(f"/api/grievances/{other['grievance_id']}/confirm", json={'citizen_token': other['citizen_token']})
    mismatch = client.post('/api/incident-groups/approve', headers=client.admin_headers, json={
        'category_id': 'C003',
        'broad_location': 'Bhokar',
        'grievance_ids': [routine1, other['grievance_id']],
        'rationale': 'Attempt to group across localities.',
    })
    assert mismatch.status_code == 422

