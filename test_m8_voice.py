"""M8 voice interface tests — honest fallback + M2 handoff.

No genuine speech fixtures exist in the repo (a human-dependent blocker). These
tests verify the interface contract, privacy safety, and the transcript → M2
handoff using a clearly-labelled synthetic silent WAV. They do NOT claim
multilingual recognition accuracy.
"""
import io
import os
import sys
import tempfile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.voice.transcribe import VoiceTranscriber, TranscriptionResult, to_intake_input

PASS = 0
FAIL = 0


def check(label, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  [PASS] {label}" + (f" — {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  [FAIL] {label}" + (f" — {detail}" if detail else ""))


def make_silent_wav(path):
    """Create a clearly-labelled synthetic silent WAV (NOT real speech)."""
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 16000)  # 1 second of silence


print("=" * 70)
print("M8 VOICE INTERFACE — CONTRACT & FALLBACK TESTS (no genuine speech fixtures)")
print("=" * 70)

tmpdir = tempfile.mkdtemp(prefix="nivaran-m8-")
wav_path = os.path.join(tmpdir, "synthetic_silence.wav")
make_silent_wav(wav_path)

# 1. Missing file → honest error, no fabrication
print("\n### Missing / empty audio handling ###")
tr = VoiceTranscriber()
missing = tr.transcribe(os.path.join(tmpdir, "nope.wav"))
check("Missing file → no fabricated transcript", missing.transcript == "" and missing.real_call is False)
check("Missing file → ERROR status", missing.status == "ERROR", missing.status)

empty_path = os.path.join(tmpdir, "empty.wav")
open(empty_path, "wb").close()
empty = tr.transcribe(empty_path)
check("Empty file → EMPTY_AUDIO", empty.status == "EMPTY_AUDIO", empty.status)
check("Empty file → no real call", empty.real_call is False)

# 2. Safe dict never leaks transcript
print("\n### Privacy: safe_dict excludes transcript ###")
demo = TranscriptionResult(transcript="SECRET PII TEXT", detected_language="hi",
                           real_call=True, source="faster-whisper:small", status="OK")
check("safe_dict excludes transcript", "SECRET PII TEXT" not in str(demo.safe_dict()))
check("safe_dict keeps metadata", demo.safe_dict()["detected_language"] == "hi")

# 3. Fallback path → explicit, not fabricated. Force it deterministically so the
# test never downloads a multi-hundred-MB model. Real multilingual ASR accuracy
# proof requires genuine recordings from Nidhi (documented blocker).
print("\n### Fallback when ASR model unavailable (forced, no model download) ###")
tr._get_model = lambda: None
tr._load_error = "faster_whisper forced unavailable in test"
result = tr.transcribe(wav_path)
print("  status:", result.status, "| source:", result.source, "| real_call:", result.real_call)
check("Model unavailable → explicit status", result.status == "MODEL_UNAVAILABLE", result.status)
check("Model unavailable → no transcript fabricated", result.transcript == "" and result.real_call is False)
check("Model unavailable → manual fallback source", result.source == "MANUAL_FALLBACK")

# 4. to_intake_input requires edited text
print("\n### Citizen review/edit boundary ###")
try:
    to_intake_input(result, "   ")
    check("Empty edited transcript rejected", False, "no exception raised")
except ValueError as exc:
    check("Empty edited transcript rejected", True, str(exc))

if result.transcript:
    edited = "The water supply pipe is leaking near the school"
    intake = to_intake_input(result, edited)
    check("Edited transcript → M2 IntakeInput", intake.raw_description == edited)
    check("Detected language passed as hint", intake.language_hints == result.detected_language)
else:
    # Manual fallback: citizen types text; still flows into M2.
    manual = TranscriptionResult(transcript="", detected_language="en", real_call=False,
                                 source="MANUAL_FALLBACK", status="MODEL_UNAVAILABLE")
    typed = "Water supply pipe leaking on the main road in Hadgaon"
    intake = to_intake_input(manual, typed)
    check("Manual typed text → M2 IntakeInput", intake.raw_description == typed)
    check("Manual fallback keeps needs_review", manual.needs_review is True)

# 5. End-to-end: manual transcript → M2 draft → graph confirmation boundary
print("\n### Handoff: typed transcript → M2 draft ###")
from app.intake.service import IntakeService
draft = IntakeService(k=3).build_structured_draft(
    to_intake_input(manual if not result.transcript else result,
                    "Exposed electric wire near our school")
)
check("Voice-sourced text reaches M2 classifier", bool(draft.get("candidate_category_id")),
      str(draft.get("candidate_category_id")))
check("M2 draft preserves review requirement", "open_questions" in draft)

import shutil
shutil.rmtree(tmpdir, ignore_errors=True)

print("\n" + "=" * 70)
print(f"RESULT: {PASS} passed, {FAIL} failed")
print("NOTE: multilingual recognition accuracy UNVERIFIED — genuine speech fixtures required from Nidhi.")
print("=" * 70)
sys.exit(1 if FAIL else 0)
