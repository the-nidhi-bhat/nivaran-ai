"""Measure genuine local faster-whisper transcription on local synthetic speech."""

from __future__ import annotations

import json
import time
from pathlib import Path

from app.voice.transcribe import VoiceTranscriber


def normalize(text: str) -> list[str]:
    import re
    return re.findall(r"[a-z0-9]+", text.lower(), flags=re.UNICODE)


def lev(a: list[str], b: list[str]) -> int:
    previous = list(range(len(b) + 1))
    for i, aw in enumerate(a, 1):
        current = [i]
        for j, bw in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (aw != bw)))
        previous = current
    return previous[-1]


def main() -> int:
    labels = [
        ("en-water", "The water pipe is leaking outside my home"),
        ("en-road", "There are deep potholes on the main road"),
        ("en-light", "The street light is not working near the school"),
    ]
    root = Path("reports") / "voice_controls"
    root.mkdir(parents=True, exist_ok=True)
    transcriber = VoiceTranscriber("small")
    rows = []
    for case_id, reference in labels:
        path = root / f"{case_id}.wav"
        if not path.is_file():
            continue
        started = time.perf_counter()
        result = transcriber.transcribe(path, language="en")
        elapsed = time.perf_counter() - started
        ref = normalize(reference)
        hyp = normalize(result.transcript)
        wer = lev(ref, hyp) / max(1, len(ref))
        ref_chars = list(reference.lower())
        hyp_chars = list(result.transcript.lower())
        cer = lev(ref_chars, hyp_chars) / max(1, len(ref_chars))
        rows.append({
            "id": case_id,
            "reference": reference,
            "transcript": result.transcript,
            "real_call": result.real_call,
            "detected_language": result.detected_language,
            "wer": round(wer, 4),
            "cer": round(cer, 4),
            "latency_seconds": round(elapsed, 4),
        })
    report = {
        "sample_type": "synthetic Windows SAPI English control; not human grievance recordings",
        "human_labeled_hindi_marathi": False,
        "wer": round(sum(row["wer"] for row in rows) / len(rows), 4) if rows else None,
        "cer": round(sum(row["cer"] for row in rows) / len(rows), 4) if rows else None,
        "mean_latency_seconds": round(sum(row["latency_seconds"] for row in rows) / len(rows), 4) if rows else None,
        "rows": rows,
    }
    output = Path("reports") / "voice_benchmark.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
