import json

import pytest

from scripts.export_sanitized_trace_viewer import load_records, render_viewer, sanitize_record


def test_viewer_excludes_raw_fields_and_free_form_reason_and_escapes_markup():
    record = {
        "event": "citizen_confirmation",
        "ts": "2026-12-06T12:00:00Z",
        "grievance_id": "NIV-QA-001",
        "category_id": "C003",
        "workflow_status": "ASSIGNED",
        "description": "Synthetic complaint text must not be shown",
        "policy_reason": "<script>alert(1)</script>",
        "access_token": "do-not-export",
    }

    viewer = render_viewer([sanitize_record(record)])

    assert "NIV-QA-001" in viewer
    assert "ASSIGNED" in viewer
    assert "Synthetic complaint text" not in viewer
    assert "do-not-export" not in viewer
    assert "<script>" not in viewer


def test_viewer_rejects_malformed_trace_lines_without_echoing_content(tmp_path):
    source = tmp_path / "trace.jsonl"
    source.write_text(json.dumps({"event": "ok"}) + "\n" + "PRIVATE_BAD_LINE\n", encoding="utf-8")

    with pytest.raises(ValueError, match="line 2") as error:
        load_records(source)

    assert "PRIVATE_BAD_LINE" not in str(error.value)


def test_viewer_export_is_static_and_read_only():
    viewer = render_viewer([{"event": "http_operation", "http_status": 200}])

    assert "<script" not in viewer.lower()
    assert "https://" not in viewer
    assert "allowlisted structured metadata" in viewer
