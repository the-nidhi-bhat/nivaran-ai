"""SQLite MVP repository. Replace adapter with Postgres before production use."""
import csv
from hashlib import sha256
import time
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parents[1] / 'schema.sql'
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / 'data'


def connect(path: str, isolation_level: str = "") -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=30, isolation_level=isolation_level)
    con.create_function("nivaran_sha256", 1, lambda value: sha256(value.encode()).hexdigest(), deterministic=True)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    return con


def read_csv(path: Path) -> list[dict]:
    with path.open(newline='', encoding='utf-8-sig') as fp:
        return list(csv.DictReader(fp))


def boolean(v: str) -> int:
    if v not in ('True', 'False', 'true', 'false'):
        raise ValueError(f'Invalid Boolean CSV value: {v!r}')
    return int(v.lower() == 'true')


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


# Schema version constants
SCHEMA_VERSION_UNVERSIONED = 0
SCHEMA_VERSION_CURRENT = 7


def ensure_workflow_schema(db_path: str) -> None:
    """Apply the additive graph-to-grievance workflow link migration."""
    with connect(db_path, isolation_level=None) as con:
        with atomic_transaction(con):
            con.execute(
                """CREATE TABLE IF NOT EXISTS workflow_schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )"""
            )
            applied = con.execute(
                "SELECT COALESCE(MAX(version), 0) FROM workflow_schema_migrations"
            ).fetchone()[0]
            if applied > 1:
                raise RuntimeError(f"Unsupported workflow schema version {applied}")
            if applied == 0:
                columns = {
                    row["name"] for row in con.execute(
                        "PRAGMA table_info(grievances)"
                    ).fetchall()
                }
                if "workflow_thread_id" not in columns:
                    con.execute(
                        "ALTER TABLE grievances ADD COLUMN workflow_thread_id TEXT"
                    )
                con.execute(
                    """CREATE UNIQUE INDEX IF NOT EXISTS
                       idx_grievances_workflow_thread
                       ON grievances(workflow_thread_id)
                       WHERE workflow_thread_id IS NOT NULL"""
                )
                con.execute(
                    "INSERT INTO workflow_schema_migrations(version, applied_at) VALUES (1, ?)",
                    (timestamp(),),
                )


@contextmanager
def atomic_transaction(con: sqlite3.Connection):
    """SQLite-native atomic transaction.

    Must only be used on connections created with isolation_level=None (autocommit).
    Rolls back on BaseException.
    """
    con.execute('BEGIN IMMEDIATE')
    try:
        yield con
        con.execute('COMMIT')
    except BaseException:
        if con.in_transaction:
            con.execute('ROLLBACK')
        raise


def get_schema_version(con: sqlite3.Connection) -> int | None:
    """Return current schema version from schema_version table.

    Returns None if the schema_version table does not exist (unversioned
    database). Raises ValueError if the table exists but is empty
    (partially initialized / corrupt) or has multiple rows (corrupt).
    """
    row = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'"
    ).fetchone()
    if row is None:
        return None
    rows = con.execute('SELECT version FROM schema_version WHERE id = 1').fetchall()
    if len(rows) == 0:
        raise ValueError(
            'schema_version table exists but is empty: partially initialized database'
        )
    if len(rows) > 1:
        raise ValueError(
            'schema_version table has multiple rows: corrupt database'
        )
    return rows[0]['version']


def set_schema_version(con: sqlite3.Connection, version: int) -> None:
    con.execute(
        'INSERT INTO schema_version (id, version, applied_at) VALUES (1, ?, ?)'
        ' ON CONFLICT(id) DO UPDATE SET version=excluded.version, applied_at=excluded.applied_at',
        (version, timestamp())
    )


