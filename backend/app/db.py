"""SQLite MVP repository. Replace adapter with Postgres before production use."""
import csv
import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parents[1] / 'schema.sql'
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / 'data'


def connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=30)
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
    with connect(db_path) as con:
        con.executescript(SCHEMA_PATH.read_text())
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
