"""Pilot WER/CER benchmark using licensed FLEURS human speech."""

from __future__ import annotations

import io
import json
import re
import time
from pathlib import Path

from app.voice.transcribe import VoiceTranscriber


def normalize(text: str) -> str:
    text = text.casefold()
    text = re.sub(r"[^\w\s\u0900-\u097f]", " ", text)
    return " ".join(text.split())


def levenshtein(a: list[str], b: list[str]) -> int:
    previous = list(range(len(b) + 1))
    for i, aw in enumerate(a, 1):
        current = [i]
        for j, bw in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (aw != bw)))
        previous = current
    return previous[-1]


def wer(reference: str, hypothesis: str) -> float:
    ref = normalize(reference).split()
    hyp = normalize(hypothesis).split()
    return levenshtein(ref, hyp) / max(1, len(ref))


def cer(reference: str, hypothesis: str) -> float:
    ref = list(normalize(reference))
    hyp = list(normalize(hypothesis))
    return levenshtein(ref, hyp) / max(1, len(ref))


def main() -> int:
    try:
        import soundfile as sf
        from datasets import Audio, load_dataset
    except Exception as exc:
        report = {"status": "NOT_RUN", "reason": f"datasets unavailable: {type(exc).__name__}"}
        Path("reports").mkdir(parents=True, exist_ok=True)
        Path("reports/human_voice_benchmark.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    pilot_dir = Path("reports/fleurs_pilot")
    pilot_dir.mkdir(parents=True, exist_ok=True)
    transcriber = VoiceTranscriber("small")
    report = {
        "status": "NOT_RUN",
        "source": "google/fleurs",
        "license": "CC-BY-4.0",
        "sample_limit_per_language": 10,
        "languages": {},
        "rows": [],
    }

    try:
        for language, config in (("en", "en_us"), ("hi", "hi_in"), ("mr", "mr_in")):
            dataset = load_dataset("google/fleurs", config, split="test", streaming=True).cast_column("audio", Audio(decode=False))
            language_rows = []
            for index, row in enumerate(dataset):
                if index >= 10:
                    break
                audio = row["audio"]
                audio_bytes = audio.get("bytes")
                if not audio_bytes:
                    continue
                array, rate = sf.read(io.BytesIO(audio_bytes), dtype="float32")
                path = pilot_dir / f"{language}-{index + 1}.wav"
                sf.write(str(path), array, rate)
                reference = row.get("raw_transcription") or row.get("transcription") or ""
                started = time.perf_counter()
                result = transcriber.transcribe(path, language=language)
                elapsed = time.perf_counter() - started
                language_rows.append({
                    "id": str(row.get("id")),
                    "reference": reference,
                    "hypothesis": result.transcript,
                    "real_call": result.real_call,
                    "wer": wer(reference, result.transcript),
                    "cer": cer(reference, result.transcript),
                    "latency_seconds": round(elapsed, 4),
                })
            if language_rows:
                report["languages"][language] = {
                    "samples": len(language_rows),
                    "wer": sum(row["wer"] for row in language_rows) / len(language_rows),
                    "cer": sum(row["cer"] for row in language_rows) / len(language_rows),
                    "mean_latency_seconds": sum(row["latency_seconds"] for row in language_rows) / len(language_rows),
                    "real_calls": sum(row["real_call"] for row in language_rows),
                }
                report["rows"].extend(language_rows)
        if report["rows"]:
            report["status"] = "MEASURED"
    except Exception as exc:
        report["status"] = "NOT_RUN"
        report["reason"] = f"human pilot unavailable: {type(exc).__name__}"

    output = Path("reports/human_voice_benchmark.json")
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
