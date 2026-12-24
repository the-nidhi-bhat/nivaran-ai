# Original supplied synthetic HackFusion demo pack

This folder contains exactly **one copy of each unique uploaded CSV**:

- `grievance_category_master.csv` — 30 synthetic category rows and policy flags.
- `mock_grievance_history.csv` — 800 synthetic historical cases, dated 2024–2026, with broad sample talukas/localities.
- `department_directory.csv` — 20 synthetic departments and nonfunctional `.invalid` email / mock webhook IDs.

The three duplicate category master uploads have identical SHA-256 hashes and are deduplicated; all source records are otherwise preserved verbatim. No real user data, no verified India-wide grievance labels, no official SLA or jurisdiction mapping. See [dataset notes](README_dataset_notes.txt), the [HackFusion dataset guide](../reference/original/HackFusion_Dataset_Guide.pdf), and the [official problem-statement excerpt](../reference/HackFusion_Official_Problem_Statement_Excerpt.txt).

## Exact join keys

`history.category_id -> category_master.category_id`

`history.department_id -> department_directory.department_id`

`category_master.responsible_department_id -> department_directory.department_id`

Use these keys without rewriting ID values. The code dynamically ingests CSV rows rather than hardcoding category numbers or protected categories.

## Synthetic geography fixture

`demo_geography.sqlite3` is generated locally by
`python scripts/build_demo_geography.py`; it is ignored by Git. It contains a
small, manually authored synthetic Nanded-district demonstration hierarchy and
sample ward, PRI, village, PIN, mapping, and quarantine records. It contains no
imported or copied government, organizer, or handoff database records. Its
codes and labels are fixture identifiers, not official jurisdiction proof.

The generator is deterministic for the same Python/SQLite environment and
does not use a network or an external seed. The fixture is synthetic project
data; no third-party data license applies. Project-wide licensing remains
pending rights-holder authorization, as recorded in
[`LICENSE_PROPOSAL.md`](../LICENSE_PROPOSAL.md). The 10-table schema and
provenance are described in
[`DATASET_AND_GEOGRAPHY.md`](../docs/DATASET_AND_GEOGRAPHY.md).
