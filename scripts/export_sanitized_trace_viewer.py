"""Export an offline, read-only HTML view of allowlisted local trace metadata."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.observability.local import sanitize


_VISIBLE_FIELDS = {
    "ts", "event", "component", "scenario", "grievance_id", "category_id",
    "trace_id",
    "sensitive", "identity_hiding", "auto_resolution_allowed", "policy_decision",
    "confidence_band", "retrieved_case_ids", "tool_name", "tool_status",
    "status_before", "status_after", "error_type", "fallback_used", "model_id",
    "mode", "real_call", "latency_ms", "provider", "grounding_applied",
    "summary_grounding", "multiple_issues", "detected_language", "severity",
    "retrieval_status", "retrieval_mode", "ranking_method", "result_count",
    "workflow_status", "http_status", "candidate_count", "scan_count",
    "alert_count", "authorization_outcome", "tool_result_status", "language_hint",
    "consent",
}
_SAFE_TOKEN = re.compile(r"^[A-Za-z0-9_.:/+-]{1,120}$")
_COLUMNS = ("ts", "event", "grievance_id", "category_id", "workflow_status", "tool_status")


def sanitize_record(record: dict[str, Any]) -> dict[str, Any]:
    allowlisted = sanitize(record)
    safe: dict[str, Any] = {}
    for key, value in allowlisted.items():
        if key not in _VISIBLE_FIELDS:
            continue
        if isinstance(value, str):
            if _SAFE_TOKEN.fullmatch(value):
                safe[key] = value
        elif isinstance(value, list):
            tokens = [item for item in value if isinstance(item, str) and _SAFE_TOKEN.fullmatch(item)]
            if tokens:
                safe[key] = tokens
        elif value is None or isinstance(value, (bool, int, float)):
            safe[key] = value
    return safe


def load_records(source: Path) -> list[dict[str, Any]]:
    records = []
    with source.open("r", encoding="utf-8") as trace_file:
        for line_number, line in enumerate(trace_file, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON in local trace at line {line_number}.") from exc
            if not isinstance(record, dict):
                raise ValueError(f"Expected a JSON object in local trace at line {line_number}.")
            safe = sanitize_record(record)
            if safe:
                records.append(safe)
    return records


def render_viewer(records: list[dict[str, Any]]) -> str:
    headers = "".join(f"<th>{html.escape(column.replace('_', ' ').title())}</th>" for column in _COLUMNS)
    rows = []
    for record in records:
        cells = "".join(f"<td>{html.escape(str(record.get(column, '')))}</td>" for column in _COLUMNS)
        metadata = html.escape(json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2))
        rows.append(f"<tr>{cells}<td><details><summary>Allowlisted metadata</summary><pre>{metadata}</pre></details></td></tr>")
    body = "\n".join(rows) if rows else '<tr><td colspan="7">No sanitized trace events found.</td></tr>'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>NIVARAN local trace viewer</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#17212b}}
h1{{font-size:1.5rem}} .notice{{max-width:70rem;padding:1rem;background:#eef5f8;border-left:4px solid #286276}}
table{{border-collapse:collapse;width:100%;margin-top:1.5rem}} th,td{{border:1px solid #cbd5da;padding:.6rem;text-align:left;vertical-align:top}}
th{{background:#f2f5f6}} pre{{white-space:pre-wrap;overflow-wrap:anywhere;max-width:40rem}}
</style>
</head>
<body>
<h1>NIVARAN sanitized local trace viewer</h1>
<p class="notice">Read-only offline export. Only allowlisted structured metadata is shown; complaint text, transcripts, credentials, private identities, and free-form policy reasons are excluded. Review before sharing.</p>
<table><thead><tr>{headers}<th>Details</th></tr></thead><tbody>{body}</tbody></table>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Local NIVARAN JSONL trace file")
    parser.add_argument("output", type=Path, help="New HTML output path; existing files are not overwritten")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Source and output must be different files.")
    records = load_records(args.source)
    content = render_viewer(records)
    with args.output.open("x", encoding="utf-8", newline="\n") as output_file:
        output_file.write(content)
    print(f"Exported {len(records)} sanitized trace events.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
