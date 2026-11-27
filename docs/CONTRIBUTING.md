# Collaboration without merge chaos

The existing cloned `NIVARAN-AI` repo holds all code. The separate private `NIVARAN-TEAM-VAULT` holds internal Obsidian planning. This starter ZIP is an **initial working-tree export**, not a Git repo and not a replacement for existing remote history.

## First-time setup

1. Clone the existing GitHub project. **Do not create a second code repo**.
2. Extract the ZIP into the cloned repository root; files should appear as `frontend/`, `backend/`, `docs/`, `data/`, etc., **not** a second nested `NIVARAN-AI/` folder.
3. Inspect `git status` and `git diff` before staging; protect newer changes.
4. Install Python and Next dependencies, run tests, and make one meaningful baseline commit.
5. Create `develop` only once from the tested `main` baseline. New work comes from the latest `develop`.

## Git flow for a tiny team

```bash
git checkout develop
git pull origin develop
git checkout -b feature/descriptive-module-name
# edit and verify
python -m pytest backend/tests -q
git add <only-files-you-own>
git commit -m "feat: describe actual verified capability"
git push -u origin feature/descriptive-module-name
# open PR: feature branch -> develop; review and run tests
```

Use `fix/` for bugs and `docs/` for research/contract updates. Avoid shared branches, force pushes, and simultaneous edits to the same foundational files. **Do not push straight to `main`**; merge tested `develop` into `main` for a stable demo.

## Module boundaries (not fixed personal assignments)

- `frontend/components/citizen/`: reusable accessibility, easy mode, language and offline state.
- `frontend/app/`: Next navigation, citizen/track and officer pages; coordinate shared layout changes.
- `backend/app/db.py`, `schema.sql`: ingestion, migrations, persistent storage.
- `backend/app/policy.py`: deterministic high-trust policy; require review for every change.
- `backend/app/insights.py`: honest baseline before semantic/ML upgrade.
- `backend/app/main.py`: canonical REST API; coordinate changes with clients and tests.
- `docs/API_CONTRACT.md`: review first for every endpoint rename.

## If a teammate is blocked

Post **what works, what failed, exact command/error, owned branch, uncommitted files, next recommended step**. Push a clearly labeled WIP feature branch if safe; reassign ownership explicitly. No secret duplicate rewrites. A simple component PR with screenshots is a valuable contribution if it is understood and tested.

## Coding-agent policy

Point every teammate's assistant to this repository's `AGENTS.md`; assistants must read the same API contract. Each assistant works in a **different feature branch**, never overwrites someone else's work, and reports tests actually run. No automatic push or destructive Git action without the human's approval.
