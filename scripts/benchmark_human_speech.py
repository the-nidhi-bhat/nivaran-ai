"""Pilot WER/CER benchmark using consented speech or licensed FLEURS samples."""

from __future__ import annotations

import argparse
import io
import json
import re
import time
import unicodedata
from pathlib import Path

from app.voice.transcribe import VoiceTranscriber

_AUDIO_EXTENSIONS = (".wav", ".mp3", ".m4a", ".webm", ".ogg", ".flac")
_SAMPLE_NAME = re.compile(r"^(en|hi|mr|mix)-([0-9]{2})$")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text.casefold())
    text = "".join(ch if unicodedata.category(ch)[0] in "LMN" else " " for ch in text)
    return " ".join(text.split())


def levenshtein(a: list[str], b: list[str]) -> int:
    previous = list(range(len(b) + 1))
    for i, aw in enumerate(a, 1):
        current = [i]
        for j, bw in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (aw != bw)))
        previous = current
    return previous[-1]


def scores(reference: str, hypothesis: str) -> dict:
    """Count Unicode code points including normalized inter-word spaces."""
    ref, hyp = normalize(reference), normalize(hypothesis)
    if not ref:
        raise ValueError("Reference must contain speech")
    words = ref.split()
    we = levenshtein(words, hyp.split())
    ce = levenshtein(list(ref), list(hyp))
    return {"word_edits": we, "reference_words": len(words),
            "character_edits": ce, "reference_characters": len(ref),
            "wer": we / len(words), "cer": ce / len(ref)}


def wer(reference: str, hypothesis: str) -> float:
    return scores(reference, hypothesis)["wer"]


def cer(reference: str, hypothesis: str) -> float:
    return scores(reference, hypothesis)["cer"]


def load_local_recordings(directory: Path) -> list[dict]:
    samples = []
    for transcript_path in sorted(directory.glob("*.txt")):
        match = _SAMPLE_NAME.fullmatch(transcript_path.stem)
        if not match:
            raise ValueError(f"Unexpected reference filename: {transcript_path.name}")
        audio_paths = [
            directory / f"{transcript_path.stem}{extension}"
            for extension in _AUDIO_EXTENSIONS
            if (directory / f"{transcript_path.stem}{extension}").is_file()
        ]
        if len(audio_paths) != 1:
            raise ValueError(
                f"Expected exactly one supported audio file for {transcript_path.stem}"
            )
        reference = transcript_path.read_text(encoding="utf-8").strip()
        if not normalize(reference):
            raise ValueError(f"Empty reference transcript: {transcript_path.name}")
        samples.append({
            "id": transcript_path.stem,
            "language": None if match.group(1) == "mix" else match.group(1),
            "group": "code_mixed" if match.group(1) == "mix" else match.group(1),
            "reference": reference,
            "path": audio_paths[0],
        })
    return samples


def audio_duration_seconds(path: Path) -> float:
    import av

    with av.open(str(path)) as container:
        if container.duration is not None:
            return container.duration / av.time_base
        durations = [
            stream.duration * stream.time_base
            for stream in container.streams
            if stream.duration is not None and stream.time_base is not None
        ]
        if not durations:
            raise ValueError(f"Audio duration unavailable for {path.name}")
        return float(max(durations))


