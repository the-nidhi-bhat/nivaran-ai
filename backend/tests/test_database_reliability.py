"""Database reliability tests: transactions, backup, restore.

All tests use temporary SQLite databases. No production database files are touched.
"""
import pytest
import sqlite3
import os
from pathlib import Path
from fastapi.testclient import TestClient

from app.db import (
    connect,
    init_db,
    atomic_transaction,
    backup_database,
    restore_database,
    validate_backup,
    SCHEMA_VERSION_CURRENT,
)
from app.main import create_app
from backend.tests.auth_support import attach_test_case_scope, create_test_staff


def _make_db(tmp_path: Path) -> str:
    path = str(tmp_path / 'test.db')
    init_db(path)
    return path


# ---------------------------------------------------------------------------
# Transaction commit/rollback tests
# ---------------------------------------------------------------------------

def test_atomic_transaction_commits_on_success(tmp_path):
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        with atomic_transaction(con):
            con.execute(
                "INSERT INTO grievances (grievance_id, token_sha256, description_private, "
                "description_redacted, category_id, category_source, broad_location, "
                "status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ('G-TX-COMMIT', 'hash', 'private', 'redacted', 'C028',
                 'CITIZEN_SELECTED', 'Nowhere', 'DRAFT', '2026-01-01T00:00:00Z')
            )
        row = con.execute(
            "SELECT grievance_id FROM grievances WHERE grievance_id = 'G-TX-COMMIT'"
        ).fetchone()
        assert row is not None


def test_atomic_transaction_rolls_back_on_exception(tmp_path):
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        try:
            with atomic_transaction(con):
                con.execute(
                    "INSERT INTO grievances (grievance_id, token_sha256, description_private, "
                    "description_redacted, category_id, category_source, broad_location, "
                    "status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    ('G-TX-ROLLBACK', 'hash', 'private', 'redacted', 'C028',
                     'CITIZEN_SELECTED', 'Nowhere', 'DRAFT', '2026-01-01T00:00:00Z')
                )
                raise RuntimeError('simulated failure')
        except RuntimeError:
            pass
        row = con.execute(
            "SELECT grievance_id FROM grievances WHERE grievance_id = 'G-TX-ROLLBACK'"
        ).fetchone()
        assert row is None


def test_atomic_transaction_rolls_back_on_http_exception(tmp_path):
    path = _make_db(tmp_path)
    from fastapi import HTTPException
    with connect(path, isolation_level=None) as con:
        try:
            with atomic_transaction(con):
                con.execute(
                    "INSERT INTO grievances (grievance_id, token_sha256, description_private, "
                    "description_redacted, category_id, category_source, broad_location, "
                    "status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    ('G-TX-HTTP', 'hash', 'private', 'redacted', 'C028',
                     'CITIZEN_SELECTED', 'Nowhere', 'DRAFT', '2026-01-01T00:00:00Z')
                )
                raise HTTPException(409, 'conflict')
        except HTTPException:
            pass
        row = con.execute(
            "SELECT grievance_id FROM grievances WHERE grievance_id = 'G-TX-HTTP'"
        ).fetchone()
        assert row is None


# ---------------------------------------------------------------------------
# API workflow transaction tests
# ---------------------------------------------------------------------------

def test_draft_creation_atomic_via_api(tmp_path, monkeypatch):
    path = _make_db(tmp_path)
    app = create_app(path)
    with TestClient(app) as client:
        r = client.post('/api/grievances', json={
            'description': 'The water supply pipe has been leaking for several days.',
            'category_id': 'C028',
            'broad_location': 'Bhokar'
        })
        assert r.status_code == 201
        data = r.json()
        gid = data['grievance_id']
        token = data['citizen_token']

        # Verify the draft and its audit event both exist
        with connect(path, isolation_level=None) as con:
            row = con.execute(
                'SELECT grievance_id, status FROM grievances WHERE grievance_id=?', (gid,)
            ).fetchone()
            assert row is not None
            assert row['status'] == 'DRAFT'
            audit = con.execute(
                'SELECT count(*) FROM audit_events WHERE grievance_id=?', (gid,)
            ).fetchone()[0]
            assert audit >= 1


