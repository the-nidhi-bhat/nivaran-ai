"""HF-06A M4 (FR-2 / FILE-1..FILE-9, SEC-3): filing sufficiency gates.

Drafts are never rejected at create; confirm recomputes protection then
sufficiency from the stored text and blocks insufficient/routine-ambiguous
filings with a coded 422 while protected cases keep HUMAN_REVIEW precedence.
"""

from contextlib import closing
import os
import shutil
import sqlite3
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.db import connect
from app.main import create_app
from backend.tests.auth_support import attach_test_case_scope
from backend.tests.test_citizen_portal import register


INSUFFICIENT_TEXT = (
    "Please help me quickly zephyrquill, I have been waiting a long time "
    "and need a solution urgently from your side."
)
ROUTINE_TEXT = "Water is leaking from the pipeline in our lane since morning."
AMBIGUOUS_ROUTINE_TEXT = (
    "Water is collecting near the drain and it is difficult to tell whether "
    "the pipeline is leaking or the drain is blocked, please inspect."
)
UNCERTAIN_SAFETY_TEXT = (
    "My younger sibling went out in the evening and has not returned yet, "
    "I am getting worried and do not know where he went, please help us."
)
PROTECTED_TEXT = (
    "A man waits for me each evening and follows me until I am alone; "
    "I feel unsafe going home."
)
GEO_TRIPLE = {
    "district_code": "527",
    "subdistrict_code": "5436",
    "locality_code": "VILLAGE:597533",
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("NIVARAN_LLM_PROVIDER", "none")
    monkeypatch.setenv("NIVARAN_USE_E5", "0")
    db_path = str(tmp_path / "hf06a-filing.sqlite3")
    with TestClient(create_app(db_path)) as test_client:
        yield test_client


def _create_draft(client, *, description, category_id, attach=True, **geo):
    response = client.post(
        "/api/grievances",
        json={
            "description": description,
            "category_id": category_id,
            "broad_location": "Synthetic locality",
            **geo,
        },
    )
    assert response.status_code == 201, response.text
    draft = response.json()
    if attach:
        attach_test_case_scope(client, draft["grievance_id"])
    return draft


def _confirm(client, draft):
    return client.post(
        f"/api/grievances/{draft['grievance_id']}/confirm",
        json={"citizen_token": draft["citizen_token"]},
    )


def _db_row(client, gid):
    with closing(connect(client.app.state.db_path)) as con:
        return dict(
            con.execute(
                "SELECT * FROM grievances WHERE grievance_id=?", (gid,)
            ).fetchone()
        )


def _counts(client, gid):
    with closing(connect(client.app.state.db_path)) as con:
        return {
            "snapshots": con.execute(
                "SELECT count(*) FROM grievance_policy_snapshots WHERE grievance_id=?",
                (gid,),
            ).fetchone()[0],
            "work_orders": con.execute(
                "SELECT count(*) FROM work_orders WHERE grievance_id=?", (gid,)
            ).fetchone()[0],
            "prooflock_rules": con.execute(
                "SELECT count(*) FROM prooflock_case_rules_v1 WHERE gid=?", (gid,)
            ).fetchone()[0],
        }


def _audit_rows(client, gid):
    with closing(connect(client.app.state.db_path)) as con:
        return [
            dict(row)
            for row in con.execute(
                "SELECT action, rule_code, reason FROM audit_events "
                "WHERE grievance_id=? ORDER BY rowid",
                (gid,),
            )
        ]


def test_file1_insufficient_draft_fields(client):
    draft = _create_draft(
        client, description=INSUFFICIENT_TEXT, category_id="C015"
    )
    assert draft["status"] == "DRAFT"
    assert draft["filing_sufficiency"] == "INSUFFICIENT"
    assert draft["filing_ambiguity"] == "NONE"
    assert draft["clarification_required"] is True
    assert draft["clarification_reasons"] == ["INSUFFICIENT_INFORMATION_FOR_ROUTING"]
    assert draft["protected_disclosure_review"] is False


def test_file2_confirm_422_blocks_and_audit_persists(client, tmp_path):
    draft = _create_draft(
        client, description=INSUFFICIENT_TEXT, category_id="C015"
    )
    gid = draft["grievance_id"]
    response = _confirm(client, draft)
    assert response.status_code == 422, response.text
    assert response.json()["detail"] == {
        "reason": "INSUFFICIENT_INFORMATION_FOR_ROUTING"
    }

    row = _db_row(client, gid)
    assert row["status"] == "DRAFT"
    assert row["confirmed_at"] is None
    counts = _counts(client, gid)
    assert counts == {"snapshots": 0, "work_orders": 0, "prooflock_rules": 0}

    audit = [a for a in _audit_rows(client, gid) if a["rule_code"] == "INSUFFICIENT_INFORMATION_FOR_ROUTING"]
    assert len(audit) == 1
    assert "zephyrquill" not in audit[0]["reason"]

    # Restart-stable: a fresh app on the same DB file sees the same DRAFT,
    # and recomputed filing fields remain INSUFFICIENT on PATCH.
    db_path = client.app.state.db_path
    env_marker = dict(os.environ)
    try:
        with TestClient(create_app(db_path)) as reopened:
            tracking = reopened.get(
                f"/api/grievances/{gid}",
                headers={"X-Citizen-Token": draft["citizen_token"]},
            )
            assert tracking.status_code == 200, tracking.text
            assert tracking.json()["status"] == "DRAFT"
            patched = reopened.patch(
                f"/api/grievances/{gid}",
                headers={"X-Citizen-Token": draft["citizen_token"]},
                json={"broad_location": "Synthetic locality"},
            )
            assert patched.status_code == 200, patched.text
            assert patched.json()["filing_sufficiency"] == "INSUFFICIENT"
            assert patched.json()["clarification_required"] is True
    finally:
        assert dict(os.environ) == env_marker


def test_file3_patch_to_sufficient_then_confirm_assigned(client):
    draft = _create_draft(
        client, description=INSUFFICIENT_TEXT, category_id="C003"
    )
    patched = client.patch(
        f"/api/grievances/{draft['grievance_id']}",
        headers={"X-Citizen-Token": draft["citizen_token"]},
        json={"description": ROUTINE_TEXT},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["filing_sufficiency"] == "SUFFICIENT"
    assert patched.json()["clarification_required"] is False

    confirmed = _confirm(client, draft)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "ASSIGNED"
    assert confirmed.json()["work_order_created"] is True
    counts = _counts(client, draft["grievance_id"])
    assert counts["work_orders"] == 1
    assert counts["prooflock_rules"] >= 1


def test_file4_safety_ambiguous_uncertain_holds(client):
    draft = _create_draft(
        client, description=UNCERTAIN_SAFETY_TEXT, category_id="C015"
    )
    # Draft-level informational SAFETY layering from protection uncertainty.
    assert draft["filing_ambiguity"] == "SAFETY"
    assert draft["protected_disclosure_review"] is True

    confirmed = _confirm(client, draft)
    assert confirmed.status_code == 200, confirmed.text
    body = confirmed.json()
    assert body["status"] == "HUMAN_REVIEW"
    assert body["policy_rule"] == "PROTECTED_DISCLOSURE_UNCERTAIN"
    assert body["protected_disclosure_review"] is True
    assert body["work_order_created"] is False
    assert _counts(client, draft["grievance_id"])["work_orders"] == 0

    second = _confirm(client, draft)
    assert second.status_code == 409, second.text


def test_file5_protected_conflict_wrong_routine_selection(client):
    draft = _create_draft(
        client, description=PROTECTED_TEXT, category_id="C003"
    )
    assert draft["effective_category_id"] == "C017"
    confirmed = _confirm(client, draft)
    assert confirmed.status_code == 200, confirmed.text
    body = confirmed.json()
    assert body["status"] == "HUMAN_REVIEW"
    assert body["effective_category_id"] == "C017"
    assert body["work_order_created"] is False
    assert _counts(client, draft["grievance_id"])["work_orders"] == 0


def test_file6_routine_ambiguous_confirm_422(client):
    draft = _create_draft(
        client, description=AMBIGUOUS_ROUTINE_TEXT, category_id="C003"
    )
    assert draft["filing_sufficiency"] == "SUFFICIENT"
    assert draft["filing_ambiguity"] == "ROUTINE_CATEGORY"
    assert draft["clarification_required"] is True
    assert draft["clarification_reasons"] == ["CATEGORY_AMBIGUOUS_FOR_ROUTING"]

    response = _confirm(client, draft)
    assert response.status_code == 422, response.text
    assert response.json()["detail"] == {"reason": "CATEGORY_AMBIGUOUS_FOR_ROUTING"}
    row = _db_row(client, draft["grievance_id"])
    assert row["status"] == "DRAFT"
    assert _counts(client, draft["grievance_id"]) == {
        "snapshots": 0,
        "work_orders": 0,
        "prooflock_rules": 0,
    }


def test_file7_short_actionable_routine_without_optional_details(client):
    for text, category in (
        ("Street light not working near the school gate.", "C009"),
        ("Water supply stopped in our lane since morning.", "C004"),
    ):
        draft = _create_draft(client, description=text, category_id=category)
        assert draft["filing_sufficiency"] == "SUFFICIENT", text
        assert draft["clarification_required"] is False, text
        confirmed = _confirm(client, draft)
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["status"] == "ASSIGNED", text
        assert confirmed.json()["work_order_created"] is True, text


def test_file8_protected_insufficient_shape_quarantined_geo_holds(
    client, tmp_path, monkeypatch
):
    source_fixture = os.environ.get("NATIONAL_DB_PATH")
    assert source_fixture, "CI geography fixture env required"
    quarantined = tmp_path / "geography-quarantined.sqlite3"
    shutil.copyfile(source_fixture, quarantined)
    with sqlite3.connect(quarantined) as con:
        con.execute(
            "INSERT INTO geo_quarantine_registry VALUES "
            "('locality', 'VILLAGE:597533', 1, 0, 'TEST_QUARANTINE')"
        )
        con.commit()
    monkeypatch.setenv("NATIONAL_DB_PATH", str(quarantined))

    # Protected text that is insufficient-shaped for routine routing.
    draft = _create_draft(
        client,
        description=PROTECTED_TEXT,
        category_id="C003",
        attach=False,
        **GEO_TRIPLE,
    )
    response = _confirm(client, draft)
    assert response.status_code == 200, response.text  # never 422
    body = response.json()
    assert body["status"] == "HUMAN_REVIEW"
    assert body["protected_disclosure_review"] is True
    assert body["policy_rule"] == "QUARANTINED_GEOGRAPHY_REVIEW"
    row = _db_row(client, draft["grievance_id"])
    assert row["protected_disclosure_review"] == 1

    audit = _audit_rows(client, draft["grievance_id"])
    actions = {a["action"] for a in audit}
    rules = {a["rule_code"] for a in audit}
    assert "GEOGRAPHY_REVIEW" in actions
    assert "QUARANTINED_GEOGRAPHY_REVIEW" in rules


def test_file9_patch_flips_both_directions(client):
    draft = _create_draft(client, description=ROUTINE_TEXT, category_id="C003")
    gid = draft["grievance_id"]
    headers = {"X-Citizen-Token": draft["citizen_token"]}

    downgraded = client.patch(
        f"/api/grievances/{gid}",
        headers=headers,
        json={"description": INSUFFICIENT_TEXT},
    )
    assert downgraded.status_code == 200, downgraded.text
    assert downgraded.json()["filing_sufficiency"] == "INSUFFICIENT"
    blocked = _confirm(client, draft)
    assert blocked.status_code == 422, blocked.text
    assert _db_row(client, gid)["status"] == "DRAFT"

    upgraded = client.patch(
        f"/api/grievances/{gid}",
        headers=headers,
        json={"description": ROUTINE_TEXT},
    )
    assert upgraded.status_code == 200, upgraded.text
    assert upgraded.json()["filing_sufficiency"] == "SUFFICIENT"
    confirmed = _confirm(client, draft)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "ASSIGNED"


def test_c029_repeated_unresolved_civic_issue_is_sufficient(client):
    # Reviewer M2: C029 (Repeated unresolved civic issue) must map to a
    # theme; repeated/unresolved phrasing with a concrete civic object
    # is actionable, not INSUFFICIENT.
    draft = _create_draft(
        client,
        description=(
            "The repeated unresolved civic water issue in our lane has "
            "come up again and again, please resolve it."
        ),
        category_id="C029",
    )
    assert draft["filing_sufficiency"] == "SUFFICIENT"
    assert draft["filing_ambiguity"] == "NONE"
    assert draft["clarification_required"] is False
    confirmed = _confirm(client, draft)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "ASSIGNED"
    assert confirmed.json()["work_order_created"] is True


def test_duplicate_table_stems_count_once():
    # Reviewer S1: stems listed twice in a theme table (footpath, light,
    # bus, ...) must not inflate that theme's score.
    from app.intake.sufficiency import _THEMES, _stem_hits, evaluate_filing_sufficiency

    assert _stem_hits({"footpath"}, _THEMES["roads"]["object"]) == 1
    assert _stem_hits({"light"}, _THEMES["electricity_service"]["object"]) == 1
    assert _stem_hits({"bus"}, _THEMES["transport"]["object"]) == 1

    # Evaluator level: duplicated stems do not manufacture a tie.
    result = evaluate_filing_sufficiency(
        "The footpath pothole is broken and the light is not working, "
        "the crossing is dark, please inspect both.",
        "C001",
        None,
    )
    assert result["filing_sufficiency"] == "SUFFICIENT"
    assert result["filing_ambiguity"] == "NONE"


def test_funnel_setu_confirm_insufficient_rejected_no_work_order(client):
    owner_headers = register(client, "hf06a-setu-insufficient-owner")
    draft_id = str(uuid4())
    created = client.post(
        "/api/setu/sync",
        headers=owner_headers,
        json={
            "operations": [
                {
                    "operation_id": str(uuid4()),
                    "draft_id": draft_id,
                    "action": "create",
                    "expected_version": 0,
                    "fields": {
                        "description": INSUFFICIENT_TEXT,
                        "category_id": "C003",
                        "broad_location": "Synthetic locality",
                    },
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    receipt = created.json()["operations"][0]
    assert receipt["state"] == "accepted", created.text
    gid = receipt["grievance_id"]
    owner_id = client.get(
        "/api/citizen/dashboard", headers=owner_headers
    ).json()["user_id"]
    attach_test_case_scope(client, gid, owner_user_id=owner_id)

    confirm_op_id = str(uuid4())
    confirmed = client.post(
        "/api/setu/sync",
        headers=owner_headers,
        json={
            "operations": [
                {
                    "operation_id": confirm_op_id,
                    "draft_id": draft_id,
                    "action": "confirm",
                    "expected_version": receipt["version"],
                    "citizen_confirmed": True,
                }
            ]
        },
    )
    assert confirmed.status_code == 200, confirmed.text
    outcome = confirmed.json()["operations"][0]
    assert outcome["state"] == "rejected", outcome
    assert "INSUFFICIENT_INFORMATION_FOR_ROUTING" in confirmed.text
    assert _db_row(client, gid)["status"] == "DRAFT"
    assert _counts(client, gid)["work_orders"] == 0
    # Reviewer M3 observed semantics (shared-connection path): the audit
    # insert rides Setu's per-op atomic_transaction via SAVEPOINT/RELEASE
    # and is rolled back with it on the 422 — confirm_record must NOT
    # prematurely commit the caller's transaction (own-path persistence
    # is covered by FILE-2). No Setu receipt is stored for the op.
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            "SELECT count(*) FROM setu_receipts_v1 WHERE op=?",
            (confirm_op_id,),
        ).fetchone()[0] == 0
        blocked_audit = con.execute(
            "SELECT count(*) FROM audit_events WHERE grievance_id=? "
            "AND rule_code='INSUFFICIENT_INFORMATION_FOR_ROUTING'",
            (gid,),
        ).fetchone()[0]
    assert blocked_audit == 0


def test_funnel_agent_confirm_insufficient_errors_no_work_order(client):
    draft = _create_draft(
        client, description=INSUFFICIENT_TEXT, category_id="C003"
    )
    response = client.post(
        "/api/agent/run",
        json={
            "action": "confirm_complaint",
            "payload": {
                "grievance_id": draft["grievance_id"],
                "citizen_token": draft["citizen_token"],
            },
        },
    )
    assert response.status_code == 422, response.text
    assert "INSUFFICIENT_INFORMATION_FOR_ROUTING" in response.text
    assert _db_row(client, draft["grievance_id"])["status"] == "DRAFT"
    assert _counts(client, draft["grievance_id"])["work_orders"] == 0


def test_sec3_prooflock_preserved_and_never_auto_close(client):
    # Sufficient routine: ProofLock lifecycle rows exist after confirm.
    routine = _create_draft(
        client, description=ROUTINE_TEXT, category_id="C003"
    )
    confirmed = _confirm(client, routine)
    assert confirmed.json()["status"] == "ASSIGNED"
    assert _counts(client, routine["grievance_id"])["prooflock_rules"] >= 1

    # Held (safety-uncertain) case: citizen "fixed" feedback cannot close it.
    held = _create_draft(
        client, description=UNCERTAIN_SAFETY_TEXT, category_id="C015"
    )
    assert _confirm(client, held).json()["status"] == "HUMAN_REVIEW"
    feedback = client.post(
        f"/api/grievances/{held['grievance_id']}/feedback",
        json={
            "citizen_token": held["citizen_token"],
            "fixed": True,
            "note": "Everything seems fine now.",
        },
    )
    assert feedback.status_code == 200, feedback.text
    assert feedback.json().get("auto_closed") is False
    assert _db_row(client, held["grievance_id"])["status"] != "CLOSED"

    # Blocked insufficient draft: no ProofLock rows can ever be created.
    blocked_draft = _create_draft(
        client, description=INSUFFICIENT_TEXT, category_id="C003"
    )
    assert _confirm(client, blocked_draft).status_code == 422
    assert _counts(client, blocked_draft["grievance_id"])["prooflock_rules"] == 0
    assert _db_row(client, blocked_draft["grievance_id"])["status"] == "DRAFT"