def check_orphans(con: sqlite3.Connection) -> dict[str, int]:
    """Check all tables for orphaned references before adding FK constraints.

    Returns a dict of reference_name -> orphan_count. Any non-zero count means
    the migration must fail entirely.
    """
    orphans = {}

    # grievances.department_id -> departments (nullable column, exclude NULL)
    orphans['grievances.department_id'] = con.execute('''
        SELECT COUNT(*) FROM grievances g
        LEFT JOIN departments d ON g.department_id = d.department_id
        WHERE g.department_id IS NOT NULL AND d.department_id IS NULL
    ''').fetchone()[0]

    # work_orders.department_id -> departments (NOT NULL)
    orphans['work_orders.department_id'] = con.execute('''
        SELECT COUNT(*) FROM work_orders w
        LEFT JOIN departments d ON w.department_id = d.department_id
        WHERE d.department_id IS NULL
    ''').fetchone()[0]

    # audit_events.grievance_id -> grievances (NOT NULL)
    orphans['audit_events.grievance_id'] = con.execute('''
        SELECT COUNT(*) FROM audit_events a
        LEFT JOIN grievances g ON a.grievance_id = g.grievance_id
        WHERE g.grievance_id IS NULL
    ''').fetchone()[0]

    # history_cases.category_id -> categories (NOT NULL)
    orphans['history_cases.category_id'] = con.execute('''
        SELECT COUNT(*) FROM history_cases h
        LEFT JOIN categories c ON h.category_id = c.category_id
        WHERE c.category_id IS NULL
    ''').fetchone()[0]

    # history_cases.department_id -> departments (NOT NULL)
    orphans['history_cases.department_id'] = con.execute('''
        SELECT COUNT(*) FROM history_cases h
        LEFT JOIN departments d ON h.department_id = d.department_id
        WHERE d.department_id IS NULL
    ''').fetchone()[0]

    # incident_members.incident_id -> incident_groups (NOT NULL, composite PK)
    orphans['incident_members.incident_id'] = con.execute('''
        SELECT COUNT(*) FROM incident_members im
        LEFT JOIN incident_groups ig ON im.incident_id = ig.incident_id
        WHERE ig.incident_id IS NULL
    ''').fetchone()[0]

    # incident_members.grievance_id -> grievances (NOT NULL, composite PK)
    orphans['incident_members.grievance_id'] = con.execute('''
        SELECT COUNT(*) FROM incident_members im
        LEFT JOIN grievances g ON im.grievance_id = g.grievance_id
        WHERE g.grievance_id IS NULL
    ''').fetchone()[0]

    # notifications.grievance_id -> grievances (NOT NULL)
    orphans['notifications.grievance_id'] = con.execute('''
        SELECT COUNT(*) FROM notifications n
        LEFT JOIN grievances g ON n.grievance_id = g.grievance_id
        WHERE g.grievance_id IS NULL
    ''').fetchone()[0]

    # closure_contracts.grievance_id -> grievances (NOT NULL UNIQUE)
    orphans['closure_contracts.grievance_id'] = con.execute('''
        SELECT COUNT(*) FROM closure_contracts cc
        LEFT JOIN grievances g ON cc.grievance_id = g.grievance_id
        WHERE g.grievance_id IS NULL
    ''').fetchone()[0]

    return orphans


def rebuild_table_with_fk(
    con: sqlite3.Connection,
    table_name: str,
    columns_sql: str,
    indexes_sql: list[str] | None = None
) -> None:
    """Rebuild a table with FK constraints using the SQLite table-rebuild pattern.

    SQLite does not support ALTER TABLE ... ADD CONSTRAINT, so FK constraints
    require creating a new table, copying data, dropping the old table, and
    renaming. Column order and definitions are preserved exactly; only FK
    clauses are added.
    """
    con.execute(f'CREATE TABLE {table_name}_new ({columns_sql})')
    con.execute(f'INSERT INTO {table_name}_new SELECT * FROM {table_name}')
    con.execute(f'DROP TABLE {table_name}')
    con.execute(f'ALTER TABLE {table_name}_new RENAME TO {table_name}')
    if indexes_sql:
        for idx_sql in indexes_sql:
            con.execute(idx_sql)


def check_foreign_key_integrity(con: sqlite3.Connection) -> list[dict]:
    """Run PRAGMA foreign_key_check and return any violations."""
    return [dict(r) for r in con.execute('PRAGMA foreign_key_check')]


