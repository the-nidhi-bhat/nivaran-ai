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
