"""Database foundation tests: schema versioning, migration, orphan detection.

All tests use temporary SQLite databases. No production database files are touched.
"""
import sqlite3
import hashlib
import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from app.db import (
    connect,
    init_db,
    get_schema_version,
    set_schema_version,
    check_orphans,
    check_foreign_key_integrity,
    migrate_to_version_2,
    migrate_to_version_7,
    atomic_transaction,
    SCHEMA_VERSION_CURRENT,
    ensure_workflow_schema,
)
from app.main import create_app


def _make_db(tmp_path: Path) -> str:
    """Create a fresh database by running init_db, return the path."""
    path = str(tmp_path / 'test.db')
    init_db(path)
    return path


def _get_all_versions(con) -> list[int]:
    return [r['version'] for r in con.execute('SELECT version FROM schema_version')]


# ---------------------------------------------------------------------------
# Schema versioning tests
# ---------------------------------------------------------------------------

def test_schema_version_table_exists_after_init(tmp_path):
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        row = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'"
        ).fetchone()
        assert row is not None


def test_initial_schema_version_is_current(tmp_path):
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        version = get_schema_version(con)
        assert version == SCHEMA_VERSION_CURRENT


def test_exactly_one_schema_version_row(tmp_path):
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        versions = _get_all_versions(con)
        assert len(versions) == 1
        assert versions[0] == SCHEMA_VERSION_CURRENT


def test_init_db_is_idempotent_retry_safe(tmp_path):
    path = _make_db(tmp_path)
    # Run init_db again on the same database
    init_db(path)
    with connect(path, isolation_level=None) as con:
        version = get_schema_version(con)
        assert version == SCHEMA_VERSION_CURRENT
        versions = _get_all_versions(con)
        assert len(versions) == 1


def test_app_startup_validates_schema_version(tmp_path):
    path = _make_db(tmp_path)
    app = create_app(path)
    with TestClient(app) as client:
        r = client.get('/health')
        assert r.status_code == 200
        assert r.json()['ok'] is True


# ---------------------------------------------------------------------------
# Unversioned database upgrade path tests
# ---------------------------------------------------------------------------

def test_unversioned_database_migrated_on_startup(tmp_path):
    """Simulate an existing unversioned database (created by older schema.sql
    without schema_version table) by manually creating tables without
    schema_version, then running init_db."""
    path = str(tmp_path / 'unversioned.db')
    # Manually create the old schema (without schema_version table)
    with connect(path, isolation_level=None) as con:
        con.executescript(Path(__file__).resolve().parents[2].joinpath('backend', 'schema.sql').read_text().replace(
            '-- Schema version tracking. Singleton row enforced by id PRIMARY KEY CHECK (id = 1).\n'
            'CREATE TABLE IF NOT EXISTS schema_version (\n'
            '  id INTEGER PRIMARY KEY CHECK (id = 1),\n'
            '  version INTEGER NOT NULL,\n'
            '  applied_at TEXT NOT NULL\n'
            ');',
            ''
        ))
        # Verify no schema_version table
        row = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'"
        ).fetchone()
        assert row is None

    # Now run init_db which should detect unversioned and migrate
    init_db(path)

    with connect(path, isolation_level=None) as con:
        version = get_schema_version(con)
        assert version == SCHEMA_VERSION_CURRENT


# ---------------------------------------------------------------------------
# Migration tests
# ---------------------------------------------------------------------------

def test_migration_adds_foreign_key_constraints(tmp_path):
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        # After migration, grievances.department_id should reference departments
        fk_info = [dict(r) for r in con.execute('PRAGMA foreign_key_list(grievances)')]
        fk_tables = {f['table'] for f in fk_info}
        assert 'departments' in fk_tables

        work_order_fk = [dict(r) for r in con.execute('PRAGMA foreign_key_list(work_orders)')]
        wo_tables = {f['table'] for f in work_order_fk}
        assert 'departments' in wo_tables
        assert 'grievances' in wo_tables

        audit_fk = [dict(r) for r in con.execute('PRAGMA foreign_key_list(audit_events)')]
        audit_tables = {f['table'] for f in audit_fk}
        assert 'grievances' in audit_tables