def test_confirm_then_feedback_workflow_atomic(tmp_path, monkeypatch):
    path = _make_db(tmp_path)
    app = create_app(path)
    with TestClient(app) as client:
        admin_headers = create_test_staff(client)
        r = client.post('/api/grievances', json={
            'description': 'The water supply pipe has been leaking for several days.',
            'category_id': 'C028',
            'broad_location': 'Bhokar'
        })
        assert r.status_code == 201
        gid = r.json()['grievance_id']
        token = r.json()['citizen_token']
        attach_test_case_scope(client, gid)

        # Confirm
        r = client.post(f'/api/grievances/{gid}/confirm', json={'citizen_token': token})
        assert r.status_code == 200
        assert r.json()['status'] == 'ASSIGNED'

        # Get work order id
        with connect(path, isolation_level=None) as con:
            wo = con.execute(
                'SELECT work_order_id FROM work_orders WHERE grievance_id=?', (gid,)
            ).fetchone()
            assert wo is not None
            wo_id = wo['work_order_id']

        # Officer completes work order
        r = client.post(
            f'/api/officer/work-orders/{wo_id}/complete',
            json={'completion_note': 'Verified repair in the demo backend.'},
            headers=admin_headers
        )
        assert r.status_code == 200
        assert r.json()['status'] == 'COMPLETED'

        # Citizen confirms fixed
        r = client.post(f'/api/grievances/{gid}/feedback', json={
            'citizen_token': token,
            'fixed': True,
            'note': 'Water is restored.'
        })
        assert r.status_code == 200
        assert r.json()['status'] == 'CLOSED'
        assert r.json()['policy_rule'] == 'PROOFLOCK_PASSED'

        # Verify audit trail exists
        with connect(path, isolation_level=None) as con:
            audit = con.execute(
                "SELECT action FROM audit_events WHERE grievance_id=? ORDER BY created_at",
                (gid,)
            ).fetchall()
            actions = [row['action'] for row in audit]
            assert 'DRAFT_CREATED' in actions
            assert 'WORK_COMPLETED' in actions
            assert 'AUTO_CLOSE' in actions


# ---------------------------------------------------------------------------
# Backup tests
# ---------------------------------------------------------------------------

def test_backup_creates_valid_copy(tmp_path):
    src = _make_db(tmp_path)
    dst = str(tmp_path / 'backup.sqlite3')
    backup_database(src, dst)

    # Verify backup exists and is valid
    assert Path(dst).exists()
    assert validate_backup(dst)

    # Verify backup contains the same data
    with connect(src, isolation_level=None) as src_con:
        src_count = src_con.execute(
            'SELECT count(*) FROM grievances'
        ).fetchone()[0]
    with connect(dst, isolation_level=None) as dst_con:
        dst_count = dst_con.execute(
            'SELECT count(*) FROM grievances'
        ).fetchone()[0]
    assert src_count == dst_count


def test_backup_validates_integrity(tmp_path):
    src = _make_db(tmp_path)
    dst = str(tmp_path / 'backup.sqlite3')
    backup_database(src, dst)
    assert validate_backup(dst) is True


def test_backup_with_wal_mode(tmp_path):
    src = str(tmp_path / 'wal.db')
    # Create a database with WAL mode
    init_db(src)
    with connect(src, isolation_level=None) as con:
        con.execute('PRAGMA journal_mode=WAL')
        con.execute(
            "INSERT INTO grievances (grievance_id, token_sha256, description_private, "
            "description_redacted, category_id, category_source, broad_location, "
            "status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ('G-WAL', 'hash', 'private', 'redacted', 'C028',
             'CITIZEN_SELECTED', 'Nowhere', 'DRAFT', '2026-01-01T00:00:00Z')
        )
    dst = str(tmp_path / 'wal_backup.sqlite3')
    backup_database(src, dst)
    assert Path(dst).exists()
    assert validate_backup(dst)