def summarize_rows(rows: list[dict]) -> dict:
    result = {}
    groups = sorted({row["group"] for row in rows})
    for group in groups:
        items = [row for row in rows if row["group"] == group]
        result[group] = {
            "samples": len(items),
            "wer": round(sum(row["word_edits"] for row in items) / sum(row["reference_words"] for row in items), 4),
            "cer": round(sum(row["character_edits"] for row in items) / sum(row["reference_characters"] for row in items), 4),
            "total_audio_seconds": round(sum(row["audio_seconds"] for row in items), 3),
            "mean_inference_latency_seconds": round(
                sum(row["latency_seconds"] for row in items) / len(items), 4
            ),
        }
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--recordings-dir",
        type=Path,
        default=Path("reports/consented_voice_pilot"),
    )
    parser.add_argument("--synthetic", action="store_true", help="Label supplied fixtures as synthetic and never stream external samples.")
    parser.add_argument("--local-only", action="store_true", help="Use only the supplied private audio/reference pairs.")
    parser.add_argument("--output", type=Path, default=Path("reports/human_voice_benchmark.json"))
    parser.add_argument("--limit-per-language", type=int, default=10)
    args = parser.parse_args(argv)
    if not 1 <= args.limit_per_language <= 10:
        parser.error("--limit-per-language must be between 1 and 10")

    if args.synthetic:
        args.local_only = True
    local_samples = load_local_recordings(args.recordings_dir)
    sample_counts = {}
    for sample in local_samples:
        sample_counts[sample["group"]] = sample_counts.get(sample["group"], 0) + 1
    if any(count > args.limit_per_language for count in sample_counts.values()):
        parser.error(
            "recordings exceed --limit-per-language; choose a value from 1 to 10"
        )
    report = {
        "status": "NOT_RUN",
        "sample_type": "synthetic" if args.synthetic else "human_speech_pilot",
        "languages": {},
        "rows": [],
    }

    try:
        if local_samples or args.local_only:
            samples = local_samples
            report["source"] = "synthetic" if args.synthetic else "consented_team_recordings"
        else:
            import soundfile as sf
            from datasets import Audio, load_dataset

            pilot_dir = Path("reports/fleurs_pilot")
            pilot_dir.mkdir(parents=True, exist_ok=True)
            samples = []
            report["source"] = "google/fleurs"
            report["license"] = "CC-BY-4.0"
            report["sample_limit_per_language"] = args.limit_per_language
            for language, config in (("en", "en_us"), ("hi", "hi_in"), ("mr", "mr_in")):
                dataset = load_dataset(
                    "google/fleurs", config, split="test", streaming=True
                ).cast_column("audio", Audio(decode=False))
                for index, row in enumerate(dataset):
                    if index >= args.limit_per_language:
                        break
                    audio_bytes = (row.get("audio") or {}).get("bytes")
                    reference = row.get("raw_transcription") or row.get("transcription") or ""
                    if not audio_bytes or not reference:
                        continue
                    array, rate = sf.read(io.BytesIO(audio_bytes), dtype="float32")
                    path = pilot_dir / f"{language}-{index + 1:02d}.wav"
                    sf.write(str(path), array, rate)
                    samples.append({
                        "id": f"{language}-{index + 1:02d}",
                        "language": language,
                        "group": language,
                        "reference": reference,
                        "path": path,
                    })

        if not samples:
            report["reason"] = "No paired audio and UTF-8 references found."
        else:
            transcriber = VoiceTranscriber("small")
            model_load_started = time.perf_counter()
            model_available = transcriber.is_available()
            report["model_load_seconds"] = round(
                time.perf_counter() - model_load_started, 4
            )
            report["model_device"] = "cpu (int8)"
            if not model_available:
                report["reason"] = "Cached faster-whisper small model unavailable."
            else:
                for sample in samples:
                    started = time.perf_counter()
                    result = transcriber.transcribe(
                        sample["path"], language=sample["language"]
                    )
                    latency = time.perf_counter() - started
                    if not result.real_call:
                        raise RuntimeError(
                            f"Local ASR did not run for sample {sample['id']}: {result.status}"
                        )
                    row = {
                        "id": sample["id"],
                        "language": sample["language"] or "code_mixed",
                        "model": result.source,
                        "device": "cpu (int8)",
                        "real_call": result.real_call,
                        "detected_language": result.detected_language,
                        "audio_seconds": round(audio_duration_seconds(sample["path"]), 3),
                        "group": sample["group"],
                        **scores(sample["reference"], result.transcript),
                        "latency_seconds": round(latency, 4),
                    }
                    report["rows"].append(row)
                report["languages"] = summarize_rows(report["rows"])
                report["status"] = "MEASURED"
    except Exception as exc:
        report["status"] = "NOT_RUN"
        report["reason"] = f"speech pilot unavailable: {type(exc).__name__}"

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "MEASURED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
