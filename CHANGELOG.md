# Changelog

## Unreleased — documentation and handover

- Clarified that Qwen category output is advisory and that structured-output
  validity does not establish semantic correctness.
- Recorded the isolated four-portal acceptance result and the remaining
  external evaluation gates.
- Added repository navigation, implementation-grounded architecture and
  schema documents, a synthetic dataset/geography note, accessibility status,
  and third-party asset notices.
- Updated the Windows demo launcher to prefer the repository virtual
  environment instead of a maintainer-specific Python installation.
- No production release or independent model-quality certification is claimed.

## 2026-11-27 — GitHub starter v0.2.0

- Reused the existing Day-1 FastAPI tested deterministic backend and preserved `/api` routes.
- Added the previously absent **real supplied synthetic** `department_directory.csv` (20 rows), verified all join IDs across the 30/800/20 sources.
- Added safe, explicitly non-ML baseline officer insights and lexical case memory.
- Created Next.js App Router frontend starter with responsive citizen, track, officer, help and about routes.
- Added Setu offline text drafts (IndexedDB), limited PWA offline shell, Saathi UI, language dictionaries and local-only mic preview.
- Added research links, scope decision, API contract, security boundaries, Mermaid diagrams, demo scripts, evaluation/merge guidance and GitHub PR template.
- Verified Python policy/API tests and data integrity. Next.js full installation/build not verified due npm registry DNS error in the build environment.

All supplied data remains synthetic Nanded district demonstration data. This code does not integrate with real public departments.