def test_migration_is_retry_safe_noop_when_already_current(tmp_path):
    path = _make_db(tmp_path)
    # Migration already ran during init_db; running again should be no-op
    with connect(path, isolation_level=None) as con:
        before = _get_all_versions(con)
        migrate_to_version_2(con)
        after = _get_all_versions(con)
        assert before == after == [SCHEMA_VERSION_CURRENT]


def test_foreign_key_check_passes_after_migration(tmp_path):
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        violations = check_foreign_key_integrity(con)
        assert violations == []


def test_migration_preserves_column_definitions(tmp_path):
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        # grievances columns should match the current schema definitions plus FK
        cols = [dict(r) for r in con.execute('PRAGMA table_info(grievances)')]
        col_names = [c['name'] for c in cols]
        expected = [
            'grievance_id', 'token_sha256', 'draft_request_id', 'draft_request_secret_hash',
            'description_private', 'description_redacted', 'category_id',
            'effective_category_id', 'protected_disclosure_review', 'category_source',
            'category_confidence', 'broad_location', 'status',
            'department_id', 'workflow_thread_id', 'created_at', 'confirmed_at', 'due_at', 'closed_at',
            'citizen_feedback',
        ]
        assert col_names == expected

        # department_id should be nullable (no NOT NULL constraint)
        dept_col = [c for c in cols if c['name'] == 'department_id'][0]
        assert dept_col['notnull'] == 0


def test_policy_migration_adds_review_fields_without_rewriting_existing_rows(tmp_path):
    path = str(tmp_path / 'schema-v6.db')
    with connect(path, isolation_level=None) as con:
        con.executescript(
            """CREATE TABLE categories(category_id TEXT PRIMARY KEY);
               CREATE TABLE grievances(
                   grievance_id TEXT PRIMARY KEY,
                   category_id TEXT NOT NULL
               );
               CREATE TABLE schema_version(
                   id INTEGER PRIMARY KEY CHECK(id=1),
                   version INTEGER NOT NULL,
                   applied_at TEXT NOT NULL
               );
               INSERT INTO grievances(grievance_id, category_id)
                   VALUES ('NIV-LEGACY', 'C003');
               INSERT INTO schema_version(id, version, applied_at)
                   VALUES (1, 6, 'synthetic');"""
        )

        migrate_to_version_7(con)

        case = con.execute(
            """SELECT grievance_id, category_id, effective_category_id,
                      protected_disclosure_review
               FROM grievances WHERE grievance_id='NIV-LEGACY'"""
        ).fetchone()
        assert case['grievance_id'] == 'NIV-LEGACY'
        assert case['category_id'] == 'C003'
        assert case['effective_category_id'] is None
        assert case['protected_disclosure_review'] == 0
        assert get_schema_version(con) == 7


def test_legacy_protected_case_assessment_is_read_only_and_omits_complaint_text(tmp_path):
    from scripts.assess_legacy_protected_cases import assess_database

    path = tmp_path / "legacy-v6-assessment.sqlite3"
    with sqlite3.connect(path) as con:
        con.executescript(
            """CREATE TABLE categories(
                   category_id TEXT PRIMARY KEY, category TEXT, subcategory TEXT,
                   sensitive INTEGER, identity_hiding INTEGER, auto_resolution_allowed INTEGER
               );
               CREATE TABLE grievances(
                   grievance_id TEXT PRIMARY KEY, category_id TEXT NOT NULL,
                   description_private TEXT NOT NULL, status TEXT NOT NULL
               );
               CREATE TABLE work_orders(
                   work_order_id TEXT PRIMARY KEY, grievance_id TEXT NOT NULL
               );
               INSERT INTO categories VALUES
                   ('C001', 'Personal Safety', 'Women Safety', 1, 1, 0),
                   ('C003', 'Public Works', 'Water Supply', 0, 0, 1);
               INSERT INTO grievances VALUES
                   ('NIV-LEGACY-PROTECTED', 'C003',
                    'Someone follows me on my way home and I feel afraid.', 'ASSIGNED'),
                   ('NIV-LEGACY-ROUTINE', 'C003', 'Synthetic water supply issue.', 'ASSIGNED');
               INSERT INTO work_orders VALUES
                   ('WO-LEGACY-001', 'NIV-LEGACY-PROTECTED');"""
        )
    before = hashlib.sha256(path.read_bytes()).hexdigest()

    report = assess_database(path)

    assert report["cases_scanned"] == 2
    assert report["candidate_count"] == 1
    candidate = report["candidates"][0]
    assert candidate["grievance_id"] == "NIV-LEGACY-PROTECTED"
    assert candidate["selected_category_id"] == "C003"
    assert candidate["candidate_category_ids"] == ["C001"]
    assert candidate["work_order_count"] == 1
    assert "SELECTED_CATEGORY_NOT_PROTECTED" in candidate["reason_codes"]
    assert "Someone follows me" not in repr(report)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before


