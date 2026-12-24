from pathlib import Path

import pytest

from scripts.benchmark_human_speech import load_local_recordings


def test_loads_paired_local_recordings_without_exposing_transcripts(tmp_path: Path):
    (tmp_path / "hi-01.txt").write_text("नमूना शिकायत", encoding="utf-8")
    (tmp_path / "hi-01.wav").write_bytes(b"synthetic audio placeholder")

    samples = load_local_recordings(tmp_path)

    assert len(samples) == 1
    assert samples[0]["id"] == "hi-01"
    assert samples[0]["language"] == "hi"
    assert samples[0]["reference"] == "नमूना शिकायत"


@pytest.mark.parametrize(
    "references,audio_files",
    [
        ({"hi-01.txt": ""}, {"hi-01.wav": b"audio"}),
        ({"hi-01.txt": "sample"}, {}),
        ({"hi-01.txt": "sample"}, {"hi-01.wav": b"audio", "hi-01.mp3": b"audio"}),
        ({"private-name.txt": "sample"}, {"private-name.wav": b"audio"}),
    ],
)
def test_rejects_invalid_recording_pairs(
    tmp_path: Path, references: dict[str, str], audio_files: dict[str, bytes]
):
    for name, contents in references.items():
        (tmp_path / name).write_text(contents, encoding="utf-8")
    for name, contents in audio_files.items():
        (tmp_path / name).write_bytes(contents)

    with pytest.raises(ValueError):
        load_local_recordings(tmp_path)


def test_script_normalization_and_weighted_metrics():
    from scripts.benchmark_human_speech import scores, summarize_rows
    assert scores("क़लम।", "क़लम")["cer"] == 0
    assert scores("पाणी नाही.", "पाणी")["wer"] == 0.5
    assert scores("एक", "एक दोन तीन")["wer"] == 2
    assert scores("पाणी", "पानी")["cer"] > 0
    with pytest.raises(ValueError):
        scores("।", "")
    rows = [dict(group="mr", audio_seconds=1, latency_seconds=1, **scores(ref, hyp))
            for ref, hyp in [("एक", ""), ("एक दोन तीन", "एक दोन तीन")]]
    assert summarize_rows(rows)["mr"]["wer"] == 0.25


@pytest.mark.parametrize("language,word_edits,characters", [("hi", 11, 20), ("mr", 14, 36)])
def test_synthetic_scoring_fixtures(language, word_edits, characters):
    import json
    from scripts.benchmark_human_speech import scores
    path = Path(__file__).resolve().parents[2] / "docs" / "speech-samples" / f"{language}-01.json"
    sample = json.loads(path.read_text(encoding="utf-8"))
    raw = scores(sample["reference"], sample["wav"])
    assert raw["word_edits"] == word_edits
    assert raw["character_edits"] == characters
    browser = scores(sample["reference"], sample["chromium"])
    assert browser["word_edits"] == {"hi": 11, "mr": 16}[language]
