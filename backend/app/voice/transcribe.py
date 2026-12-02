"""M8 — Privacy-safe, local speech-to-text interface for prerecorded audio.

Contract (Nidhi-owned voice boundary):

    audio → VoiceTranscriber.transcribe(path) → TranscriptionResult
          → citizen review/edit → to_intake_input(edited_text) → M2 IntakeService

Hard rules:
* No audio is ever sent to an external/hosted API. The optional ``faster-whisper``
  engine runs fully local (CTranslate2). If it is not installed, the module
  degrades to an explicit MANUAL_FALLBACK — never a fabricated transcript.
* The transcript is ALWAYS editable by the citizen before it reaches M2.
* Transcription uncertainty is recorded; it is NOT treated as calibrated policy
  confidence and never authorizes any backend action.
* ``real_call`` is True only when an actual local ASR model produced the text.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass
class TranscriptionResult:
    """Honest result of a transcription attempt."""

    transcript: str
    detected_language: Optional[str]
    real_call: bool
    source: str                       # "faster-whisper:<model>" | "MANUAL_FALLBACK"
    status: str                       # OK | EMPTY_AUDIO | MODEL_UNAVAILABLE | ERROR
    avg_logprob: Optional[float] = None   # ASR uncertainty (not policy confidence)
    needs_review: bool = True         # citizen review/edit is always required
    error: Optional[str] = None
    detail: Dict[str, Any] = field(default_factory=dict)

    def safe_dict(self) -> Dict[str, Any]:
        """Audit-safe view: transcript may contain PII, so exclude it here."""
        return {
            "detected_language": self.detected_language,
            "real_call": self.real_call,
            "source": self.source,
            "status": self.status,
            "avg_logprob": self.avg_logprob,
            "needs_review": self.needs_review,
            "error": self.error,
        }


class VoiceTranscriber:
    """Local-only ASR wrapper with an explicit, non-fabricating fallback."""

    def __init__(self, model_size: str = "small") -> None:
        self.model_size = model_size
        self._model = None
        self._load_error: Optional[str] = None

    def _get_model(self):
        """Lazily load the local model. Returns None with a recorded reason."""
        if self._model is not None:
            return self._model
        if self._load_error is not None:
            return None
        try:
            from faster_whisper import WhisperModel
        except Exception as exc:
            self._load_error = f"faster_whisper unavailable: {type(exc).__name__}"
            return None
        try:
            # 'small' supports Hindi/Marathi reasonably; CPU, int8, fully local.
            self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
        except Exception as exc:  # model download/runtime failure
            self._load_error = f"model load failed: {type(exc).__name__}"
            return None
        return self._model

    def is_available(self) -> bool:
        return self._get_model() is not None

    def transcribe(
        self,
        audio_path: str | Path,
        *,
        language: Optional[str] = None,
    ) -> TranscriptionResult:
        """Transcribe a prerecorded audio file. Never fabricates text."""
        path = Path(audio_path)
        if not path.is_file():
            return TranscriptionResult(
                transcript="", detected_language=language, real_call=False,
                source="MANUAL_FALLBACK", status="ERROR",
                error="AUDIO_FILE_NOT_FOUND",
            )
        if path.stat().st_size == 0:
            return TranscriptionResult(
                transcript="", detected_language=language, real_call=False,
                source="MANUAL_FALLBACK", status="EMPTY_AUDIO",
                error="AUDIO_FILE_EMPTY",
            )

        model = self._get_model()
        if model is None:
            return TranscriptionResult(
                transcript="", detected_language=language, real_call=False,
                source="MANUAL_FALLBACK", status="MODEL_UNAVAILABLE",
                error=self._load_error or "MODEL_UNAVAILABLE",
            )

        try:
            segments, info = model.transcribe(
                str(path),
                language=language,          # None → auto-detect (hi/mr/en)
                beam_size=5,
                vad_filter=True,
            )
            segments = list(segments)
            parts = [seg.text for seg in segments]
            transcript = " ".join(p.strip() for p in parts if p and p.strip()).strip()
            if not transcript:
                return TranscriptionResult(
                    transcript="", detected_language=getattr(info, "language", language),
                    real_call=True, source=f"faster-whisper:{self.model_size}",
                    status="EMPTY_AUDIO", error="NO_SPEECH_DETECTED",
                )
            probs = [seg.avg_logprob for seg in segments if getattr(seg, "avg_logprob", None) is not None]
            avg = round(sum(probs) / len(probs), 4) if probs else None
            return TranscriptionResult(
                transcript=transcript,
                detected_language=getattr(info, "language", language),
                real_call=True,
                source=f"faster-whisper:{self.model_size}",
                status="OK",
                avg_logprob=avg,
            )
        except Exception as exc:  # pragma: no cover - defensive
            return TranscriptionResult(
                transcript="", detected_language=language, real_call=False,
                source="MANUAL_FALLBACK", status="ERROR",
                error=type(exc).__name__,
            )


def to_intake_input(result: TranscriptionResult, edited_text: str):
    """Feed the citizen-reviewed/edited transcript into M2 intake.

    ``edited_text`` is the authoritative text; the raw ASR output is never
    submitted without the citizen's review/edit step.
    """
    from app.intake.service import IntakeInput

    text = (edited_text or "").strip()
    if not text and result.real_call:
        # Citizen cleared the transcript — do not silently submit ASR output.
        raise ValueError("EMPTY_EDITED_TRANSCRIPT_REQUIRES_TEXT_FALLBACK")
    if not text:
        raise ValueError("NO_TRANSCRIPT_AND_NO_TEXT_FALLBACK")

    return IntakeInput(
        raw_description=text,
        language_hints=result.detected_language,
    )