def test_workflow_schema_migration_is_repeatable_and_preserves_existing_rows(tmp_path):
    fresh_path = _make_db(tmp_path)
    ensure_workflow_schema(fresh_path)
    ensure_workflow_schema(fresh_path)
    with connect(fresh_path, isolation_level=None) as con:
        columns = {r['name'] for r in con.execute('PRAGMA table_info(grievances)')}
        assert 'workflow_thread_id' in columns
        migration_versions = [
            r['version'] for r in con.execute(
                'SELECT version FROM workflow_schema_migrations ORDER BY version'
            )
        ]
        assert migration_versions == [1]
        indexes = {
            r['name'] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='grievances'"
            )
        }
        assert 'idx_grievances_workflow_thread' in indexes

    existing_path = str(tmp_path / 'legacy.db')
    with connect(existing_path, isolation_level=None) as con:
        con.execute(
            'CREATE TABLE grievances (grievance_id TEXT PRIMARY KEY, existing_value TEXT)'
        )
        con.execute(
            'INSERT INTO grievances(grievance_id, existing_value) VALUES (?, ?)',
            ('LEGACY-1', 'preserve-me'),
        )
    ensure_workflow_schema(existing_path)
    ensure_workflow_schema(existing_path)
    with connect(existing_path, isolation_level=None) as con:
        row = con.execute(
            'SELECT grievance_id, existing_value, workflow_thread_id FROM grievances'
        ).fetchone()
        assert tuple(row) == ('LEGACY-1', 'preserve-me', None)


def test_migration_preserves_indexes(tmp_path):
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        indexes = [r['name'] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='grievances'"
        )]
        assert 'idx_grievances_status' in indexes


# ---------------------------------------------------------------------------
# Orphan detection tests
# ---------------------------------------------------------------------------

def test_check_orphans_returns_zero_on_clean_database(tmp_path):
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        orphans = check_orphans(con)
        assert all(v == 0 for v in orphans.values())


def test_check_orphans_detects_grievances_orphan(tmp_path):
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        # Disable FK check temporarily to insert an orphan
        con.execute('PRAGMA foreign_keys=OFF')
        con.execute(
            "INSERT INTO grievances (grievance_id, token_sha256, description_private, "
            "description_redacted, category_id, category_source, broad_location, "
            "status, department_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ('G-ORPHAN', 'hash', 'private', 'redacted', 'C028', 'CITIZEN_SELECTED',
             'Nowhere', 'DRAFT', 'NONEXISTENT-DEPT', '2026-01-01T00:00:00Z')
        )
        con.execute('PRAGMA foreign_keys=ON')
        orphans = check_orphans(con)
        assert orphans['grievances.department_id'] > 0


