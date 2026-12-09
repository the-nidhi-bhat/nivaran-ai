# Database schema

The SQLite schema is maintained in [`backend/schema.sql`](../backend/schema.sql)
and augmented by runtime initialization/migrations in
[`backend/app/db.py`](../backend/app/db.py). `schema.sql` is not a complete
inventory of every runtime-created table.

## Core tables

| Table | Purpose |
|---|---|
| `categories` | Category Master data, including sensitivity, identity-hiding, and auto-resolution policy flags. |
| `departments` | Synthetic or category-derived department directory. |
| `history_cases` | Synthetic historical records used for supporting retrieval and evaluation. |
| `grievances` | Drafts and confirmed grievances, including redacted/private descriptions and workflow state. |
| `work_orders` | Idempotent officer work records associated with a grievance and department. |
| `audit_events` | Structured actor/action/reason history for grievance events. |
| `incident_groups`, `incident_members` | Candidate incident groups and references to existing grievances; individual grievance identities remain intact. |
| `notifications` | Local notification/outbox records. They do not authorize external email, WhatsApp, or webhook sends. |
| `closure_contracts` | Per-grievance closure requirements. |
| `dispute_records` | Citizen or operator dispute and corrective-work history. |
| `citizen_evidence` | Authorized evidence metadata and content hashes; files are stored separately. |
| `schema_version` | Database schema version tracking. |

`backend/schema.sql` declares foreign keys from history and grievances to
categories/departments, work orders and audit/evidence/dispute records to
grievances, and incident members to incidents/grievances. Category-to-
department responsibility is validated during ingestion but is not declared
as a SQL foreign key in that file. Runtime migrations add authentication,
authorization, LangGraph checkpointing, and ProofLock-related structures.

The relationship diagram derived from declared schema foreign keys is in
[architecture, section 8](ARCHITECTURE.md#8-sqlite-relationship-diagram).
The implementation must be checked before inferring constraints from a
diagram.

## Data handling

The database contains synthetic demonstration records. Private evidence is
stored separately from the operational SQLite database and protected by
server-side access checks. Local data directories and database files must not
be committed. See [security and trust](SECURITY_AND_TRUST.md).
