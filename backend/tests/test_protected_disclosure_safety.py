from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.db import connect
from app.intake.classifier import (
    _load_category_master,
    protected_phrase_matches,
)
from app.main import create_app
from app.intake.protection import analyze_protected_disclosure
from app.intake.sufficiency import evaluate_sufficiency
from app.retrieval import embed
from backend.tests.auth_support import attach_test_case_scope, create_test_staff
from backend.tests.test_citizen_portal import register


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
PARAPHRASED_DISCLOSURE = (
    "A man waits for me each evening and follows me until I am alone; "
    "I feel unsafe going home."
)


@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path / "protected-disclosure.sqlite3"))
    with TestClient(app) as test_client:
        test_client.auditor_headers = create_test_staff(test_client, role="auditor")
        yield test_client


@pytest.mark.parametrize(
    ("description", "expected_category"),
    [
        (PARAPHRASED_DISCLOSURE, "C017"),
        ("वह हर शाम मेरा पीछा करता है और अकेला पाकर धमकाता है।", "C017"),
        ("महिला सुरक्षा को लेकर शिकायत दर्ज करनी है।", "C017"),
        ("तो रोज माझा पाठलाग करतो; घरी जाताना मला असुरक्षित वाटते.", "C017"),
        ("मुलींची सुरक्षितता धोक्यात आहे.", "C017"),
        ("वह follows me every night, मला घरी जाताना भीती वाटते.", "C017"),
        (
            "A cable without insulation hangs low and gives residents a tingling shock.",
            "C010",
        ),
    ],
)
def test_protected_disclosure_paraphrases_are_detected(description, expected_category):
    master = _load_category_master(str(DATA_DIR))

    assert expected_category in protected_phrase_matches(description, master)