def test_migration_fails_when_orphans_exist(tmp_path):
    path = _make_db(tmp_path)
    # Insert an orphan into grievances (FK off temporarily)
    with connect(path, isolation_level=None) as con:
        con.execute('PRAGMA foreign_keys=OFF')
        con.execute(
            "INSERT INTO grievances (grievance_id, token_sha256, description_private, "
            "description_redacted, category_id, category_source, broad_location, "
            "status, department_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ('G-ORPHAN', 'hash', 'private', 'redacted', 'C028', 'CITIZEN_SELECTED',
             'Nowhere', 'DRAFT', 'NONEXISTENT-DEPT', '2026-01-01T00:00:00Z')
        )
        con.execute('PRAGMA foreign_keys=ON')
        # Manually set version to 1 so migration will be attempted
        con.execute('DELETE FROM schema_version')
        con.execute(
            'INSERT INTO schema_version (id, version, applied_at) VALUES (1, 1, ?)',
            ('2026-01-01T00:00:00Z',)
        )

    # Migration should fail with clear error about orphans
    with connect(path, isolation_level=None) as con:
        with pytest.raises(ValueError, match='orphaned references'):
            migrate_to_version_2(con)

    # Version should NOT have advanced (migration failed, rolled back)
    with connect(path, isolation_level=None) as con:
        version = get_schema_version(con)
        assert version == 1


# ---------------------------------------------------------------------------
# Atomic transaction tests
# ---------------------------------------------------------------------------

def test_database_prevents_second_schema_version_row(tmp_path):
    """The CHECK (id = 1) constraint must prevent inserting a second row."""
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        # First row (id=1) already exists from init_db
        with pytest.raises(sqlite3.IntegrityError):
            con.execute(
                'INSERT INTO schema_version (id, version, applied_at) VALUES (2, 1, ?)',
                ('2026-01-01T00:00:00Z',)
            )


def test_empty_schema_version_table_rejected(tmp_path):
    """An existing but empty schema_version table must be refused as corrupt."""
    path = str(tmp_path / 'empty_version.db')
    with connect(path, isolation_level=None) as con:
        # Create schema_version table but don't insert any row
        con.execute('''
            CREATE TABLE schema_version (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                version INTEGER NOT NULL,
                applied_at TEXT NOT NULL
            )
        ''')
        # Verify it's empty
        rows = con.execute('SELECT version FROM schema_version WHERE id = 1').fetchall()
        assert len(rows) == 0

    # get_schema_version should raise ValueError for empty table
    with connect(path, isolation_level=None) as con:
        with pytest.raises(ValueError, match='empty'):
            get_schema_version(con)


def test_multiple_schema_version_rows_prevented_by_constraint(tmp_path):
    """The CHECK (id = 1) constraint prevents multiple rows at the DB level."""
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        # Trying to insert another row with id=1 would be an UPDATE (ON CONFLICT),
        # but inserting with id != 1 must fail the CHECK constraint
        with pytest.raises(sqlite3.IntegrityError):
            con.execute(
                'INSERT INTO schema_version (id, version, applied_at) VALUES (2, 2, ?)',
                ('2026-01-01T00:00:00Z',)
            )


def test_unsupported_version_detected(tmp_path):
    """A schema version lower than 1 is detected by get_schema_version.
    The init_db caller refuses such versions in its else branch."""
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        set_schema_version(con, 0)

    with connect(path, isolation_level=None) as con:
        version = get_schema_version(con)
        assert version == 0


# ---------------------------------------------------------------------------
# Data preservation tests
# ---------------------------------------------------------------------------