def migrate_to_version_2(con: sqlite3.Connection) -> None:
    """Migration 1->2: Add FK constraints to existing tables via table rebuilds.

    Fails entirely if any orphaned references exist. Does not silently skip
    individual constraints. Runs PRAGMA foreign_key_check before COMMIT and
    rolls back if violations exist.
    """
    current = get_schema_version(con)
    if current is None:
        raise ValueError('Cannot migrate: schema_version table does not exist')
    if current >= 2:
        return  # Already applied — retry-safe

    # Check orphans before any rebuild
    orphans = check_orphans(con)
    orphan_tables = {k: v for k, v in orphans.items() if v > 0}
    if orphan_tables:
        raise ValueError(
            'Migration 1->2 blocked: orphaned references found in '
            f'{orphan_tables}. Resolve orphaned data before migrating.'
        )

    with atomic_transaction(con):
        # Rebuild tables in dependency order

        # 1. grievances: add department_id -> departments FK (nullable)
        rebuild_table_with_fk(con, 'grievances', '''
            grievance_id TEXT PRIMARY KEY,
            token_sha256 TEXT NOT NULL,
            description_private TEXT NOT NULL,
            description_redacted TEXT NOT NULL,
            category_id TEXT NOT NULL REFERENCES categories(category_id),
            category_source TEXT NOT NULL,
            category_confidence REAL,
            broad_location TEXT NOT NULL,
            status TEXT NOT NULL,
            department_id TEXT REFERENCES departments(department_id),
            created_at TEXT NOT NULL,
            confirmed_at TEXT,
            due_at TEXT,
            closed_at TEXT,
            citizen_feedback TEXT
        ''', [
            'CREATE INDEX IF NOT EXISTS idx_grievances_status ON grievances(status)'
        ])

        # 2. work_orders: add department_id -> departments FK
        rebuild_table_with_fk(con, 'work_orders', '''
            work_order_id TEXT PRIMARY KEY,
            grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
            department_id TEXT NOT NULL REFERENCES departments(department_id),
            state TEXT NOT NULL,
            idempotency_key TEXT NOT NULL UNIQUE,
            completion_note TEXT,
            officer_verified INTEGER NOT NULL DEFAULT 0,
            completed_at TEXT,
            created_at TEXT NOT NULL
        ''', [
            'CREATE INDEX IF NOT EXISTS idx_work_orders_grievance ON work_orders(grievance_id)'
        ])

        # 3. audit_events: add grievance_id -> grievances FK
        rebuild_table_with_fk(con, 'audit_events', '''
            event_id TEXT PRIMARY KEY,
            grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            rule_code TEXT,
            reason TEXT NOT NULL,
            created_at TEXT NOT NULL
        ''', [
            'CREATE INDEX IF NOT EXISTS idx_audit_grievance ON audit_events(grievance_id)'
        ])

        # 4. history_cases: add category_id -> categories, department_id -> departments FK
        rebuild_table_with_fk(con, 'history_cases', '''
            grievance_id TEXT PRIMARY KEY,
            complaint_text TEXT NOT NULL,
            category_id TEXT NOT NULL REFERENCES categories(category_id),
            department_id TEXT NOT NULL REFERENCES departments(department_id),
            broad_location_taluka TEXT,
            broad_location_locality TEXT,
            submission_date TEXT,
            resolution_date TEXT,
            status TEXT,
            resolution_text TEXT,
            citizen_feedback TEXT,
            sla_days INTEGER,
            sensitive INTEGER,
            identity_hiding INTEGER,
            ai_auto_closed INTEGER
        ''', [
            'CREATE INDEX IF NOT EXISTS idx_history_category ON history_cases(category_id)',
            'CREATE INDEX IF NOT EXISTS idx_history_location ON history_cases(broad_location_taluka)'
        ])

        # 5. incident_members: add incident_id -> incident_groups, grievance_id -> grievances FK
        rebuild_table_with_fk(con, 'incident_members', '''
            incident_id TEXT NOT NULL REFERENCES incident_groups(incident_id),
            grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
            PRIMARY KEY(incident_id, grievance_id)
        ''')

        # 6. notifications: add grievance_id -> grievances FK
        rebuild_table_with_fk(con, 'notifications', '''
            notification_id TEXT PRIMARY KEY,
            grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
            channel TEXT NOT NULL,
            state TEXT NOT NULL,
            created_at TEXT NOT NULL
        ''')

        # 7. closure_contracts: add grievance_id -> grievances FK
        rebuild_table_with_fk(con, 'closure_contracts', '''
            contract_id TEXT PRIMARY KEY,
            grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id) UNIQUE,
            requirements_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        ''')

        # Run foreign_key_check before committing
        violations = check_foreign_key_integrity(con)
        if violations:
            raise ValueError(
                f'Foreign key violations after migration: {violations}'
            )

        # Advance schema version
        set_schema_version(con, 2)


