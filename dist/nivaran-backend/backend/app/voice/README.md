# M8 — Voice input boundary (implemented interface)

Nidhi-owned module: `backend/App/voice/transcribe.py`. Free, local, zero-cost. **No audio ever leaves the machine** — no external API, no cloud STT.

## What is implemented
- `VoiceTranscriber(model_size='small')` — lazy-loads `faster-whisper` (CPU, int8). Falls back honestly to `MODEL_UNAVAILABLE` / `MANUAL_FALLBACK` with **no fabricated transcript** when the model or dependency is missing.
- `transcribe(audio_path, language=None)` → `TranscriptionResult` with `status` (`OK` | `EMPTY_AUDIO` | `MODEL_UNAVAILABLE` | `ERROR`), `detected_language`, `avg_logprob` (transcription *uncertainty* only — never policy confidence), `needs_review=True`, and `real_call` (True only when the model actually ran).
- `safe_dict()` — audit-safe metadata that **excludes the transcript** (privacy).
- `to_intake_input(result, edited_text)` — the mandatory citizen review/edit boundary: requires non-empty edited text (raises `ValueError` otherwise), returns `IntakeInput` for M2. Audio → transcript → citizen review/edit → M2 intake.

## Frontend handoff — Arati
No backend HTTP route is implemented yet (`/api/voice/transcribe` is *planned* in `API_CONTRACT.md`, not built — Samruddhi owns routes). Client-side flow to prepare for when the route exists:
1. Record audio (explicit mic permission + honest notice), POST as multipart to a future `/api/voice/transcribe`.
2. Render the returned transcript in an **editable text field** (never submit raw transcript directly).
3. Show `detected_language`, uncertainty (`avg_logprob`), and `needs_review` as an uncertainty notice.
4. Submit the *edited* text to the existing draft flow. If status is `MODEL_UNAVAILABLE`/`ERROR`, show the manual-text fallback — do not present a failed transcription as success.

## Accessibility / read-back handoff — Shreya
- Always read back the transcript via screen reader and let the citizen correct it before submission.
- `needs_review=True` is the signal to keep the transcript editable and announce the uncertainty notice.
- Manual typed text is a first-class path (Saathi/offline notices): transcript review is optional, never a blocker to filing.
- Language display uses `detected_language`; Easy Mode should expose the transcript review as a simple "listen / edit / confirm" step.

## Verification & honest limitations
- `python test_m8_voice.py` → **14/14 PASS**: missing/empty audio, privacy, forced fallback (no fabricated transcript), edit boundary, typed-text fallback, typed transcript → M2 draft (`C010`).
- **Multilingual recognition accuracy UNVERIFIED** — there are **zero genuine speech fixtures** in the repo. Accurate English/Hindi/Marathi ASR proof requires authorized recordings that only Nidhi can supply. The interface, fallback, privacy boundaries and M2 handoff are verified; model accuracy is not claimed.
- `faster-whisper` 1.2.1 installed (free, local); model weights (~500MB `small`) download on first real use and are not bundled.