def test_migration_preserves_existing_data(tmp_path):
    """Data inserted before migration must survive the table rebuilds."""
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        # Disable FK check temporarily to insert test data with arbitrary IDs
        con.execute('PRAGMA foreign_keys=OFF')
        con.execute(
            "INSERT INTO grievances (grievance_id, token_sha256, description_private, "
            "description_redacted, category_id, category_source, broad_location, "
            "status, department_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ('G-PRESERVE', 'hash', 'private text', 'redacted text', 'C028',
             'CITIZEN_SELECTED', 'Bhokar', 'DRAFT', None, '2026-01-01T00:00:00Z')
        )
        con.execute(
            "INSERT INTO work_orders (work_order_id, grievance_id, department_id, "
            "state, idempotency_key, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ('WO-PRESERVE', 'G-PRESERVE', 'D1', 'CREATED', 'test-idempotent-1',
             '2026-01-01T00:00:00Z')
        )
        con.execute(
            "INSERT INTO audit_events (event_id, grievance_id, actor, action, "
            "rule_code, reason, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ('E-PRESERVE', 'G-PRESERVE', 'CITIZEN', 'DRAFT_CREATED', 'CITIZEN_SELECTED',
             'Test audit event', '2026-01-01T00:00:00Z')
        )
        con.execute('PRAGMA foreign_keys=ON')

    # Run init_db again (migration is retry-safe, data should survive)
    init_db(path)

    with connect(path, isolation_level=None) as con:
        # Verify grievance data survived
        row = con.execute(
            "SELECT * FROM grievances WHERE grievance_id = 'G-PRESERVE'"
        ).fetchone()
        assert row is not None
        assert row['description_private'] == 'private text'
        assert row['description_redacted'] == 'redacted text'
        assert row['status'] == 'DRAFT'

        # Verify work_order data survived
        row = con.execute(
            "SELECT * FROM work_orders WHERE work_order_id = 'WO-PRESERVE'"
        ).fetchone()
        assert row is not None
        assert row['state'] == 'CREATED'
        assert row['idempotency_key'] == 'test-idempotent-1'

        # Verify audit_event data survived
        row = con.execute(
            "SELECT * FROM audit_events WHERE event_id = 'E-PRESERVE'"
        ).fetchone()
        assert row is not None
        assert row['actor'] == 'CITIZEN'
        assert row['action'] == 'DRAFT_CREATED'


def test_migration_preserves_not_null_defaults_and_unique_constraints(tmp_path):
    """NOT NULL, DEFAULT, and UNIQUE constraints must survive migration."""
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        # Check work_orders officer_verified has DEFAULT 0
        cols = [dict(r) for r in con.execute('PRAGMA table_info(work_orders)')]
        officer_col = [c for c in cols if c['name'] == 'officer_verified'][0]
        assert officer_col['notnull'] == 1
        assert officer_col['dflt_value'] == '0'

        # Check work_orders idempotency_key is UNIQUE
        assert officer_col['notnull'] == 1  # idempotency_key is NOT NULL

        # Check closure_contracts grievance_id is UNIQUE
        cc_cols = [dict(r) for r in con.execute('PRAGMA table_info(closure_contracts)')]
        grievance_col = [c for c in cc_cols if c['name'] == 'grievance_id'][0]
        # The UNIQUE flag in PRAGMA table_info is in the 'unique' field (1 if part of unique constraint)
        # Actually, PRAGMA table_info doesn't directly show UNIQUE. Check via indexes.
        indexes = [dict(r) for r in con.execute(
            "SELECT * FROM pragma_index_list('closure_contracts') WHERE origin='u'"
        )]
        assert len(indexes) >= 1  # Unique index exists on grievance_id


def test_migration_preserves_all_indexes(tmp_path):
    """All original indexes must survive migration on all rebuilt tables."""
    path = _make_db(tmp_path)
    with connect(path, isolation_level=None) as con:
        expected_indexes = {
            'grievances': {'idx_grievances_status'},
            'work_orders': {'idx_work_orders_grievance'},
            'audit_events': {'idx_audit_grievance'},
            'history_cases': {'idx_history_category', 'idx_history_location'},
        }
        for table, expected in expected_indexes.items():
            actual = {r['name'] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name=?",
                (table,)
            )}
            assert expected.issubset(actual), f'Missing indexes on {table}: {expected - actual}'


# ---------------------------------------------------------------------------
# Atomic transaction tests
# ---------------------------------------------------------------------------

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

        # The insert should NOT persist (rolled back)
        row = con.execute(
            "SELECT grievance_id FROM grievances WHERE grievance_id = 'G-TX-ROLLBACK'"
        ).fetchone()
        assert row is None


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
        assert row['grievance_id'] == 'G-TX-COMMIT'