def migrate_to_version_3(con: sqlite3.Connection) -> None:
    """Migration 2->3: event-level notification idempotency and dispute records.

    - notifications: adds event_key column and UNIQUE(grievance_id, channel, event_key).
      Existing rows receive event_key = notification_id to preserve uniqueness.
    - dispute_records: append-only structured dispute history.
    """
    current = get_schema_version(con)
    if current is None:
        raise ValueError('Cannot migrate: schema_version table does not exist')
    if current >= 3:
        return
    if current < 2:
        migrate_to_version_2(con)
        current = 2

    with atomic_transaction(con):
        # Rebuild notifications with event_key
        con.execute('''CREATE TABLE notifications_new (
            notification_id TEXT PRIMARY KEY,
            grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
            channel TEXT NOT NULL,
            event_key TEXT NOT NULL DEFAULT '',
            state TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(grievance_id, channel, event_key)
        )''')
        # Preserve existing rows; legacy rows get event_key = notification_id
        existing_cols = [r[1] for r in con.execute('PRAGMA table_info(notifications)').fetchall()]
        if 'event_key' in existing_cols:
            con.execute('''INSERT INTO notifications_new
                (notification_id, grievance_id, channel, event_key, state, created_at)
                SELECT notification_id, grievance_id, channel,
                       CASE WHEN event_key IS NULL OR event_key='' THEN notification_id ELSE event_key END,
                       state, created_at FROM notifications''')
        else:
            con.execute('''INSERT INTO notifications_new
                (notification_id, grievance_id, channel, event_key, state, created_at)
                SELECT notification_id, grievance_id, channel, notification_id, state, created_at
                FROM notifications''')
        con.execute('DROP TABLE notifications')
        con.execute('ALTER TABLE notifications_new RENAME TO notifications')

        # Append-only dispute records
        con.execute('''CREATE TABLE IF NOT EXISTS dispute_records (
            dispute_id TEXT PRIMARY KEY,
            grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            evidence_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL
        )''')
        con.execute('CREATE INDEX IF NOT EXISTS idx_dispute_records_grievance ON dispute_records(grievance_id)')

        violations = check_foreign_key_integrity(con)
        if violations:
            raise ValueError(f'Foreign key violations after migration v3: {violations}')
        set_schema_version(con, 3)


def migrate_to_version_4(con: sqlite3.Connection) -> None:
    """Migration 3->4: draft idempotency for grievance creation.

    - grievances: adds draft_request_id column and a unique partial index so
      retries with the same logical request id can be resolved atomically.
    """
    current = get_schema_version(con)
    if current is None:
        raise ValueError('Cannot migrate: schema_version table does not exist')
    if current >= 4:
        return
    if current < 3:
        migrate_to_version_3(con)
        current = 3

    with atomic_transaction(con):
        cols = [r[1] for r in con.execute('PRAGMA table_info(grievances)').fetchall()]
        if 'draft_request_id' not in cols:
            con.execute('ALTER TABLE grievances ADD COLUMN draft_request_id TEXT')
        con.execute(
            'CREATE UNIQUE INDEX IF NOT EXISTS idx_grievances_draft_request_id '
            'ON grievances(draft_request_id) WHERE draft_request_id IS NOT NULL'
        )
        violations = check_foreign_key_integrity(con)
        if violations:
            raise ValueError(f'Foreign key violations after migration v4: {violations}')
        set_schema_version(con, 4)


