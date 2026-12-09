# Local voice transcription

The FastAPI endpoint `POST /api/voice/transcribe` accepts consented audio
uploads for local Faster-Whisper transcription. It returns an editable
transcript for citizen review; it does not file or confirm a grievance.

## API behavior

- Requires explicit `consent=true`.
- Accepts language hints `en`, `hi`, `mr`, or `auto`.
- Supports WAV, MP3, M4A, WebM, OGG, and FLAC uploads, subject to API size and
  duration limits.
- Uses the cached local model configured by `NIVARAN_WHISPER_MODEL` (default
  `small`). No cloud transcription provider is used.
- On model failure or unavailable weights, it returns an explicit fallback
  status and an empty transcript; it does not fabricate successful output.
- Returned transcripts need review before being sent through the intake flow.

The audit trace records allowlisted status, language hint, whether genuine
inference ran, and timing; it does not include raw audio or transcript text.

## Verification and limitations

The backend tests cover endpoint consent, invalid audio, fallback behavior,
privacy-safe metadata, and the editable-text handoff. A controlled local
English smoke test verified genuine transcription execution. This does not
establish recognition accuracy. Nine consented human recordings (three each
in English, Hindi, and Marathi) and WER/CER evaluation remain pending.

Follow [`docs/HUMAN_VOICE_PROTOCOL.md`](../../../docs/HUMAN_VOICE_PROTOCOL.md)
before collecting any recordings. Human recordings and transcripts must stay
outside the repository.
