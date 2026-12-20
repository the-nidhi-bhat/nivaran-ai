import io
import json
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace
import wave
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.voice.transcribe import VoiceTranscriber
from backend.tests.auth_support import attach_test_case_scope, create_test_staff


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('HF_HUB_OFFLINE', '1')
    app = create_app(str(tmp_path / 'test.sqlite3'))
    with TestClient(app) as c:
        c.admin_headers = create_test_staff(c)
        yield c


def make_wav_bytes(duration_s=0.5, sr=16000):
    buf = io.BytesIO()
    nframes = int(duration_s * sr)
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(b'\x00\x00' * nframes)
    return buf.getvalue()


def test_intake_draft_returns_structured_recommendation_no_submit(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    trace_dir = tmp_path / 'traces'
    monkeypatch.setenv('NIVARAN_TRACE_DIR', str(trace_dir))
    complaint = 'Water pipe leaking near main road for three days'
    r = client.post('/api/intake/draft', json={
        'description': complaint,
        'broad_location': 'Hadgaon',
        'language': 'en',
        'request_id': 'req-aaaaaaaa',
        'request_secret': 'secret-aaaaaaaaaaaaaaaa',
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert data['submitted'] is False
    assert data['status'] == 'DRAFT_RECOMMENDATION'
    assert 'structured_extraction' in data
    assert 'category_suggestion' in data
    assert 'missing_fields' in data
    assert 'open_questions' in data
    assert 'editable_draft' in data
    assert 'retrieval_evidence' in data
    assert 'request_secret' not in str(data)
    # Citizen intake executes the real graph server-side, pauses before
    # confirmation and never files from this endpoint.
    graph = data['graph_execution']
    assert graph['engine'] == 'langgraph'
    assert graph['real_execution'] is True
    assert graph['submitted'] is False
    assert 'citizen_confirmation' in graph['paused_at']
    assert 'request_secret' not in str(graph)
    trace_content = (trace_dir / 'nivaran_trace.jsonl').read_text(encoding='utf-8')
    trace_events = [json.loads(line)['event'] for line in trace_content.splitlines()]
    assert 'intake_recommendation' in trace_events
    assert 'retrieval_search' in trace_events
    assert 'graph_transition' in trace_events
    assert 'agent_graph_run' in trace_events
    assert complaint not in trace_content
    assert 'request_secret' not in trace_content
    # no grievance created
    assert 'grievance_id' not in data
    with sqlite3.connect(client.app.state.db_path) as db:
        for table in ('grievances', 'work_orders', 'notifications', 'closure_contracts'):
            assert db.execute(f'SELECT COUNT(*) FROM {table}').fetchone() == (0,), table


def test_verified_citizen_confirmation_resumes_linked_graph_without_duplicate_case(client, tmp_path, monkeypatch):
    trace_dir = tmp_path / 'traces'
    monkeypatch.setenv('NIVARAN_TRACE_DIR', str(trace_dir))
    description = 'Water pipe leaking near main road in Hadgaon for three days'
    intake = client.post('/api/intake/draft', json={
        'description': description,
        'broad_location': 'Hadgaon',
        'language': 'en',
    })
    assert intake.status_code == 200, intake.text
    thread_id = intake.json()['graph_execution']['thread_id']

    mismatched = client.post('/api/grievances', json={
        'description': 'A different complaint with enough text to pass validation',
        'category_id': 'C003',
        'broad_location': 'Hadgaon',
        'workflow_thread_id': thread_id,
    })
    assert mismatched.status_code == 409

    draft = client.post('/api/grievances', json={
        'description': description,
        'category_id': 'C003',
        'broad_location': 'Hadgaon',
        'workflow_thread_id': thread_id,
    })
    assert draft.status_code == 201, draft.text
    grievance = draft.json()
    confirmed = client.post(
        f"/api/grievances/{grievance['grievance_id']}/confirm",
        json={'citizen_token': grievance['citizen_token']},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()['workflow_execution']['status'] == 'COMPLETED'
    assert 'citizen_confirmation' in confirmed.json()['workflow_execution']['audit_nodes']
    trace_content = (trace_dir / 'nivaran_trace.jsonl').read_text(encoding='utf-8')
    trace_events = [json.loads(line)['event'] for line in trace_content.splitlines()]
    assert 'policy_evaluation' in trace_events
    assert 'graph_transition' in trace_events
    assert 'http_operation' in trace_events

    with sqlite3.connect(client.app.state.db_path) as db:
        assert db.execute('SELECT COUNT(*) FROM grievances').fetchone()[0] == 1
        assert db.execute('SELECT COUNT(*) FROM work_orders').fetchone()[0] == 0


def test_intake_clarify_applies_clarification(client):
    r = client.post('/api/intake/clarify', json={
        'description': 'Water problem in our area',
        'clarification_response': 'Broken drinking water pipeline near school in Hadgaon',
        'broad_location': 'Hadgaon',
        'language': 'en',
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert data['submitted'] is False
    assert data.get('clarification_applied') is True
    assert 'editable_draft' in data


def test_case_memory_has_semantic_metadata_and_safe_shape(client, tmp_path, monkeypatch):
    trace_dir = tmp_path / 'traces'
    monkeypatch.setenv('NIVARAN_TRACE_DIR', str(trace_dir))
    # create and confirm a routine grievance
    g = client.post('/api/grievances', json={
        'description': 'Streetlight not working near the main road for three days.',
        'category_id': 'C003', 'broad_location': 'Bhokar'
    }).json()
    gid = g['grievance_id']
    attach_test_case_scope(client, gid)
    c = client.post(f'/api/grievances/{gid}/confirm', json={'citizen_token': g['citizen_token']})
    assert c.status_code == 200
    r = client.get(f'/api/officer/case-memory/{gid}', headers=client.admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data['grievance_id'] == gid
    assert data['retrieval_mode'] in ('LEXICAL_BASELINE_NOT_VECTOR_RAG', 'SEMANTIC_RAG')
    assert isinstance(data.get('is_semantic_rag'), bool)
    assert 'retrieval_status' in data
    assert 'model' in data
    assert 'fallback_reason' in data
    assert 'stats' in data
    assert isinstance(data.get('supporting_cases'), list)
    for sc in data['supporting_cases']:
        assert 'historical_grievance_id' in sc
        assert 'score' in sc
        assert 'basis' in sc
        assert 'retrieval_explanation' in sc
        assert 'complaint_text' not in sc
        assert 'description_private' not in sc

    agent = client.post('/api/agent/run', headers=client.admin_headers, json={
        'action': 'get_case_status',
        'payload': {'grievance_id': gid},
    })
    assert agent.status_code == 200, agent.text
    agent_data = agent.json()
    assert agent_data['retrieval_mode'] in (
        'LEXICAL_BASELINE_NOT_VECTOR_RAG',
        'SEMANTIC_RAG',
    )
    assert agent_data['ranking_method'] in ('bm25', 'reciprocal_rank_fusion')
    assert all(
        'complaint_text' not in item and 'resolution_text' not in item
        for item in agent_data['supporting_cases']
    )
    trace_records = [
        json.loads(line)
        for line in (trace_dir / 'nivaran_trace.jsonl').read_text(encoding='utf-8').splitlines()
    ]
    assert any(
        record['event'] == 'authorization'
        and record.get('authorization_outcome') == 'allowed'
        and record.get('tool_name') == 'case_memory.read'
        for record in trace_records
    )
    assert any(
        record['event'] == 'http_operation'
        and record.get('component') == 'agent_tool'
        and record.get('tool_name') == 'get_case_status'
        and record.get('tool_status') == 'HTTP_200'
        for record in trace_records
    )


def test_case_memory_protected_still_403(client):
    g = client.post('/api/grievances', json={
        'description': 'Sensitive harassment complaint with private details.',
        'category_id': 'C017', 'broad_location': 'Demo Taluka'
    }).json()
    attach_test_case_scope(client, g['grievance_id'])
    gid = g['grievance_id']
    client.post(f'/api/grievances/{gid}/confirm', json={'citizen_token': g['citizen_token']})
    r = client.get(f'/api/officer/case-memory/{gid}', headers=client.admin_headers)
    assert r.status_code == 403


def test_agent_graph_run_requires_authenticated_session(client):
    r = client.post('/api/agent/graph/run', json={'description': 'Water leak in Hadgaon'})
    assert r.status_code == 401


def test_agent_converse_uses_category_master_policy(client, monkeypatch):
    from app.llm.adapter import LLMResult

    class SuggestedCategoryAdapter:
        def analyze_grievance(self, description, language, broad_location):
            return LLMResult(
                ok=True,
                real_call=False,
                provider='none',
                model_id='none',
                mode='deterministic_fallback',
                latency_ms=0,
                structured={'category_id': 'C017'},
            )

    monkeypatch.setattr('app.llm.get_llm_adapter', lambda: SuggestedCategoryAdapter())
    response = client.post(
        '/api/agent/converse',
        headers=client.admin_headers,
        json={'description': 'Synthetic protected-category advisory test'},
    )
    assert response.status_code == 200, response.text
    policy = response.json()['policy_decision']
    assert policy['category_id'] == 'C017'
    assert policy['is_protected'] is True
    assert policy['human_review_required'] is True


def test_agent_graph_run_returns_safe_structure(client):
    r = client.post('/api/agent/graph/run', headers=client.admin_headers, json={
        'description': 'Water pipe leaking near main road in Hadgaon for three days',
        'broad_location': 'Hadgaon',
        'language': 'en',
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert data['status'] == 'OK'
    assert 'final_state' in data
    assert 'audit_trace' in data
    assert 'thread_id' in data
    # without confirmation event, should not claim resumed filing
    assert data.get('resumed') in (False, None)

    restored = client.post('/api/agent/graph/run', headers=client.admin_headers, json={
        'description': 'Water pipe leaking near main road in Hadgaon for three days',
        'broad_location': 'Hadgaon',
        'language': 'en',
        'thread_id': data['thread_id'],
    })
    assert restored.status_code == 200, restored.text
    assert restored.json()['restored'] is True
    assert restored.json()['audit_trace'] == data['audit_trace']

    changed = client.post('/api/agent/graph/run', headers=client.admin_headers, json={
        'description': 'A different complaint with enough text to pass validation',
        'broad_location': 'Hadgaon',
        'language': 'en',
        'thread_id': data['thread_id'],
    })
    assert changed.status_code == 409

    from app.agents.langgraph_orchestration import WorkflowAccessDenied, run_graph

    with pytest.raises(WorkflowAccessDenied):
        run_graph(
            'Water pipe leaking near main road in Hadgaon for three days',
            broad_location='Hadgaon',
            actor_user_id=-1,
            db_path=str(client.app.state.db_path),
            thread_id=data['thread_id'],
        )

    request = {
        'description': 'Water pipe leaking in Hadgaon',
        'confirmation_event': {'confirmed': True, 'authenticated': True, 'actor': 'citizen'},
    }
    assert client.post('/api/agent/graph/run', headers=client.admin_headers, json=request).status_code == 403
    with sqlite3.connect(client.app.state.db_path) as db:
        assert db.execute('SELECT COUNT(*) FROM grievances').fetchone() == (0,)
        assert db.execute('SELECT COUNT(*) FROM checkpoints').fetchone()[0] > 0


def test_voice_transcribe_requires_consent(client):
    wav = make_wav_bytes()
    r = client.post('/api/voice/transcribe', files={'audio': ('test.wav', wav, 'audio/wav')}, data={'consent': 'false', 'language': 'en'})
    assert r.status_code == 422


def test_voice_transcribe_rejects_bad_format(client):
    r = client.post('/api/voice/transcribe', files={'audio': ('test.txt', b'hello', 'text/plain')}, data={'consent': 'true', 'language': 'en'})
    assert r.status_code == 422


def test_voice_transcribe_missing_local_model_uses_manual_fallback(client, tmp_path, monkeypatch):
    monkeypatch.setenv('NIVARAN_WHISPER_MODEL', str(tmp_path / 'missing-model'))
    wav = make_wav_bytes(duration_s=0.2)
    r = client.post('/api/voice/transcribe', files={'audio': ('test.wav', wav, 'audio/wav')}, data={'consent': 'true', 'language': 'en'})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data['needs_review'] is True
    assert data['submitted'] is False
    assert 'transcript' in data
    assert 'editable_transcript' in data
    assert 'status' in data
    assert 'real_call' in data
    assert data['real_call'] is False
    assert data['transcript'] == ''
    assert data['status'] == 'MODEL_UNAVAILABLE'


def test_voice_transcriber_uses_cache_only_model_path(tmp_path, monkeypatch):
    import huggingface_hub

    snapshot = tmp_path / 'snapshot'
    snapshot.mkdir()
    captured = {}

    class FakeWhisperModel:
        def __init__(self, model_path, **kwargs):
            captured.update(model_path=model_path, **kwargs)

    def cached_snapshot(**kwargs):
        captured.update(kwargs)
        return str(snapshot)

    monkeypatch.setitem(
        sys.modules,
        'faster_whisper',
        SimpleNamespace(WhisperModel=FakeWhisperModel),
    )
    monkeypatch.setattr(huggingface_hub, 'snapshot_download', cached_snapshot)

    model = VoiceTranscriber(model_size='small')._get_model()

    assert isinstance(model, FakeWhisperModel)
    assert captured['repo_id'] == 'Systran/faster-whisper-small'
    assert captured['local_files_only'] is True
    assert captured['model_path'] == str(snapshot)
    assert captured['device'] == 'cpu'
    assert captured['compute_type'] == 'int8'
    assert captured['cpu_threads'] == 2
    assert captured['num_workers'] == 1
    assert captured['local_files_only'] is True


def test_voice_transcriber_uses_required_files_from_incomplete_cached_snapshot(tmp_path, monkeypatch):
    import huggingface_hub
    from huggingface_hub.errors import IncompleteSnapshotError

    snapshot = tmp_path / 'snapshot'
    snapshot.mkdir()
    required = ('config.json', 'model.bin', 'tokenizer.json', 'vocabulary.txt')
    for name in required:
        (snapshot / name).write_text('cached', encoding='utf-8')
    captured = {}

    class FakeWhisperModel:
        def __init__(self, model_path, **kwargs):
            captured['model_path'] = model_path
            captured['kwargs'] = kwargs

    def incomplete_snapshot(**kwargs):
        raise IncompleteSnapshotError('snapshot metadata incomplete', str(snapshot))

    def cached_file(repo_id, filename, *, repo_type):
        assert repo_id == 'Systran/faster-whisper-small'
        assert repo_type == 'model'
        return str(snapshot / filename) if filename in required else None

    monkeypatch.setitem(
        sys.modules,
        'faster_whisper',
        SimpleNamespace(WhisperModel=FakeWhisperModel),
    )
    monkeypatch.setattr(huggingface_hub, 'snapshot_download', incomplete_snapshot)
    monkeypatch.setattr(huggingface_hub, 'try_to_load_from_cache', cached_file)

    model = VoiceTranscriber(model_size='small')._get_model()

    assert isinstance(model, FakeWhisperModel)
    assert Path(captured['model_path']) == snapshot


def test_voice_trace_contains_metadata_only(client, tmp_path, monkeypatch):
    trace_dir = tmp_path / 'traces'
    monkeypatch.setenv('NIVARAN_TRACE_DIR', str(trace_dir))
    monkeypatch.setenv('NIVARAN_WHISPER_MODEL', str(tmp_path / 'missing-model'))
    response = client.post(
        '/api/voice/transcribe',
        files={'audio': ('test.wav', make_wav_bytes(duration_s=0.2), 'audio/wav')},
        data={'consent': 'true', 'language': 'mr'},
    )
    assert response.status_code == 200, response.text

    records = [
        json.loads(line)
        for line in (trace_dir / 'nivaran_trace.jsonl').read_text(encoding='utf-8').splitlines()
    ]
    voice_record = next(record for record in records if record['event'] == 'voice_transcription')
    operation_record = next(record for record in records if record['event'] == 'http_operation')
    assert voice_record['real_call'] is False
    assert voice_record['fallback_used'] is True
    assert voice_record['language_hint'] == 'mr'
    assert voice_record['consent'] is True
    assert operation_record['tool_status'] == 'HTTP_200'
    assert all('transcript' not in record for record in records)


def test_agent_tool_outcome_trace_does_not_log_request_payload(client, tmp_path, monkeypatch):
    trace_dir = tmp_path / 'traces'
    monkeypatch.setenv('NIVARAN_TRACE_DIR', str(trace_dir))
    private_marker = 'citizen-private-description 9876543210'
    response = client.post('/api/agent/run', json={
        'action': 'get_case_status',
        'payload': {'description': private_marker},
    })
    assert response.status_code == 401

    content = (trace_dir / 'nivaran_trace.jsonl').read_text(encoding='utf-8')
    records = [json.loads(line) for line in content.splitlines()]
    tool_record = next(
        record for record in records
        if record['event'] == 'http_operation' and record.get('component') == 'agent_tool'
    )
    assert tool_record['tool_name'] == 'get_case_status'
    assert tool_record['tool_status'] == 'HTTP_401'
    assert private_marker not in content
    assert '9876543210' not in content


def test_agent_case_scope_denial_is_traced_without_case_data(client, tmp_path, monkeypatch):
    trace_dir = tmp_path / 'traces'
    monkeypatch.setenv('NIVARAN_TRACE_DIR', str(trace_dir))
    complaint = 'Unresolved location complaint with private marker 9876543210'
    draft = client.post('/api/grievances', json={
        'description': complaint,
        'category_id': 'C003',
        'broad_location': 'Unverified location',
    })
    assert draft.status_code == 201, draft.text
    gid = draft.json()['grievance_id']
    confirmation = client.post(
        f'/api/grievances/{gid}/confirm',
        json={'citizen_token': draft.json()['citizen_token']},
    )
    assert confirmation.status_code == 200

    denied = client.post('/api/agent/run', headers=client.admin_headers, json={
        'action': 'get_case_status',
        'payload': {'grievance_id': gid},
    })
    assert denied.status_code == 403

    content = (trace_dir / 'nivaran_trace.jsonl').read_text(encoding='utf-8')
    records = [json.loads(line) for line in content.splitlines()]
    denial = next(
        record for record in records
        if record['event'] == 'authorization'
        and record.get('authorization_outcome') == 'denied'
    )
    assert denial['tool_name'] == 'case_memory.read'
    assert 'grievance_id' not in denial
    assert complaint not in content
    assert '9876543210' not in content


def test_intake_missing_location_is_not_supplied_to_graph(client, monkeypatch):
    from app.agents import langgraph_orchestration as graph
    observed = []
    def observe(description, **kwargs):
        observed.append(kwargs["broad_location"])
        return {"editable_draft": {"normalized_description": description}}
    monkeypatch.setattr(graph, "run_graph", observe)
    response = client.post("/api/intake/draft", json={"description": "Water supply stopped yesterday."})
    assert response.status_code == 200
    assert observed == [""]
    assert "broad_location" in response.json()["missing_fields"]


def test_llm_category_advice_cannot_replace_deterministic_candidate(monkeypatch):
    from app import llm
    from app.agents.langgraph_orchestration import intake_node

    monkeypatch.setenv("NIVARAN_USE_E5", "0")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")

    class AdvisoryAdapter:
        def analyze_grievance(self, *args, **kwargs):
            return SimpleNamespace(
                mode="llm_inference",
                real_call=True,
                provider="local",
                model_id="test-advisory",
                latency_ms=1,
                structured={"category_id": "C017", "confidence": 0.99},
                error=None,
                ok=True,
                category_output_status="valid",
            )

    monkeypatch.setattr(llm, "get_llm_adapter", lambda: AdvisoryAdapter())
    update = intake_node({
        "raw_description": "A blue square feels unusually quiet.",
        "language": "en",
        "broad_location": "",
    })

    assert update["draft"]["llm_suggested_category_id"] == "C017"
    assert update["candidate_category_id"] is None
    assert update["effective_category_id"] is None


def test_voice_local_directory_reuses_weights_without_reusing_language(client, tmp_path, monkeypatch):
    monkeypatch.delenv("NIVARAN_INDIC_MODEL_DIR", raising=False)
    loaded, languages = [], []

    class LocalModel:
        def __init__(self, model_path, **options):
            assert options["local_files_only"]
            loaded.append(model_path)

        def transcribe(self, audio_path, *, language, **options):
            if language == "mr":
                assert "मराठीत" in options["initial_prompt"]
                assert options["condition_on_previous_text"] is False
            else:
                assert "initial_prompt" not in options
            languages.append(language)
            return [SimpleNamespace(text=language)], SimpleNamespace(language=language)

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=LocalModel))
    monkeypatch.setenv("NIVARAN_WHISPER_MODEL", str(tmp_path))
    for language in ("hi", "mr", "en"):
        response = client.post(
            "/api/voice/transcribe",
            files={"audio": ("speech.wav", make_wav_bytes(duration_s=0.2), "audio/wav")},
            data={"consent": "true", "language": language},
        )
        assert response.status_code == 200
        result = response.json()
        assert result["source"] == "faster-whisper:local"
        assert result["editable_transcript"] == language
        assert result["submitted"] is False and result["needs_review"] is True
    assert loaded == [str(tmp_path.resolve())]
    assert languages == ["hi", "mr", "en"]


def test_voice_indic_routes_only_explicit_hindi_and_marathi(client, tmp_path, monkeypatch):
    from app.voice import indic

    loaded = []

    class LocalIndic:
        def __init__(self, root):
            loaded.append(root)

        def transcribe(self, path, language):
            return {"hi": "सड़क", "mr": "रस्ता"}[language]

    class EnglishModel:
        def transcribe(self, path, **options):
            assert options["language"] == "en"
            return [SimpleNamespace(text="road")], SimpleNamespace(language="en")

    monkeypatch.setattr(indic, "IndicRecognizer", LocalIndic)
    monkeypatch.setattr(VoiceTranscriber, "_get_model", lambda self: EnglishModel())
    monkeypatch.setenv("NIVARAN_INDIC_MODEL_DIR", str(tmp_path))
    for language, expected in (("hi", "सड़क"), ("en", "road"), ("mr", "रस्ता")):
        response = client.post(
            "/api/voice/transcribe",
            files={"audio": ("speech.wav", make_wav_bytes(duration_s=0.2), "audio/wav")},
            data={"consent": "true", "language": language},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["editable_transcript"] == expected
        assert data["source"].startswith("faster-whisper:" if language == "en" else "indicconformer:")
        assert data["needs_review"] and not data["submitted"]
    assert loaded == [tmp_path]


def test_voice_indic_invalid_weights_fail_closed(tmp_path):
    (tmp_path / "encoder_int8.onnx").write_bytes(b"corrupt")
    audio = tmp_path / "clip.wav"
    audio.write_bytes(make_wav_bytes(duration_s=0.2))
    result = VoiceTranscriber(indic_dir=str(tmp_path)).transcribe(audio, language="mr")
    assert result.status == "MODEL_UNAVAILABLE" and not result.real_call
    assert not result.transcript and str(tmp_path) not in str(result.safe_dict())


def test_voice_ctc_blank_separates_repeated_tokens():
    from app.voice.indic import decode_ctc

    assert decode_ctc([0, 1, 1, 2, 2, 3, 2, 1, 3], ["<unk>", "▁का", "ल", "|"]) == "कालल का"
