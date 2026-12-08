import json

from fastapi.testclient import TestClient

from app.main import create_app
from scripts.export_sanitized_trace_viewer import main as export_viewer
from scripts.export_sanitized_trace_viewer import load_records, render_viewer


def test_synthetic_confirmation_produces_correlated_sanitized_application_traces(tmp_path, monkeypatch):
    trace_dir = tmp_path / "traces"
    monkeypatch.setenv("NIVARAN_TRACE_DIR", str(trace_dir))
    monkeypatch.setenv("NIVARAN_USE_E5", "0")
    monkeypatch.setenv("NIVARAN_LLM_PROVIDER", "none")
    complaint = "Synthetic water-service QA case; no real person or address."

    with TestClient(create_app(str(tmp_path / "nivaran.sqlite3"))) as client:
        draft = client.post("/api/grievances", json={
            "description": complaint,
            "category_id": "C003",
            "broad_location": "Synthetic QA locality",
        })
        assert draft.status_code == 201, draft.text
        grievance_id = draft.json()["grievance_id"]
        citizen_token = draft.json()["citizen_token"]

        confirmed = client.post(
            f"/api/grievances/{grievance_id}/confirm",
            json={"citizen_token": citizen_token},
        )
        assert confirmed.status_code == 200, confirmed.text

        feedback = client.post(f"/api/grievances/{grievance_id}/feedback",
                               json={"citizen_token": citizen_token, "fixed": True})
        assert feedback.status_code in (200, 409)
    trace_file = trace_dir / "nivaran_trace.jsonl"
    events = [json.loads(line) for line in trace_file.read_text(encoding="utf-8").splitlines()]
    correlated = [
        event for event in events
        if event["event"] in {"http_operation", "policy_evaluation"}
    ]

    assert {event["event"] for event in correlated} == {"http_operation", "policy_evaluation"}
    assert any(event.get("scenario") == "citizen_verdict" for event in correlated)
    trace_ids = {event.get("trace_id") for event in correlated}
    assert len(trace_ids) == 1
    trace_id = next(iter(trace_ids))
    assert isinstance(trace_id, str) and len(trace_id) == 32
    exported = trace_file.read_text(encoding="utf-8")
    assert complaint not in exported
    assert citizen_token not in exported
    assert grievance_id not in exported
    assert "description" not in exported
    viewer = render_viewer(load_records(trace_file))
    assert trace_id in viewer
    assert "policy_evaluation" in viewer
    assert "<script" not in viewer.lower()

    output = tmp_path / "sanitized-traces.html"
    monkeypatch.setattr("sys.argv", ["export_sanitized_trace_viewer", str(trace_file), str(output)])
    assert export_viewer() == 0
    exported_viewer = output.read_text(encoding="utf-8")
    assert trace_id in exported_viewer
    assert grievance_id not in exported_viewer
    assert complaint not in exported_viewer
    assert citizen_token not in exported_viewer
    assert "<script" not in exported_viewer.lower()