def migrate_to_version_5(con: sqlite3.Connection) -> None:
    """Migration 4->5: draft request secret hash for replay authorization."""
    current = get_schema_version(con)
    if current is None:
        raise ValueError('Cannot migrate: schema_version table does not exist')
    if current >= 5:
        return
    if current < 4:
        migrate_to_version_4(con)
        current = 4

    with atomic_transaction(con):
        cols = [r[1] for r in con.execute('PRAGMA table_info(grievances)').fetchall()]
        if 'draft_request_secret_hash' not in cols:
            con.execute('ALTER TABLE grievances ADD COLUMN draft_request_secret_hash TEXT')
        violations = check_foreign_key_integrity(con)
        if violations:
            raise ValueError(f'Foreign key violations after migration v5: {violations}')
        set_schema_version(con, 5)


def migrate_to_version_6(con: sqlite3.Connection) -> None:
    """Migration 5->6: citizen evidence metadata with per-case idempotency."""
    current = get_schema_version(con)
    if current is None:
        raise ValueError('Cannot migrate: schema_version table does not exist')
    if current >= 6:
        return
    if current < 5:
        migrate_to_version_5(con)

    with atomic_transaction(con):
        con.execute('''CREATE TABLE IF NOT EXISTS citizen_evidence (
            evidence_id TEXT PRIMARY KEY,
            grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
            idempotency_key TEXT NOT NULL,
            evidence_type TEXT NOT NULL CHECK(
                evidence_type IN ('text', 'photo', 'document', 'audio', 'other')
            ),
            caption TEXT NOT NULL,
            content_sha256 TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(grievance_id, idempotency_key)
        )''')
        con.execute(
            'CREATE INDEX IF NOT EXISTS idx_citizen_evidence_grievance '
            'ON citizen_evidence(grievance_id, created_at)'
        )
        violations = check_foreign_key_integrity(con)
        if violations:
            raise ValueError(f'Migration 5->6 blocked by foreign-key violations: {violations}')
        set_schema_version(con, 6)


def migrate_to_version_7(con: sqlite3.Connection) -> None:
    """Migration 6->7: persist effective category and protected-review decision."""
    current = get_schema_version(con)
    if current is None:
        raise ValueError('Cannot migrate: schema_version table does not exist')
    if current >= 7:
        return
    if current < 6:
        migrate_to_version_6(con)

    with atomic_transaction(con):
        cols = {row['name'] for row in con.execute('PRAGMA table_info(grievances)')}
        if 'effective_category_id' not in cols:
            con.execute(
                'ALTER TABLE grievances ADD COLUMN effective_category_id TEXT '
                'REFERENCES categories(category_id)'
            )
        if 'protected_disclosure_review' not in cols:
            con.execute(
                'ALTER TABLE grievances ADD COLUMN protected_disclosure_review '
                'INTEGER NOT NULL DEFAULT 0 CHECK(protected_disclosure_review IN (0,1))'
            )
        violations = check_foreign_key_integrity(con)
        if violations:
            raise ValueError(f'Migration 6->7 blocked by foreign-key violations: {violations}')
        set_schema_version(con, 7)


def _readonly_snapshot(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def validate_backup(backup_path: str) -> bool:
    """Validate an existing SQLite file without creating a missing backup."""
    path = Path(backup_path)
    try:
        if not path.is_file() or not path.stat().st_size:
            return False
        with closing(_readonly_snapshot(path)) as db:
            return db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    except (OSError, sqlite3.Error):
        return False


def backup_database(src_path: str, dst_path: str) -> None:
    """Copy the same validated source snapshot under SQLite's destination transaction."""
    source, destination = Path(src_path), Path(dst_path)
    if not source.is_file():
        raise ValueError(f"Backup file not found: {source}")
    if not source.stat().st_size:
        raise ValueError("Backup integrity check failed: empty file")
    if destination.exists() and source.samefile(destination):
        raise ValueError("Source and destination identify the same file")
    with closing(_readonly_snapshot(source)) as src:
        src.execute("BEGIN")
        try:
            valid = src.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        except sqlite3.DatabaseError as exc:
            raise ValueError("Backup integrity check failed") from exc
        if not valid:
            raise ValueError("Backup integrity check failed")
        limit = time.monotonic() + 30

        def check_busy(status, remaining, total):
            if status in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) and time.monotonic() >= limit:
                raise TimeoutError("Destination database remains busy")

        with closing(sqlite3.connect(destination)) as dst:
            src.backup(dst, pages=256, progress=check_busy, sleep=0.1)


