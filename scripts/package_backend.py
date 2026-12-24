"""Build a reproducible, secret-free backend handover package."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEST = ROOT / "dist" / "nivaran-backend"

# Keep evaluator-only and internal handoff documents out of standalone packages.
COPY_DIRS = ("backend", "data", "scripts")
PACKAGE_DOCS = (
    "API_CONTRACT.md",
    "ARCHITECTURE.md",
    "CONTRIBUTING.md",
    "DEMO_SCRIPTS.md",
    "HUMAN_VOICE_PROTOCOL.md",
    "KNOWN_LIMITATIONS.md",
    "PRODUCT_SCOPE.md",
    "SECURITY_AND_TRUST.md",
    "START_HERE.md",
)
COPY_FILES = (
    "README.md",
    ".env.example",
    ".gitignore",
)


def copy_tree(source: Path, destination: Path) -> None:
    if not source.exists():
        return
    shutil.copytree(source, destination, dirs_exist_ok=True)


def copy_documentation(source: Path, destination: Path) -> None:
    for relative in PACKAGE_DOCS:
        path = source / relative
        if path.is_file():
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def prune(destination: Path) -> None:
    for relative in (".pytest_cache", ".venv", ".venv-gpu", "reports/e2e"):
        path = destination / relative
        if path.is_dir():
            shutil.rmtree(path)
        elif path.is_file():
            path.unlink()
    for path in destination.rglob("__pycache__"):
        if path.is_dir():
            shutil.rmtree(path)
    for relative in (
        "docs/integration/screenshots",
        "docs/NIVARAN_AI_FINAL_COMPLETION_REPORT.md",
        "docs/INDEPENDENT_EVALUATION_MANIFEST.md",
        "docs/FINAL_AI_QWEN_DEVELOPMENT.json",
        "docs/FINAL_AI_EXECUTION.md",
        "docs/TEST_REPORT.md",
        "docs/V4_LLM_SECURITY_HANDOVER.md",
        "evals/holdout_ids.csv",
        "evals/train_ids.csv",
        "evals/duplicate_gold_template.csv",
        "evals/evaluation_report.json",
        "docs/PACKAGE_README.json",
    ):
        path = destination / relative
        if path.is_dir():
            shutil.rmtree(path)
        elif path.is_file():
            path.unlink()
    for path in destination.rglob("*"):
        if path.is_file() and (
            path.suffix in {".sqlite3", ".sqlite3-shm", ".sqlite3-wal", ".db"}
            or (path.name.startswith(".env") and path.name != ".env.example")
            or path.suffix == ".log"
        ):
            path.unlink()


def write_openapi(destination: Path) -> None:
    sys.path.insert(0, str(ROOT / "backend"))
    from app.main import create_app

    with tempfile.TemporaryDirectory(prefix="nivaran-package-openapi-") as temporary:
        app = create_app(str(Path(temporary) / "openapi.sqlite3"))
        spec = app.openapi()
    output = destination / "openapi.json"
    output.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")


def write_demo_geography(destination: Path) -> dict[str, object]:
    sys.path.insert(0, str(ROOT / "backend"))
    from app.demo_geography import build_demo_geography

    return build_demo_geography(destination / "data" / "demo_geography.sqlite3")


def write_package_readme(destination: Path) -> None:
    text = """# Standalone NIVARAN Backend Package

## Requirements

- Windows 10/11
- Python 3.11
- Synthetic Nanded CSVs in `data/`

## Setup

```powershell
py -3.11 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r backend\\requirements.txt
$env:PYTHONPATH = "backend"
$env:NIVARAN_DB_PATH = "nivaran.sqlite3"
$env:NIVARAN_AUTH_BOOTSTRAP_TOKEN = "<random-value-at-least-32-characters>"
$env:NIVARAN_LLM_PROVIDER = "none"
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8001
```

- Health: `http://127.0.0.1:8001/health`
- Swagger: `http://127.0.0.1:8001/docs`
- OpenAPI: `openapi.json`

## Geographic asset

The package includes an offline, synthetic Nanded geography snapshot. It is
for demonstrations and tests only; it is not official or nationwide coverage.
To use a separately authorized operator dataset, set `NATIONAL_DB_PATH` to
that read-only SQLite file. An invalid explicit override returns a configuration
error and does not fall back to the demo snapshot.

## Verification

```powershell
$env:PYTHONPATH = "backend"
python scripts\\check_data.py
python -m pytest backend\\tests -q
```

## Synthetic accounts

Set four distinct 12–128 character values in the process environment:
`NIVARAN_DEMO_CITIZEN_PASSWORD`, `NIVARAN_DEMO_REGIONAL_ADMIN_PASSWORD`,
`NIVARAN_DEMO_OFFICER_PASSWORD`, and `NIVARAN_DEMO_AUDITOR_PASSWORD`.
Do not save these values in this package, `.env.example`, or source control.

```powershell
python scripts\\provision_demo_accounts.py --base-url http://127.0.0.1:8001
```
"""
    (destination / "PACKAGE_README.md").write_text(text, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_DEST)
    args = parser.parse_args(argv)
    destination = args.output_dir.expanduser().resolve()
    if destination.exists():
        raise SystemExit(f"Refusing to overwrite existing package: {destination}")
    destination.mkdir(parents=True)

    for directory in COPY_DIRS:
        copy_tree(ROOT / directory, destination / directory)
    copy_documentation(ROOT / "docs", destination / "docs")
    for filename in COPY_FILES:
        source = ROOT / filename
        if source.is_file():
            shutil.copy2(source, destination / filename)

    prune(destination)
    geography = write_demo_geography(destination)
    write_openapi(destination)
    write_package_readme(destination)
    print(json.dumps({
        "package": str(destination),
        "openapi": str(destination / "openapi.json"),
        "demo_geography": geography,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