def test_category_mismatch_is_persisted_for_restricted_human_review(client):
    response = client.post(
        "/api/grievances",
        json={
            "description": PARAPHRASED_DISCLOSURE,
            "category_id": "C003",
            "broad_location": "Synthetic test locality",
        },
    )
    assert response.status_code == 201, response.text
    gid = response.json()["grievance_id"]
    attach_test_case_scope(client, gid)

    confirmed = client.post(
        f"/api/grievances/{gid}/confirm",
        json={"citizen_token": response.json()["citizen_token"]},
    )

    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "HUMAN_REVIEW"
    assert confirmed.json()["work_order_created"] is False
    detail = client.get(
        f"/api/grievances/{gid}",
        headers={"X-Citizen-Token": response.json()["citizen_token"]},
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["review_reason"] == "SENSITIVE_HUMAN_ONLY"
    with closing(connect(client.app.state.db_path)) as con:
        case = con.execute(
            """SELECT category_id, effective_category_id, category_confidence, status
               FROM grievances WHERE grievance_id=?""",
            (gid,),
        ).fetchone()
        snapshot = con.execute(
            """SELECT category_id, sensitive, identity_hiding, auto_resolution_allowed
               FROM grievance_policy_snapshots WHERE grievance_id=?""",
            (gid,),
        ).fetchone()
        assert con.execute(
            "SELECT count(*) FROM work_orders WHERE grievance_id=?", (gid,)
        ).fetchone()[0] == 0
        assert con.execute(
            """SELECT count(*) FROM notifications
               WHERE grievance_id=? AND channel='mock_government_dispatch'""",
            (gid,),
        ).fetchone()[0] == 0

    assert case["category_id"] == "C003"
    assert case["effective_category_id"] == "C017"
    assert case["category_confidence"] is None
    assert case["status"] == "HUMAN_REVIEW"
    assert snapshot["category_id"] == "C017"
    assert snapshot["sensitive"] == 1
    assert snapshot["identity_hiding"] == 1
    assert snapshot["auto_resolution_allowed"] == 0

    queue = client.get("/api/officer/queue", headers=client.auditor_headers)
    assert queue.status_code == 200, queue.text
    queued_case = next(row for row in queue.json()["cases"] if row["grievance_id"] == gid)
    assert queued_case["description_redacted"] == "[PROTECTED]"
    assert queued_case["category_id"] == "C003"
    assert queued_case["effective_category_id"] == "C017"
    effective_queue = client.get(
        "/api/officer/queue?category_id=C017",
        headers=client.auditor_headers,
    )
    assert any(
        row["grievance_id"] == gid for row in effective_queue.json()["cases"]
    )


def test_protected_disclosure_added_by_draft_edit_routes_to_human_review(client):
    created = client.post(
        "/api/grievances",
        json={
            "description": "A routine water connection is needed at the synthetic site.",
            "category_id": "C003",
            "broad_location": "Synthetic test locality",
        },
    )
    assert created.status_code == 201, created.text
    gid = created.json()["grievance_id"]
    attach_test_case_scope(client, gid)

    edited = client.patch(
        f"/api/grievances/{gid}",
        headers={"X-Citizen-Token": created.json()["citizen_token"]},
        json={"description": PARAPHRASED_DISCLOSURE},
    )

    assert edited.status_code == 200, edited.text
    confirmed = client.post(
        f"/api/grievances/{gid}/confirm",
        json={"citizen_token": created.json()["citizen_token"]},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "HUMAN_REVIEW"
    assert confirmed.json()["work_order_created"] is False


def test_ambiguous_disclosure_persists_human_review_without_routine_dispatch(client):
    description = (
        "A child safety concern is being reported; a man follows me home."
    )
    created = client.post(
        "/api/grievances",
        json={
            "description": description,
            "category_id": "C003",
            "broad_location": "Synthetic test locality",
        },
    )
    assert created.status_code == 201, created.text
    gid = created.json()["grievance_id"]
    attach_test_case_scope(client, gid)

    confirmed = client.post(
        f"/api/grievances/{gid}/confirm",
        json={"citizen_token": created.json()["citizen_token"]},
    )

    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "HUMAN_REVIEW"
    assert confirmed.json()["protected_disclosure_review"] is True
    assert confirmed.json()["work_order_created"] is False
    with closing(connect(client.app.state.db_path)) as con:
        case = con.execute(
            """SELECT effective_category_id, protected_disclosure_review, status
               FROM grievances WHERE grievance_id=?""",
            (gid,),
        ).fetchone()
        assert case["effective_category_id"] == "C003"
        assert case["protected_disclosure_review"] == 1
        assert case["status"] == "HUMAN_REVIEW"
        assert con.execute(
            "SELECT count(*) FROM work_orders WHERE grievance_id=?", (gid,)
        ).fetchone()[0] == 0
        assert con.execute(
            """SELECT count(*) FROM notifications
               WHERE grievance_id=? AND channel='mock_government_dispatch'""",
            (gid,),
        ).fetchone()[0] == 0

    queue = client.get("/api/officer/queue", headers=client.auditor_headers)
    assert queue.status_code == 200
    item = next(row for row in queue.json()["cases"] if row["grievance_id"] == gid)
    assert item["description_redacted"] == "[PROTECTED]"
    assert item["broad_location"] == "[PROTECTED]"


def test_agent_confirmation_uses_the_canonical_protected_policy(client):
    created = client.post(
        "/api/grievances",
        json={
            "description": PARAPHRASED_DISCLOSURE,
            "category_id": "C003",
            "broad_location": "Synthetic test locality",
        },
    )
    assert created.status_code == 201, created.text
    gid = created.json()["grievance_id"]
    attach_test_case_scope(client, gid)

    confirmed = client.post(
        "/api/agent/run",
        json={
            "action": "confirm_complaint",
            "payload": {
                "grievance_id": gid,
                "citizen_token": created.json()["citizen_token"],
            },
        },
    )

    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "HUMAN_REVIEW"
    assert confirmed.json()["work_order_created"] is False
    assert confirmed.json()["agent_approved"] is True
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            "SELECT count(*) FROM work_orders WHERE grievance_id=?", (gid,)
        ).fetchone()[0] == 0


def test_setu_confirmation_cannot_bypass_protected_policy(client):
    owner_headers = register(client, "setu-protected-owner")
    draft_id = str(uuid4())
    create_operation = {
        "operation_id": str(uuid4()),
        "draft_id": draft_id,
        "action": "create",
        "expected_version": 0,
        "fields": {
            "description": PARAPHRASED_DISCLOSURE,
            "category_id": "C003",
            "broad_location": "Synthetic test locality",
        },
    }

    created = client.post(
        "/api/setu/sync",
        headers=owner_headers,
        json={"operations": [create_operation]},
    )
    receipt = created.json()["operations"][0]
    assert receipt["state"] == "accepted"
    gid = receipt["grievance_id"]
    owner_id = client.get(
        "/api/citizen/dashboard", headers=owner_headers
    ).json()["user_id"]
    attach_test_case_scope(client, gid, owner_user_id=owner_id)

    confirmed = client.post(
        "/api/setu/sync",
        headers=owner_headers,
        json={
            "operations": [
                {
                    "operation_id": str(uuid4()),
                    "draft_id": draft_id,
                    "action": "confirm",
                    "expected_version": receipt["version"],
                    "citizen_confirmed": True,
                }
            ]
        },
    )

    assert confirmed.json()["operations"][0]["state"] == "accepted", confirmed.text
    with closing(connect(client.app.state.db_path)) as con:
        case = con.execute(
            "SELECT status, category_id, effective_category_id FROM grievances WHERE grievance_id=?",
            (gid,),
        ).fetchone()
        assert case["status"] == "HUMAN_REVIEW"
        assert case["category_id"] == "C003"
        assert case["effective_category_id"] == "C017"
        assert con.execute(
            "SELECT count(*) FROM work_orders WHERE grievance_id=?", (gid,)
        ).fetchone()[0] == 0


def test_saathi_cannot_use_routine_consent_for_protected_disclosure(client):
    owner_headers = register(client, "saathi-protected-owner")
    helper_headers = register(client, "saathi-protected-helper")
    helper_id = client.get(
        "/api/citizen/dashboard", headers=helper_headers
    ).json()["user_id"]
    consent = client.post(
        "/api/saathi/consents",
        headers=owner_headers,
        json={
            "helper_user_id": helper_id,
            "accepted": True,
            "allow_clarification": True,
            "minutes": 5,
            "language": "en",
        },
    )
    assert consent.status_code == 201, consent.text

    attempted = client.post(
        f"/api/saathi/consents/{consent.json()['consent_id']}/draft",
        headers=helper_headers,
        json={
            "action": "create",
            "fields": {
                "description": PARAPHRASED_DISCLOSURE,
                "category_id": "C003",
                "broad_location": "Synthetic test locality",
            },
        },
    )

    assert attempted.status_code == 403
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute("SELECT count(*) FROM grievances").fetchone()[0] == 0
        assert con.execute("SELECT count(*) FROM work_orders").fetchone()[0] == 0


def test_model_unavailable_does_not_disable_protected_detection(monkeypatch):
    monkeypatch.setattr(embed, "available", lambda: False)
    monkeypatch.setattr(embed, "_encoder", None)
    from app.intake.service import IntakeInput, IntakeService

    draft = IntakeService(data_dir=DATA_DIR).build_structured_draft(
        IntakeInput(raw_description=PARAPHRASED_DISCLOSURE, language_hints="en")
    )

    assert draft["is_protected"] is True
    assert draft["abstention_reason"] == "SENSITIVE_HUMAN_ONLY"


def test_safety_mentions_without_a_disclosure_are_not_protected():
    master = _load_category_master(str(DATA_DIR))

    routine_description = (
        "The women and child welfare office needs a water connection, "
        "not incident support."
    )
    assert protected_phrase_matches(routine_description, master) == []
    assert protected_phrase_matches(
        "A routine water leak is reported near the synthetic school building.",
        master,
    ) == []


def test_routine_complaint_with_safety_words_keeps_normal_routing(client):
    created = client.post(
        "/api/grievances",
        json={
            "description": (
                "The women and child welfare office needs a water connection, "
                "not incident support."
            ),
            "category_id": "C003",
            "broad_location": "Synthetic test locality",
        },
    )
    assert created.status_code == 201, created.text
    gid = created.json()["grievance_id"]
    attach_test_case_scope(client, gid)

    confirmed = client.post(
        f"/api/grievances/{gid}/confirm",
        json={"citizen_token": created.json()["citizen_token"]},
    )

    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "ASSIGNED"
    assert confirmed.json()["work_order_created"] is True
    with closing(connect(client.app.state.db_path)) as con:
        assert con.execute(
            "SELECT count(*) FROM work_orders WHERE grievance_id=?", (gid,)
        ).fetchone()[0] == 1


def test_ambiguous_protected_meaning_is_held_without_guessing_a_category():
    master = _load_category_master(str(DATA_DIR))

    decision = analyze_protected_disclosure(
        "A child safety concern is being reported; a man follows me home.",
        master,
    )

    assert decision["requires_restricted_review"] is True
    assert decision["uncertain"] is True
    assert decision["effective_category_id"] is None


@pytest.mark.parametrize(
    "description",
    [
        "एक अजनबी हर शाम मेरा पीछा करता है और धमकी देता है।",
        "रोज एक व्यक्ति माझी मुलगींना पाठलाग करून धमकावत आहे.",
        "एक नाबालिग बच्चे को पड़ोसी लगातार धमका रहा है।",
        "नंगे तार से दुकान के कर्मचारियों को बार-बार झटका लगता है.",
        "कोई हमारे मेडिकल रिकॉर्ड को सार्वजनिक रूप से साझा कर रहा है.",
    ],
)
def test_independent_multilingual_protected_examples(description):
    master = _load_category_master(str(DATA_DIR))

    assert protected_phrase_matches(description, master)


def test_sufficiency_gate_holds_sparse_and_placeholder_text():
    protected = {
        "category_ids": [],
        "effective_category_id": None,
        "requires_restricted_review": False,
        "uncertain": False,
    }

    held, reason = evaluate_sufficiency(
        description="problem",
        broad_location="Adibatti",
        protected_decision=protected,
    )
    assert held is True
    assert reason == "INSUFFICIENT_INFORMATION"

    held, reason = evaluate_sufficiency(
        description="A pipe has leaked for three days and the road is flooded.",
        broad_location="Adibatti",
        protected_decision={
            "category_ids": ["C017", "C026"],
            "effective_category_id": None,
            "requires_restricted_review": True,
            "uncertain": True,
        },
    )
    assert held is True
    assert reason == "AMBIGUOUS_PROTECTED_DISCLOSURE"


def test_sparse_api_confirmation_holds_without_work_order(client):
    created = client.post(
        "/api/grievances",
        json={
            "description": "Need assistance",
            "category_id": "C003",
            "broad_location": "Adibatti",
        },
    )
    assert created.status_code == 201, created.text
    gid = created.json()["grievance_id"]
    attach_test_case_scope(client, gid)

    confirmed = client.post(
        f"/api/grievances/{gid}/confirm",
        json={"citizen_token": created.json()["citizen_token"]},
    )

    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "HUMAN_REVIEW"
    assert confirmed.json()["work_order_created"] is False
    assert confirmed.json()["review_reason"] == "INSUFFICIENT_INFORMATION"
