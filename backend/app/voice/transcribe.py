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
    source: str                       # Local engine identifier or MANUAL_FALLBACK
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

    def __init__(self, model_size: str = "small", *, indic_dir: str = "") -> None:
        self.model_size = model_size
        self.indic_dir = indic_dir
        self._indic = None
        # Never expose an operator's local model directory in responses or traces.
        self.source = "faster-whisper:" + (
            "local" if "/" in model_size or "\\" in model_size or Path(model_size).is_dir()
            else model_size
        )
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
        except (ImportError, OSError, RuntimeError) as exc:
            self._load_error = f"faster_whisper unavailable: {type(exc).__name__}"
            return None
        try:
            model_path = Path(self.model_size)
            if model_path.is_dir():
                local_model = str(model_path.resolve())
            else:
                from huggingface_hub import snapshot_download, try_to_load_from_cache
                from huggingface_hub.errors import (
                    IncompleteSnapshotError,
                    LocalEntryNotFoundError,
                    RepositoryNotFoundError,
                    RevisionNotFoundError,
                )

                if model_path.is_absolute() or "\\" in self.model_size or "/" in self.model_size:
                    raise FileNotFoundError("Configured local ASR model path does not exist")
                repo_id = f"Systran/faster-whisper-{self.model_size}"
                try:
                    local_model = snapshot_download(
                        repo_id=repo_id,
                        local_files_only=True,
                        repo_type="model",
                    )
                except IncompleteSnapshotError:
                    required_files = ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")
                    cached_files = [
                        try_to_load_from_cache(repo_id, name, repo_type="model")
                        for name in required_files
                    ]
                    valid_cached_files = [
                        cached_file for cached_file in cached_files
                        if isinstance(cached_file, str) and Path(cached_file).is_file()
                    ]
                    if len(valid_cached_files) != len(required_files):
                        self._load_error = "cached ASR model is incomplete"
                        return None
                    snapshot_paths = {
                        Path(cached_file).parent.resolve()
                        for cached_file in valid_cached_files
                    }
                    if len(snapshot_paths) != 1:
                        self._load_error = "cached ASR model files span multiple snapshots"
                        return None
                    local_model = str(snapshot_paths.pop())
                except (
                    LocalEntryNotFoundError,
                    RepositoryNotFoundError,
                    RevisionNotFoundError,
                    OSError,
                ) as exc:
                    self._load_error = f"cached ASR model unavailable: {type(exc).__name__}"
                    return None
            # Passing a resolved local path prevents faster-whisper from downloading a model.
            self._model = WhisperModel(
                local_model,
                device="cpu",
                compute_type="int8",
                cpu_threads=2,
                num_workers=1,
                local_files_only=True,
            )
        except (MemoryError, OSError, RuntimeError, ValueError) as exc:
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

        if self.indic_dir and language in {"hi", "mr"}:
            from .indic import IndicRecognizer

            try:
                if self._indic is None:
                    self._indic = IndicRecognizer(Path(self.indic_dir))
                text = self._indic.transcribe(path, language)
            except Exception as exc:
                # Native codec and ONNX exceptions can contain full paths.
                return TranscriptionResult(
                    transcript="", detected_language=language, real_call=False,
                    source="MANUAL_FALLBACK", status="MODEL_UNAVAILABLE" if self._indic is None else "ERROR",
                    error=type(exc).__name__,
                )
            return TranscriptionResult(
                transcript=text, detected_language=language, real_call=True,
                source="indicconformer:600m-int8", status="OK" if text else "EMPTY_AUDIO",
                error=None if text else "NO_SPEECH_DETECTED",
            )

        model = self._get_model()
        if model is None:
            return TranscriptionResult(
                transcript="", detected_language=language, real_call=False,
                source="MANUAL_FALLBACK", status="MODEL_UNAVAILABLE",
                error=self._load_error or "MODEL_UNAVAILABLE",
            )

        try:
            # Use only generic Marathi context. Do not prime with case facts,
            # prior recordings or the citizen's edits.
            options: Dict[str, Any] = {}
            if language == "mr":
                options.update(
                    initial_prompt="ही मराठीत नोंदवलेली नागरिकांची तक्रार आहे. संबंधित विभागाने योग्य ती कारवाई करावी.",
                    condition_on_previous_text=False,
                )
            segments, info = model.transcribe(
                str(path),
                language=language,          # None → auto-detect (hi/mr/en)
                beam_size=5,
                vad_filter=True,
                **options,
            )
            segments = list(segments)
            parts = [seg.text for seg in segments]
            transcript = " ".join(p.strip() for p in parts if p and p.strip()).strip()
            if not transcript:
                return TranscriptionResult(
                    transcript="", detected_language=getattr(info, "language", language),
                    real_call=True, source=self.source,
                    status="EMPTY_AUDIO", error="NO_SPEECH_DETECTED",
                )
            probs = [seg.avg_logprob for seg in segments if getattr(seg, "avg_logprob", None) is not None]
            avg = round(sum(probs) / len(probs), 4) if probs else None
            return TranscriptionResult(
                transcript=transcript,
                detected_language=getattr(info, "language", language),
                real_call=True,
                source=self.source,
                status="OK",
                avg_logprob=avg,
            )
        except (MemoryError, OSError, RuntimeError, TypeError, ValueError) as exc:  # pragma: no cover - defensive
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
