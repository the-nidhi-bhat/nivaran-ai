"""HF-06A M2 (FR-3 / PRIV-1..PRIV-10): cross-role masking matrix.

Shapes:
- S1 routine: C003 water, no sensitive/identity/pdr flags.
- S2 sensitive-only: no master category is sensitive-without-identity
  (C010/C017/C018/C026/C030 are all sensitive+identity_hiding), so the
  S2 test flips identity_hiding off for C017 in its isolated test DB
  after confirmation to construct sensitive-only at the serializer level.
- S3 identity: C017 selected (sensitive + identity_hiding, pdr=0).
- S4 hold-only: routine-effective C003 whose ambiguous text yields
  UNCERTAIN protection analysis, persisted pdr=1, effective stays C003.
- S5 safety-ambiguous held: same ambiguous construction, asserted held.
- S6 insufficient DRAFT: routine draft never confirmed (invisible to staff).
"""

from contextlib import closing
import hashlib

import pytest
from fastapi.testclient import TestClient

from app.db import connect
from app.main import create_app
from backend.tests.auth_support import attach_test_case_scope, create_test_staff
from backend.tests.test_citizen_portal import register


AMBIGUOUS_TEXT = "A child safety concern is being reported; a man follows me home."
AMBIGUOUS_PROBE = "child safety concern"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("NIVARAN_LLM_PROVIDER", "none")
    monkeypatch.setenv("NIVARAN_USE_E5", "0")
    with TestClient(create_app(str(tmp_path / "hf06a-privacy.sqlite3"))) as test_client:
        yield test_client


def _staff_id(client, headers):
    token = headers["Authorization"].split(" ", 1)[1]
    with closing(connect(client.app.state.db_path)) as con:
        row = con.execute(
            "SELECT user_id FROM sessions WHERE token_hash=?",
            (hashlib.sha256(token.encode()).hexdigest(),),
        ).fetchone()
    return row["user_id"]


def _department_for(client, category_id):
    with closing(connect(client.app.state.db_path)) as con:
        return con.execute(
            "SELECT responsible_department_id FROM categories WHERE category_id=?",
            (category_id,),
        ).fetchone()["responsible_department_id"]


