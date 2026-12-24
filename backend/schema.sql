PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS categories (
  category_id TEXT PRIMARY KEY,
  category TEXT NOT NULL,
  subcategory TEXT NOT NULL,
  responsible_department_id TEXT NOT NULL,
  default_assignee TEXT NOT NULL,
  sla_days INTEGER NOT NULL CHECK(sla_days > 0),
  sensitive INTEGER NOT NULL CHECK(sensitive IN (0,1)),
  identity_hiding INTEGER NOT NULL CHECK(identity_hiding IN (0,1)),
  auto_resolution_allowed INTEGER NOT NULL CHECK(auto_resolution_allowed IN (0,1)),
  default_priority TEXT,
  policy_note TEXT
);
CREATE TABLE IF NOT EXISTS departments (
  department_id TEXT PRIMARY KEY,
  department_name TEXT NOT NULL,
  source TEXT NOT NULL CHECK(source IN ('SYNTHETIC_DATASET','CATEGORY_DERIVED')),
  service_scope TEXT,
  jurisdiction_type TEXT,
  jurisdiction_mapping TEXT,
  contact_channel TEXT,
  mock_webhook_id TEXT
);
CREATE TABLE IF NOT EXISTS history_cases (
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
);
CREATE TABLE IF NOT EXISTS grievances (
  grievance_id TEXT PRIMARY KEY,
  token_sha256 TEXT NOT NULL,
  draft_request_id TEXT,
  draft_request_secret_hash TEXT,
  description_private TEXT NOT NULL,
  description_redacted TEXT NOT NULL,
  category_id TEXT NOT NULL REFERENCES categories(category_id),
  effective_category_id TEXT REFERENCES categories(category_id),
  protected_disclosure_review INTEGER NOT NULL DEFAULT 0
    CHECK(protected_disclosure_review IN (0,1)),
  category_source TEXT NOT NULL,
  category_confidence REAL,
  broad_location TEXT NOT NULL,
  status TEXT NOT NULL,
  department_id TEXT REFERENCES departments(department_id),
  workflow_thread_id TEXT,
  created_at TEXT NOT NULL,
  confirmed_at TEXT,
  due_at TEXT,
  closed_at TEXT,
  citizen_feedback TEXT
);
CREATE TABLE IF NOT EXISTS work_orders (
  work_order_id TEXT PRIMARY KEY,
  grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
  department_id TEXT NOT NULL REFERENCES departments(department_id),
  state TEXT NOT NULL,
  idempotency_key TEXT NOT NULL UNIQUE,
  completion_note TEXT,
  officer_verified INTEGER NOT NULL DEFAULT 0,
  completed_at TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
  event_id TEXT PRIMARY KEY,
  grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  rule_code TEXT,
  reason TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_grievances_status ON grievances(status);
CREATE UNIQUE INDEX IF NOT EXISTS idx_grievances_draft_request_id ON grievances(draft_request_id) WHERE draft_request_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_work_orders_grievance ON work_orders(grievance_id);
CREATE INDEX IF NOT EXISTS idx_audit_grievance ON audit_events(grievance_id);
-- Expansion tables, with implementation intentionally left to subsequent milestones:
CREATE TABLE IF NOT EXISTS incident_groups (incident_id TEXT PRIMARY KEY, status TEXT NOT NULL, rationale TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS incident_members (incident_id TEXT NOT NULL REFERENCES incident_groups(incident_id), grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id), PRIMARY KEY(incident_id,grievance_id));
CREATE TABLE IF NOT EXISTS notifications (notification_id TEXT PRIMARY KEY, grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id), channel TEXT NOT NULL, event_key TEXT NOT NULL DEFAULT '', state TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(grievance_id, channel, event_key));
CREATE TABLE IF NOT EXISTS closure_contracts (contract_id TEXT PRIMARY KEY, grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id) UNIQUE, requirements_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS dispute_records (
  dispute_id TEXT PRIMARY KEY,
  grievance_id TEXT NOT NULL REFERENCES grievances(grievance_id),
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  evidence_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_dispute_records_grievance ON dispute_records(grievance_id);
CREATE TABLE IF NOT EXISTS citizen_evidence (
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
);
CREATE INDEX IF NOT EXISTS idx_citizen_evidence_grievance
  ON citizen_evidence(grievance_id, created_at);

CREATE INDEX IF NOT EXISTS idx_history_category ON history_cases(category_id);
CREATE INDEX IF NOT EXISTS idx_history_location ON history_cases(broad_location_taluka);

-- Schema version tracking. Singleton row enforced by id PRIMARY KEY CHECK (id = 1).
CREATE TABLE IF NOT EXISTS schema_version (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  version INTEGER NOT NULL,
  applied_at TEXT NOT NULL
);
