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
