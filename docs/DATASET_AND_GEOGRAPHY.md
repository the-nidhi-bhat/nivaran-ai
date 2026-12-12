# Dataset and geography

## Demonstration data

[`data/`](../data/) contains the HackFusion synthetic demonstration pack:

- 30 synthetic category/subcategory rows and policy flags.
- 800 synthetic historical grievance examples.
- 20 synthetic department-routing entries.
- Broad illustrative locality/taluka labels for the Nanded-district scenario.

The records are not official government data, not verified descriptions of
real incidents, and not authorized routing, jurisdiction, contact, or SLA
rules. Placeholder emails and webhook identifiers are nonfunctional and must
not be contacted. Use Category Master flags from the data; never hardcode
protected IDs as authorization policy. See the [dataset notes](../data/README.md)
and [product scope](PRODUCT_SCOPE.md).

## Geographic reference

When `NATIONAL_DB_PATH` is unset, the application generates or uses the
repository-local `data/demo_geography.sqlite3` snapshot. Run
`python scripts/build_demo_geography.py` to generate it explicitly. It is an
offline, deterministic synthetic fixture for the Nanded-district demonstration,
not official geography and not nationwide coverage.

The fixture has 10 runtime tables: `regions`, `districts`, `subdistricts`,
`localities`, `ulb_wards`, `pri_local_bodies`, `gp_village_mappings`,
`pincode_mappings`, `locality_district_mappings`, and
`geo_quarantine_registry`. It includes parent foreign keys, active flags,
indexes, and synthetic-only identifiers. The generator inserts fixed records
authored in `backend/app/demo_geography.py`; it reads no external seed, network,
handoff database, or organizer data. Dataset version is `1`; provenance and
generation command are also stored in its metadata table.

No third-party data license applies to this manually authored synthetic
fixture. Project-wide licensing remains pending rights-holder authorization;
see [`LICENSE_PROPOSAL.md`](../LICENSE_PROPOSAL.md). The generated SQLite file
is ignored by Git. Its target size is at most 1 MiB; use the builder output to
record the actual size and row counts for a generated copy.

`NATIONAL_DB_PATH` remains an explicit operator-controlled read-only override
for separately authorized datasets. When present, it must point to a readable
SQLite database with all runtime tables. A missing, empty, or incompatible
override returns a configuration error and never silently falls back to the
synthetic demo. Operator-supplied coverage is reported as `operator_supplied`;
the API does not infer a nationwide-coverage claim from the path or file name.
The full authorized dataset may continue to be provisioned outside Git under
its own redistribution and handling terms.
