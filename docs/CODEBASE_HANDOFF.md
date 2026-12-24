# NIVARAN codebase handoff

## Current baseline

The published application is a FastAPI backend in `backend/app` and a Next.js frontend in `frontend`. The demonstration uses synthetic Nanded data only. The canonical API behavior is documented in `docs/API_CONTRACT.md`; the trust boundaries are in `docs/SECURITY_AND_TRUST.md`.

## Local setup

Use Python 3.11, Node 20+, and the commands in the root `README.md`. Backend tests run with `PYTHONPATH=backend`; frontend checks are `npm --prefix frontend run typecheck`, `lint`, and `build`. Keep model providers disabled unless explicitly testing an offline local model.

## Important boundaries

Server grievance drafts require citizen confirmation. Category Master and centralized authorization are authoritative. Sensitive or identity-protected cases cannot be auto-closed, and synthetic evidence or notifications must not be sent externally.

## Continue here

Start from `main`, inspect `docs/CURRENT_IMPLEMENTATION_STATUS.md`, then run the focused backend and frontend checks before changing shared portal components. Use a feature branch and pull request.
