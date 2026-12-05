from contextlib import closing
import sqlite3
import hashlib
import io
import wave
from fastapi.testclient import TestClient

from app.main import create_app
from backend.tests.test_citizen_portal import BELAGAVI, make_draft, register


def test_private_versions_survive_restart(tmp_path):
    path = str(tmp_path / "private.db")
    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", ""))
        wav.writeframes(bytes(160))
    data = out.getvalue()
    files = {"file": ("recording.wav", data, "audio/wav")}
    with TestClient(create_app(path)) as client:
        owner = register(client, "audio-owner")
        stranger = register(client, "audio-stranger")
        gid = make_draft(client, owner, description="Synthetic evidence persistence case.", location=BELAGAVI)["grievance_id"]
        url = f"/api/private-evidence/cases/{gid}"
        assert client.post(url, headers=stranger, files=files).status_code == 403
        assert client.post(url, headers=owner, files={"file": ("bad.wav", b"invalid", "audio/wav")}).status_code == 415
        assert client.post(url, headers=owner, files={"file": ("../bad.wav", data, "audio/wav")}).status_code == 422
        with closing(sqlite3.connect(path)) as db:
            db.execute("""CREATE TRIGGER reject_test_ref BEFORE INSERT ON private_evidence_refs_v1
                BEGIN SELECT RAISE(ABORT,'synthetic failure'); END""")
        import pytest
        with pytest.raises(sqlite3.IntegrityError):
            client.post(url, headers=owner, files=files)
        with closing(sqlite3.connect(client.app.state.private_evidence_path)) as store:
            assert store.execute("SELECT count(*) FROM media_v1").fetchone()[0] == 0
        with closing(sqlite3.connect(path)) as db:
            db.execute("DROP TRIGGER reject_test_ref")
        first = client.post(url, headers=owner, files=files)
        assert first.status_code == 201, first.text
        eid = first.json()["evidence_id"]
        params = {"previous_id": eid, "expected_version": 1}
        assert client.post(url, headers=owner, files=files, params=params).json()["version"] == 2
        assert client.post(url, headers=owner, files=files, params=params).status_code == 409
    with TestClient(create_app(path)) as client:
        for version in (1, 2):
            url = f"/api/private-evidence/{eid}/versions/{version}"
            assert client.get(url, headers=owner).json()["sha256"] == hashlib.sha256(data).hexdigest()
            assert client.get(url, headers=owner, params={"download": True}).content == data
            assert client.get(url, headers=stranger, params={"download": True}).status_code == 403

        from backend.tests.auth_support import create_test_staff
        distant = create_test_staff(client, role="regional_admin", scope={"region_code":"27","district_code":"485"})
        assert client.get(url, headers=distant, params={"download":True}).status_code == 403
        with closing(sqlite3.connect(client.app.state.private_evidence_path)) as store:
            store.execute("UPDATE media_v1 SET content=? WHERE evidence_id=? AND version=2", (b"corrupt",eid))
            store.commit()
        assert client.get(url, headers=owner, params={"download":True}).status_code == 500


def test_private_image_and_pdf_evidence_are_signature_validated(tmp_path):
    path = str(tmp_path / "formats.db")
    png = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + b"\x00" * 32
    pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF"
    with TestClient(create_app(path)) as client:
        owner = register(client, "format-owner")
        gid = make_draft(
            client,
            owner,
            description="Synthetic evidence format case.",
            location=BELAGAVI,
        )["grievance_id"]
        url = f"/api/private-evidence/cases/{gid}"
        png_upload = client.post(
            url,
            headers=owner,
            files={"file": ("repair.png", png, "image/png")},
        )
        assert png_upload.status_code == 201, png_upload.text
        pdf_upload = client.post(
            url,
            headers=owner,
            files={"file": ("repair.pdf", pdf, "application/pdf")},
        )
        assert pdf_upload.status_code == 201, pdf_upload.text
        eid = pdf_upload.json()["evidence_id"]
        downloaded = client.get(
            f"/api/private-evidence/{eid}/versions/1",
            headers=owner,
            params={"download": True},
        )
        assert downloaded.status_code == 200
        assert downloaded.headers["content-type"].startswith("application/pdf")
        assert client.post(
            url,
            headers=owner,
            files={"file": ("fake.png", b"not-a-png", "image/png")},
        ).status_code == 415
