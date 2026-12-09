# Changelog

## Unreleased — documentation and handover

- Reframed the root README as a visual, judge-friendly overview with genuine
  application screenshots, verified public-control measurements, clear role
  boundaries, Windows setup, and explicit model-authority limits.
- Added evaluator-owned classification, retrieval, and incident-similarity
  scoring inputs and aggregate-only reports; no sealed labels or results are
  included.
- Added automated axe scans to the isolated four-portal acceptance runner.
- Corrected officer accessible-name mismatches found by that scan and
  recaptured the loaded citizen and regional-administrator mobile screenshots.
- Added a proposed MIT license without adding a root `LICENSE`; rights-holder
  approval remains pending.
- Added repository Code of Conduct, owner checklist, issue configuration,
  contributor guidance, and updated third-party notices.
- No production release, public deployment, independent evaluation pass, or
  project-wide license grant is claimed.

## 2026-11-27 — GitHub starter v0.2.0

- Reused the existing Day-1 FastAPI tested deterministic backend and preserved `/api` routes.
- Added the previously absent **real supplied synthetic** `department_directory.csv` (20 rows), verified all join IDs across the 30/800/20 sources.
- Added safe, explicitly non-ML baseline officer insights and lexical case memory.
- Created Next.js App Router frontend starter with responsive citizen, track, officer, help and about routes.
- Added Setu offline text drafts (IndexedDB), limited PWA offline shell, Saathi UI, language dictionaries and local-only mic preview.
- Added research links, scope decision, API contract, security boundaries, Mermaid diagrams, demo scripts, evaluation/merge guidance and GitHub PR template.
- Verified Python policy/API tests and data integrity. Next.js full installation/build not verified due npm registry DNS error in the build environment.

All supplied data remains synthetic Nanded district demonstration data. This code does not integrate with real public departments.