def _grant_review(client, grantor_headers, reviewer_headers):
    reviewer_id = _staff_id(client, reviewer_headers)
    response = client.post(
        f"/api/auth/staff/{reviewer_id}/review-delegations",
        headers=grantor_headers,
        json={
            "district_code": "TEST-DISTRICT",
            "reason": "Delegate protected case review for privacy tests.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _delegated_officer(client, category_id):
    grantor = create_test_staff(client, role="regional_admin")
    reviewer = create_test_staff(
        client,
        role="officer",
        department=_department_for(client, category_id),
    )
    _grant_review(client, grantor, reviewer)
    return reviewer


def _create_case(
    client,
    *,
    description,
    category_id,
    broad_location,
    confirm=True,
):
    response = client.post(
        "/api/grievances",
        json={
            "description": description,
            "category_id": category_id,
            "broad_location": broad_location,
        },
    )
    assert response.status_code == 201, response.text
    draft = response.json()
    gid = draft["grievance_id"]
    attach_test_case_scope(client, gid)
    confirmed = None
    if confirm:
        confirmed_response = client.post(
            f"/api/grievances/{gid}/confirm",
            json={"citizen_token": draft["citizen_token"]},
        )
        assert confirmed_response.status_code == 200, confirmed_response.text
        confirmed = confirmed_response.json()
    return {"gid": gid, "token": draft["citizen_token"], "confirmed": confirmed}


def _case_flags(client, gid):
    with closing(connect(client.app.state.db_path)) as con:
        return dict(
            con.execute(
                """SELECT g.effective_category_id, g.protected_disclosure_review,
                          g.status, c.sensitive, c.identity_hiding
                   FROM grievances g JOIN categories c
                     ON c.category_id=COALESCE(g.effective_category_id, g.category_id)
                   WHERE g.grievance_id=?""",
                (gid,),
            ).fetchone()
        )


def _create_s4(client, broad_location="Holdonlyloc42 locality"):
    case = _create_case(
        client,
        description=AMBIGUOUS_TEXT,
        category_id="C003",
        broad_location=broad_location,
    )
    flags = _case_flags(client, case["gid"])
    # Behaviour-level S4 construction guard: uncertain text must persist
    # pdr=1 with the routine effective category (see
    # test_protected_disclosure_safety ambiguous-disclosure test).
    assert flags["effective_category_id"] == "C003", flags
    assert flags["protected_disclosure_review"] == 1, flags
    assert flags["sensitive"] == 0 and flags["identity_hiding"] == 0, flags
    assert flags["status"] == "HUMAN_REVIEW", flags
    return case


def _queue_row(client, headers, gid, **params):
    response = client.get("/api/officer/queue", headers=headers, params=params)
    assert response.status_code == 200, response.text
    row = next(
        (item for item in response.json()["cases"] if item["grievance_id"] == gid),
        None,
    )
    return response, row


def test_priv1_priv2_s4_queue_masking_auditor_officer_regional_and_delegated(client):
    case = _create_s4(client)
    gid = case["gid"]
    auditor = create_test_staff(client, role="auditor")

    # PRIV-1: scoped auditor sees the masked marker, never text/location.
    response, row = _queue_row(client, auditor, gid)
    assert row is not None
    assert row["description_redacted"] == "[PROTECTED]"
    assert row["broad_location"] == "[PROTECTED]"
    assert AMBIGUOUS_PROBE not in response.text
    assert "Holdonlyloc42" not in response.text

    # PRIV-2 (non-delegated): officer/regional cannot read a protected
    # case at all, so neither queue leaks the text.
    officer = create_test_staff(
        client, role="officer", department=_department_for(client, "C003")
    )
    regional = create_test_staff(client, role="regional_admin")
    for headers in (officer, regional):
        resp, found = _queue_row(client, headers, gid)
        assert found is None
        assert AMBIGUOUS_PROBE not in resp.text
        assert "Holdonlyloc42" not in resp.text

    # PRIV-2 (delegated): delegated officer sees the row masked the same way.
    delegated = _delegated_officer(client, "C003")
    resp, found = _queue_row(client, delegated, gid)
    assert found is not None
    assert found["description_redacted"] == "[PROTECTED]"
    assert found["broad_location"] == "[PROTECTED]"
    assert AMBIGUOUS_PROBE not in resp.text
    assert "Holdonlyloc42" not in resp.text


def test_priv3_s4_delegated_workbench_withholds_broad_and_description(client):
    case = _create_s4(client)
    gid = case["gid"]
    delegated = _delegated_officer(client, "C003")

    response = client.get(
        f"/api/officer/grievances/{gid}/workbench", headers=delegated
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["protected"] is True
    assert body["description_redacted"] == "[PROTECTED]"
    assert body["broad_location"] == "[PROTECTED]"
    assert AMBIGUOUS_PROBE not in response.text
    assert "Holdonlyloc42" not in response.text


def test_priv4_s3_identity_markers_non_regression(client):
    text = "Synthetic unique report zephyrquill3 about water supply needs careful staff handling."
    case = _create_case(
        client,
        description=text,
        category_id="C017",
        broad_location="Identityloc3 locality",
    )
    gid = case["gid"]
    flags = _case_flags(client, gid)
    assert flags["sensitive"] == 1 and flags["identity_hiding"] == 1
    assert flags["protected_disclosure_review"] == 0

    auditor = create_test_staff(client, role="auditor")
    response, row = _queue_row(client, auditor, gid)
    assert row is not None
    # FR-3 literal marker: identity-hiding cases render [IDENTITY-PROTECTED]
    # on every staff surface, including the non-review queue branch.
    assert row["description_redacted"] == "[IDENTITY-PROTECTED]"
    assert row["broad_location"] == "[IDENTITY-PROTECTED]"
    assert "zephyrquill3" not in response.text
    assert "Identityloc3" not in response.text

    delegated = _delegated_officer(client, "C017")
    resp, found = _queue_row(client, delegated, gid)
    assert found is not None
    assert found["description_redacted"] == "[IDENTITY-PROTECTED]"
    assert found["broad_location"] == "[IDENTITY-PROTECTED]"
    assert "zephyrquill3" not in resp.text

    workbench = client.get(
        f"/api/officer/grievances/{gid}/workbench", headers=delegated
    )
    assert workbench.status_code == 200, workbench.text
    assert workbench.json()["description_redacted"] == "[IDENTITY-PROTECTED]"
    assert workbench.json()["broad_location"] == "[IDENTITY-PROTECTED]"
    assert "zephyrquill3" not in workbench.text
    assert "Identityloc3" not in workbench.text


def test_priv4_s2_sensitive_only_markers(client):
    text = "Synthetic unique report zephyrquill2 about water supply needs careful staff handling."
    case = _create_case(
        client,
        description=text,
        category_id="C017",
        broad_location="Sensitiveonlyloc2 locality",
    )
    gid = case["gid"]
    # No master category is sensitive-only (all sensitive categories also
    # hide identity); construct S2 by flipping the effective category's
    # identity flag in this isolated test DB after confirmation.
    with closing(connect(client.app.state.db_path)) as con:
        with con:
            con.execute(
                "UPDATE categories SET identity_hiding=0 WHERE category_id='C017'"
            )
    flags = _case_flags(client, gid)
    assert flags["sensitive"] == 1 and flags["identity_hiding"] == 0
    assert flags["protected_disclosure_review"] == 0

    auditor = create_test_staff(client, role="auditor")
    response, row = _queue_row(client, auditor, gid)
    assert row is not None
    assert row["description_redacted"] == "[PROTECTED]"
    assert row["broad_location"] == "[PROTECTED]"
    assert "zephyrquill2" not in response.text

    # Delegated reviewer queue + workbench previously leaked sensitive-only.
    delegated = _delegated_officer(client, "C017")
    resp, found = _queue_row(client, delegated, gid)
    assert found is not None
    assert found["description_redacted"] == "[PROTECTED]"
    assert found["broad_location"] == "[PROTECTED]"
    assert "zephyrquill2" not in resp.text
    assert "Sensitiveonlyloc2" not in resp.text

    workbench = client.get(
        f"/api/officer/grievances/{gid}/workbench", headers=delegated
    )
    assert workbench.status_code == 200, workbench.text
    assert workbench.json()["description_redacted"] == "[PROTECTED]"
    assert workbench.json()["broad_location"] == "[PROTECTED]"
    assert "zephyrquill2" not in workbench.text
    assert "Sensitiveonlyloc2" not in workbench.text


def test_priv5_search_oracle_masked_text_never_matches(client):
    case = _create_s4(client)
    gid = case["gid"]
    auditor = create_test_staff(client, role="auditor")
    delegated = _delegated_officer(client, "C003")

    for headers in (auditor, delegated):
        for probe in (AMBIGUOUS_PROBE, "Holdonlyloc42"):
            resp, row = _queue_row(client, headers, gid, search=probe)
            assert row is None, probe
        # ID matching is unchanged.
        resp, row = _queue_row(client, headers, gid, search=gid)
        assert row is not None

    # Caller-scoped grievance search surface.
    for probe in (AMBIGUOUS_PROBE, "Holdonlyloc42"):
        resp = client.get("/api/grievances/search", headers=auditor, params={"q": probe})
        assert resp.status_code == 200, resp.text
        assert gid not in {c["grievance_id"] for c in resp.json()["cases"]}
    resp = client.get(
        "/api/grievances/search", headers=auditor, params={"grievance_id": gid}
    )
    assert resp.status_code == 200, resp.text
    found, = resp.json()["cases"]
    assert found["description"] is None
    assert found["broad_location"] is None


def test_admin_grievances_broad_withheld_and_search_oracle(client):
    case = _create_s4(client)
    gid = case["gid"]
    routine = _create_case(
        client,
        description="Synthetic water supply leak zephyrquill1 routine report.",
        category_id="C003",
        broad_location="Routineloc1 locality",
    )
    # Delegated regional_admin exercises the governance serializer's
    # review-visible branch (non-delegated regional cannot read S4).
    grantor = create_test_staff(
        client, role="regional_admin", provisioning_roles=("regional_admin", "officer")
    )
    delegated_admin = create_test_staff(client, role="regional_admin")
    _grant_review(client, grantor, delegated_admin)

    listing = client.get("/api/admin/grievances", headers=delegated_admin)
    assert listing.status_code == 200, listing.text
    rows = {r["grievance_id"]: r for r in listing.json()["grievances"]}
    assert rows[gid]["description_redacted"] == "[PROTECTED]"
    assert rows[gid]["broad_location"] == "[PROTECTED]"
    assert AMBIGUOUS_PROBE not in listing.text
    assert "Holdonlyloc42" not in listing.text
    # Positive control: routine row keeps raw text/location for admin.
    assert rows[routine["gid"]]["broad_location"] == "Routineloc1 locality"

    for probe in (AMBIGUOUS_PROBE, "Holdonlyloc42"):
        resp = client.get(
            "/api/admin/grievances", headers=delegated_admin, params={"search": probe}
        )
        assert resp.status_code == 200, resp.text
        assert gid not in {r["grievance_id"] for r in resp.json()["grievances"]}
    resp = client.get(
        "/api/admin/grievances", headers=delegated_admin, params={"search": gid}
    )
    assert resp.status_code == 200, resp.text
    assert gid in {r["grievance_id"] for r in resp.json()["grievances"]}


def test_priv6_officer_and_auditor_audit_redact_s4(client):
    case = _create_s4(client)
    gid = case["gid"]
    auditor = create_test_staff(client, role="auditor")

    officer_audit = client.get("/api/officer/audit", headers=auditor)
    assert officer_audit.status_code == 200, officer_audit.text
    events = [e for e in officer_audit.json() if e["grievance_id"] == gid]
    assert events
    assert all(e["reason"] == "[REDACTED_PROTECTED_AUDIT_REASON]" for e in events)
    assert AMBIGUOUS_PROBE not in officer_audit.text
    assert "Holdonlyloc42" not in officer_audit.text

    auditor_audit = client.get(
        "/api/auditor/audit", headers=auditor, params={"grievance_id": gid}
    )
    assert auditor_audit.status_code == 200, auditor_audit.text
    events = auditor_audit.json()["events"]
    assert events
    assert all(e["reason"] == "[REDACTED_PROTECTED_AUDIT_REASON]" for e in events)
    assert AMBIGUOUS_PROBE not in auditor_audit.text
    assert "Holdonlyloc42" not in auditor_audit.text


def test_priv7_insights_and_sla_scan_exclude_masked(client):
    s4 = _create_s4(client)
    s3 = _create_case(
        client,
        description="Synthetic unique report zephyrquill7 about water supply needs careful handling.",
        category_id="C017",
        broad_location="Insightloc7 locality",
    )
    auditor = create_test_staff(client, role="auditor")
    resp = client.get("/api/officer/insights", headers=auditor)
    assert resp.status_code == 200, resp.text
    candidate_ids = {
        gid
        for group in resp.json()["incident_candidates"]
        for gid in group["grievance_ids"]
    }
    alert_ids = {a["grievance_id"] for a in resp.json()["sla_alerts"]}
    assert s4["gid"] not in candidate_ids | alert_ids
    assert s3["gid"] not in candidate_ids | alert_ids
    assert AMBIGUOUS_PROBE not in resp.text
    assert "zephyrquill7" not in resp.text

    regional = create_test_staff(client, role="regional_admin")
    scan = client.post(
        "/api/officer/sla/scan",
        headers=regional,
        params={"simulate_days_ahead": 15},
    )
    assert scan.status_code == 200, scan.text
    assert s4["gid"] not in {a["grievance_id"] for a in scan.json()["alerts"]}
    assert s3["gid"] not in {a["grievance_id"] for a in scan.json()["alerts"]}


def test_priv8_case_memory_and_agent_block_masked(client):
    case = _create_s4(client)
    gid = case["gid"]
    delegated = _delegated_officer(client, "C003")
    officer = create_test_staff(
        client, role="officer", department=_department_for(client, "C003")
    )
    regional = create_test_staff(client, role="regional_admin")
    auditor = create_test_staff(client, role="auditor")

    for headers in (officer, regional, auditor, delegated):
        resp = client.get(f"/api/officer/case-memory/{gid}", headers=headers)
        assert resp.status_code == 403, resp.text
        assert AMBIGUOUS_PROBE not in resp.text

    agent = client.post(
        "/api/agent/run",
        headers=delegated,
        json={"action": "get_case_status", "payload": {"grievance_id": gid}},
    )
    assert agent.status_code == 403, agent.text
    assert AMBIGUOUS_PROBE not in agent.text

    workbench = client.get(
        f"/api/officer/grievances/{gid}/workbench", headers=delegated
    )
    assert workbench.status_code == 200, workbench.text
    assert workbench.json()["case_memory"]["available"] is False


@pytest.mark.parametrize("shape", ["identity", "hold", "sensitive_only"])
def test_priv9_review_context_delegated_matrix(client, shape):
    if shape == "identity":
        text = "Synthetic unique report zephyrquill9 about water supply needs careful handling."
        case = _create_case(
            client,
            description=text,
            category_id="C017",
            broad_location="Ctxloc9 locality",
        )
        expected = "[IDENTITY-PROTECTED]"
        category = "C017"
    elif shape == "hold":
        text = AMBIGUOUS_TEXT
        case = _create_s4(client, broad_location="Ctxloc9hold locality")
        expected = "[PROTECTED]"
        category = "C003"
    else:
        text = "Synthetic unique report zephyrquill9 about water supply needs careful handling."
        case = _create_case(
            client,
            description=text,
            category_id="C017",
            broad_location="Ctxloc9sensitive locality",
        )
        # Construct sensitive-only (see module docstring for S2).
        with closing(connect(client.app.state.db_path)) as con:
            with con:
                con.execute(
                    "UPDATE categories SET identity_hiding=0 WHERE category_id='C017'"
                )
        expected = text
        category = "C017"

    gid = case["gid"]
    delegated = _delegated_officer(client, category)
    resp = client.get(f"/api/officer/grievances/{gid}/review", headers=delegated)
    assert resp.status_code == 200, resp.text
    assert resp.json()["description_redacted"] == expected
    assert resp.json()["identity_hidden"] is (shape == "identity")
    if shape != "sensitive_only":
        assert "zephyrquill9" not in resp.text
        assert AMBIGUOUS_PROBE not in resp.text
        assert "Ctxloc9" not in resp.text
    else:
        # FR-3 sole exception: sensitive-only redacted text is allowed here.
        assert "zephyrquill9" in resp.text


def test_priv10_validation_error_has_no_complaint_text_and_owner_unchanged(client):
    case = _create_s4(client)
    gid = case["gid"]
    wrong_citizen = register(client, "hf06a-wrong-actor")

    invalid = client.patch(
        f"/api/grievances/{gid}",
        headers=wrong_citizen,
        json={"unexpected_field": f"{AMBIGUOUS_TEXT} Holdonlyloc42"},
    )
    assert invalid.status_code == 422, invalid.text
    assert AMBIGUOUS_PROBE not in invalid.text
    assert "Holdonlyloc42" not in invalid.text
    assert "follows me home" not in invalid.text

    # Owner surface unchanged: tracking-token holder still sees own data.
    tracking = client.get(
        f"/api/grievances/{gid}", headers={"X-Citizen-Token": case["token"]}
    )
    assert tracking.status_code == 200, tracking.text
    assert tracking.json()["description_redacted"] == AMBIGUOUS_TEXT
    assert tracking.json()["broad_location"] == "Holdonlyloc42 locality"


def test_incident_group_legacy_protected_member_serializers(client):
    # Reviewer MAJOR-1: a legacy protected member inserted directly in DB
    # (bypassing current incident API guards) must never serialize raw
    # identity text/location or rationale, even for delegated reviewers.
    text = (
        "Synthetic unique report zephyrquillI about water supply "
        "needs careful staff handling."
    )
    case = _create_case(
        client,
        description=text,
        category_id="C017",
        broad_location="IncidentlocI locality",
    )
    gid = case["gid"]
    with closing(connect(client.app.state.db_path)) as con:
        with con:
            con.execute(
                "INSERT INTO incident_groups VALUES (?, 'OPEN', ?, ?)",
                ("INC-LEGACY-I", "Marker zephyrquillI rationale", "2026-01-01T00:00:00Z"),
            )
            con.execute(
                "INSERT INTO incident_members VALUES (?, ?)",
                ("INC-LEGACY-I", gid),
            )

    delegated = _delegated_officer(client, "C017")
    auditor = create_test_staff(client, role="auditor")

    delegated_view = client.get(
        "/api/incident-groups/INC-LEGACY-I", headers=delegated
    )
    assert delegated_view.status_code == 200, delegated_view.text
    member = delegated_view.json()["members"][0]
    assert member["description_redacted"] == "[IDENTITY-PROTECTED]"
    assert member["broad_location"] == "[IDENTITY-PROTECTED]"
    assert delegated_view.json()["rationale"] == (
        "[PROTECTED_INCIDENT_RATIONALE_WITHHELD]"
    )
    assert "zephyrquillI" not in delegated_view.text
    assert "IncidentlocI" not in delegated_view.text

    delegated_members = client.get(
        "/api/incident-members/INC-LEGACY-I", headers=delegated
    )
    assert delegated_members.status_code == 200, delegated_members.text
    member = delegated_members.json()["members"][0]
    assert member["description_redacted"] == "[IDENTITY-PROTECTED]"
    assert member["broad_location"] == "[IDENTITY-PROTECTED]"

    # Auditor (non-delegated) views unchanged: same withheld markers.
    for path in ("/api/incident-groups/INC-LEGACY-I", "/api/incident-members/INC-LEGACY-I"):
        view = client.get(path, headers=auditor)
        assert view.status_code == 200, view.text
        member = view.json()["members"][0]
        assert member["description_redacted"] == "[IDENTITY-PROTECTED]"
        assert member["broad_location"] == "[IDENTITY-PROTECTED]"
        assert "zephyrquillI" not in view.text
        assert "IncidentlocI" not in view.text
    auditor_group = client.get(
        "/api/incident-groups/INC-LEGACY-I", headers=auditor
    )
    assert auditor_group.json()["rationale"] == (
        "[PROTECTED_INCIDENT_RATIONALE_WITHHELD]"
    )


def test_s1_routine_visible_raw_and_s6_draft_invisible(client):
    routine_text = "Synthetic water supply leak zephyrquill1 routine report."
    routine = _create_case(
        client,
        description=routine_text,
        category_id="C003",
        broad_location="Routineloc1 locality",
    )
    draft = _create_case(
        client,
        description="Synthetic unconfirmed draft zephyrquill6 routine report.",
        category_id="C003",
        broad_location="Draftloc6 locality",
        confirm=False,
    )
    auditor = create_test_staff(client, role="auditor")
    officer = create_test_staff(
        client, role="officer", department=_department_for(client, "C003")
    )

    # S1: routine case renders raw (redacted) text/location on staff queues.
    for headers in (auditor, officer):
        resp, row = _queue_row(client, headers, routine["gid"])
        assert row is not None
        assert row["description_redacted"] == routine_text
        assert row["broad_location"] == "Routineloc1 locality"
        # S6: unconfirmed draft is invisible to staff queues/search.
        _, draft_row = _queue_row(client, headers, draft["gid"])
        assert draft_row is None
        assert "zephyrquill6" not in resp.text

    workbench = client.get(
        f"/api/officer/grievances/{routine['gid']}/workbench", headers=officer
    )
    assert workbench.status_code == 200, workbench.text
    assert workbench.json()["description_redacted"] == routine_text
    assert workbench.json()["broad_location"] == "Routineloc1 locality"

    search = client.get(
        "/api/grievances/search",
        headers=auditor,
        params={"grievance_id": draft["gid"]},
    )
    assert search.status_code == 200, search.text
    assert search.json()["pagination"]["total"] == 0

    regional = create_test_staff(client, role="regional_admin")
    admin_list = client.get("/api/admin/grievances", headers=regional)
    assert admin_list.status_code == 200, admin_list.text
    assert draft["gid"] not in {
        r["grievance_id"] for r in admin_list.json()["grievances"]
    }