def restore_database(backup_path: str, dst_path: str) -> None:
    """Restore a consistent snapshot, including committed WAL pages, using SQLite locking."""
    backup_database(backup_path, dst_path)


def init_db(db_path: str, data_dir: Path = DEFAULT_DATA_DIR) -> dict:
    data_dir = Path(data_dir)
    cats = read_csv(data_dir / 'grievance_category_master.csv')
    history = read_csv(data_dir / 'mock_grievance_history.csv')
    directory_path = data_dir / 'department_directory.csv'
    departments = read_csv(directory_path) if directory_path.exists() else []
    if len({r['category_id'] for r in cats}) != len(cats):
        raise ValueError('Duplicate category IDs')
    if len({r['grievance_id'] for r in history}) != len(history):
        raise ValueError('Duplicate history IDs')
    if departments and len({r['department_id'] for r in departments}) != len(departments):
        raise ValueError('Duplicate department IDs')
    if departments:
        cat_departments = {c['responsible_department_id'] for c in cats}
        history_departments = {h['department_id'] for h in history}
        valid_departments = {d['department_id'] for d in departments}
        if cat_departments - valid_departments or history_departments - valid_departments:
            raise ValueError('Unmapped department IDs in supplied CSVs')
    with connect(db_path, isolation_level=None) as con:
        try:
            con.executescript(SCHEMA_PATH.read_text())
        except sqlite3.OperationalError as e:
            msg = str(e)
            if 'draft_request_id' in msg or 'draft_request_secret_hash' in msg:
                # Existing DB pre-v4/v5: add columns before reapplying schema indexes.
                cols = {r['name'] for r in con.execute('PRAGMA table_info(grievances)')}
                if cols and 'draft_request_id' not in cols:
                    con.execute('ALTER TABLE grievances ADD COLUMN draft_request_id TEXT')
                if cols and 'draft_request_secret_hash' not in cols:
                    con.execute('ALTER TABLE grievances ADD COLUMN draft_request_secret_hash TEXT')
                con.executescript(SCHEMA_PATH.read_text())
            else:
                raise

        # Schema version check and migration
        table_row = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'"
        ).fetchone()
        if table_row is None:
            # Table doesn't exist - create and treat as current
            set_schema_version(con, SCHEMA_VERSION_CURRENT)
            current_version = SCHEMA_VERSION_CURRENT
        else:
            rows = con.execute('SELECT version FROM schema_version WHERE id = 1').fetchall()
            if len(rows) == 0:
                # Fresh from executescript: check if any data exists
                try:
                    cat_count = con.execute('SELECT COUNT(*) FROM categories').fetchone()[0]
                except Exception:
                    cat_count = 0
                if cat_count == 0:
                    # Fresh DB, schema.sql is current
                    set_schema_version(con, SCHEMA_VERSION_CURRENT)
                    current_version = SCHEMA_VERSION_CURRENT
                else:
                    # Existing unversioned DB with data
                    set_schema_version(con, 1)
                    current_version = 1
            elif len(rows) > 1:
                raise ValueError('schema_version table has multiple rows: corrupt database')
            else:
                current_version = rows[0]['version']

        if current_version == 1:
            migrate_to_version_2(con)
            current_version = 2
        if current_version == 2:
            migrate_to_version_3(con)
            current_version = 3
        if current_version == 3:
            migrate_to_version_4(con)
            current_version = 4
        if current_version == 4:
            migrate_to_version_5(con)
            current_version = 5
        if current_version == 5:
            migrate_to_version_6(con)
            current_version = 6
        if current_version == 6:
            migrate_to_version_7(con)
            current_version = 7
        if current_version == SCHEMA_VERSION_CURRENT:
            pass
        elif current_version > SCHEMA_VERSION_CURRENT:
            raise ValueError(
                f'Database schema version {current_version} is newer than '
                f'supported version {SCHEMA_VERSION_CURRENT}. Downgrade not supported.'
            )
        else:
            raise ValueError(f'Unsupported schema version {current_version}.')
        # Add citizen_feedback column to grievances table if missing (safety net)
        cols = [r[1] for r in con.execute('PRAGMA table_info(grievances)').fetchall()]
        if 'citizen_feedback' not in cols:
            con.execute('ALTER TABLE grievances ADD COLUMN citizen_feedback TEXT')
        for c in cats:
            con.execute('''INSERT INTO categories(category_id,category,subcategory,responsible_department_id,default_assignee,sla_days,sensitive,identity_hiding,auto_resolution_allowed,default_priority,policy_note)
              VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(category_id) DO UPDATE SET
              category=excluded.category,subcategory=excluded.subcategory,responsible_department_id=excluded.responsible_department_id,
              default_assignee=excluded.default_assignee,sla_days=excluded.sla_days,sensitive=excluded.sensitive,identity_hiding=excluded.identity_hiding,
              auto_resolution_allowed=excluded.auto_resolution_allowed,default_priority=excluded.default_priority,policy_note=excluded.policy_note''',
              (c['category_id'],c['category'],c['subcategory'],c['responsible_department_id'],c['default_assignee'],int(c['sla_days']),
              boolean(c['sensitive']),boolean(c['identity_hiding']),boolean(c['auto_resolution_allowed']),c['default_priority'],c['policy_note']))
        # The organizer-supplied directory has now been provided: all 20 rows are synthetic.
        # Store routing metadata, NEVER execute a real email or webhook from demo contacts.
        if departments:
            for d in departments:
                con.execute('''INSERT INTO departments(department_id,department_name,source,service_scope,jurisdiction_type,jurisdiction_mapping,contact_channel,mock_webhook_id)
                    VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(department_id) DO UPDATE SET
                      department_name=excluded.department_name,source=excluded.source,service_scope=excluded.service_scope,
                      jurisdiction_type=excluded.jurisdiction_type,jurisdiction_mapping=excluded.jurisdiction_mapping,
                      contact_channel=excluded.contact_channel,mock_webhook_id=excluded.mock_webhook_id''',
                    (d['department_id'],d['department_name'],'SYNTHETIC_DATASET',d.get('service_scope',''),
                     d.get('jurisdiction_type',''),d.get('jurisdiction_mapping',''),d.get('contact_channel',''),d.get('mock_webhook_id','')))
        else:
            derived = sorted({(c['responsible_department_id'], c['responsible_department']) for c in cats})
            for did,name in derived:
                con.execute('''INSERT INTO departments(department_id,department_name,source)
                    VALUES (?,?,?) ON CONFLICT(department_id) DO UPDATE SET department_name=excluded.department_name,source=excluded.source''',
                    (did,name,'CATEGORY_DERIVED'))
        valid_cat = {c['category_id'] for c in cats}
        for h in history:
            if h['category_id'] not in valid_cat:
                raise ValueError(f"Unmapped history category: {h['category_id']}")
            con.execute('''INSERT OR IGNORE INTO history_cases(grievance_id,complaint_text,category_id,department_id,broad_location_taluka,broad_location_locality,submission_date,resolution_date,status,resolution_text,citizen_feedback,sla_days,sensitive,identity_hiding,ai_auto_closed)
              VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
              (h['grievance_id'],h['complaint_text'],h['category_id'],h['department_id'],h['broad_location_taluka'],h['broad_location_locality'],
               h['submission_date'],h['resolution_date'],h['status'],h['resolution_text'],h['citizen_feedback'],int(h['sla_days']),
               boolean(h['sensitive']),boolean(h['identity_hiding']),boolean(h['ai_auto_closed'])))
    return {'categories':len(cats),'history':len(history),'departments':len(departments) if departments else len(derived),
            'directory_source':'SYNTHETIC_DATASET' if departments else 'CATEGORY_DERIVED'}
