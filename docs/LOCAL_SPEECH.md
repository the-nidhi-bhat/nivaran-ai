# Local speech recognition

The Citizen recorder sends audio to the local API only after consent. With
`NIVARAN_INDIC_MODEL_DIR` configured, Hindi and Marathi use AI4Bharat
IndicConformer 600M with language-specific CTC decoding. English and automatic
language detection use the existing local faster-whisper model. Select the
spoken language before recording. The website language can stay unchanged.

## Install the optional model once

This setup uses the [INT8 ONNX conversion by akki244](https://huggingface.co/akki244/indic-conformer-onnx-int8/tree/988451d62a11a7bc514630d75559d5f672c88690)
of [AI4Bharat IndicConformer](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual).
Review the upstream model terms before installing. The weights are separate from
the application. Run from the repository root after installing the backend
requirements. The download is about 660 MB. No remote model code is needed.

```powershell
$env:PYTHONPATH = (Resolve-Path backend).Path
$env:NIVARAN_INDIC_MODEL_DIR = Join-Path $env:LOCALAPPDATA 'Nivaran/indic-988451d'
@'
import os
from pathlib import Path
from huggingface_hub import snapshot_download
from app.voice.indic import ASSETS, verify_assets
root = Path(os.environ["NIVARAN_INDIC_MODEL_DIR"])
snapshot_download("akki244/indic-conformer-onnx-int8",
                  revision="988451d62a11a7bc514630d75559d5f672c88690",
                  allow_patterns=list(ASSETS), local_dir=root)
verify_assets(root)
'@ | .venv/Scripts/python.exe -
if ($LASTEXITCODE) { throw 'Indic model installation failed' }
```

Start the API in the same shell, or set the same directory in its environment.
Keep the existing English model configuration. Runtime inference never downloads
assets. A configured directory with missing or invalid files leaves manual entry
available. Unset the directory and restart to use Whisper for all languages.

## Verify

Run `python -m pytest backend/tests/test_integration_m1_m8.py -k voice`.
With the local demo running, `node frontend/e2e/speech-review.cjs en.wav hi.wav mr.wav`
exercises the recorder using synthetic audio. Use only synthetic clips because
this test prints transcripts. Compare the original text with the unedited
transcript, checking location, duration and negation. A successful HTTP response
alone does not establish speech accuracy. Check real microphone performance
separately. Recognition never confirms or submits a grievance.
