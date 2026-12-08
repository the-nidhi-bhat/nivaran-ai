from contextlib import closing
import sqlite3
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.db import connect, atomic_transaction
from app.trust_certificates import record_ai_decision
from backend.tests.test_citizen_portal import register, make_draft


def test_certificates_and_advisory_decision(tmp_path):
    path = str(tmp_path / "trust.db")
    with TestClient(create_app(path)) as client:
        owner = register(client, "trust-owner")
        other = register(client, "trust-other")
        gid = make_draft(client, owner, description="Synthetic decision reporting case.")["grievance_id"]
        with closing(connect(path, isolation_level=None)) as con:
            with atomic_transaction(con):
                record_ai_decision(con, gid, str(uuid4()), "local-test", .8, [], "denied", "skipped", "HUMAN_REVIEW")
            with pytest.raises(sqlite3.IntegrityError):
                con.execute("DELETE FROM trust_certificates_v1")
        url = "/api/trust/cases/" + gid
        assert client.get(url, headers=other).status_code == 403
        trail = client.get(url, headers=owner).json()
        assert trail["chain_valid"] and len(trail["events"]) == 2
        assert trail["events"][-1]["advisory_decision"]["authorization"] == "denied"
