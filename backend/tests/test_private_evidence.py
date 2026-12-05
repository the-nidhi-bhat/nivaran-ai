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