# ---------------------------------------------------------------------------
# Restore tests
# ---------------------------------------------------------------------------

def test_restore_from_valid_backup(tmp_path):
    src = _make_db(tmp_path)
    # Insert some data
    with connect(src, isolation_level=None) as con:
        con.execute(
            "INSERT INTO grievances (grievance_id, token_sha256, description_private, "
            "description_redacted, category_id, category_source, broad_location, "
            "status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ('G-RESTORE', 'hash', 'private', 'redacted', 'C028',
             'CITIZEN_SELECTED', 'Bhokar', 'DRAFT', '2026-01-01T00:00:00Z')
        )
    backup = str(tmp_path / 'backup.sqlite3')
    backup_database(src, backup)

    # Restore to a new location
    dst = str(tmp_path / 'restored.sqlite3')
    restore_database(backup, dst)

    # Verify restored data
    with connect(dst, isolation_level=None) as con:
        row = con.execute(
            "SELECT grievance_id, status FROM grievances WHERE grievance_id='G-RESTORE'"
        ).fetchone()
        assert row is not None
        assert row['status'] == 'DRAFT'


def test_restore_rejects_corrupt_backup(tmp_path):
    src = _make_db(tmp_path)
    dst = str(tmp_path / 'corrupt.sqlite3')
    # Create a corrupt file
    Path(dst).write_text('this is not a valid sqlite database')

    dst2 = str(tmp_path / 'restored.sqlite3')
    with pytest.raises(ValueError, match='integrity check failed'):
        restore_database(dst, dst2)

    # Destination should not have been overwritten
    assert not Path(dst2).exists()


def test_restore_rejects_missing_backup(tmp_path):
    dst = str(tmp_path / 'restored.sqlite3')
    with pytest.raises(ValueError, match='not found'):
        restore_database(str(tmp_path / 'nonexistent.sqlite3'), dst)


# ---------------------------------------------------------------------------
# API behavior unchanged tests
# ---------------------------------------------------------------------------

def test_api_responses_unchanged(tmp_path):
    path = _make_db(tmp_path)
    app = create_app(path)
    with TestClient(app) as client:
        # Health
        r = client.get('/health')
        assert r.status_code == 200
        assert r.json()['ok'] is True

        # Categories
        r = client.get('/api/categories')
        assert r.status_code == 200
        assert len(r.json()) == 30

        # Departments
        r = client.get('/api/departments')
        assert r.status_code == 200
        assert len(r.json()) == 20

        # Draft
        r = client.post('/api/grievances', json={
            'description': 'The water supply pipe has been leaking for several days.',
            'category_id': 'C028',
            'broad_location': 'Bhokar'
        })
        assert r.status_code == 201
        data = r.json()
        assert 'grievance_id' in data
        assert 'citizen_token' in data
        assert data['status'] == 'DRAFT'

        # Unknown category
        r = client.post('/api/grievances', json={
            'description': 'A test complaint',
            'category_id': 'C999',
            'broad_location': 'Demo'
        })
        assert r.status_code == 422

        # Officer without key
        r = client.get('/api/officer/queue')
        assert r.status_code == 401


def test_missing_backup_source_preserves_destination(tmp_path):
    missing, existing = tmp_path / "missing.db", tmp_path / "existing.db"
    existing.write_bytes(b"existing data")
    assert not validate_backup(str(missing))
    with pytest.raises(ValueError, match="not found"):
        backup_database(str(missing), str(existing))
    assert not missing.exists()
    assert existing.read_bytes() == b"existing data"


def test_restore_copies_committed_wal_pages(tmp_path):
    import sqlite3
    from contextlib import closing

    source, target = tmp_path / "source.db", tmp_path / "restored.db"
    with closing(sqlite3.connect(source)) as writer:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute("CREATE TABLE sample(value TEXT)")
        writer.execute("INSERT INTO sample VALUES ('synthetic')")
        writer.commit()
        restore_database(str(source), str(target))
    with closing(sqlite3.connect(target)) as restored:
        assert restored.execute("SELECT value FROM sample").fetchone() == ("synthetic",)
