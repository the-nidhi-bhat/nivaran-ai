# Human-speech WER/CER pilot

The pilot uses actual speech, never generated audio. Results from this small
sample are pilot measurements, not general accuracy claims.

## Team recording pack

Record one sentence per file. The reference transcript is the exact sentence
shown below, in its original script. Read naturally; do not add a name,
address, phone number, or other identifying detail.

| File stem | Reference transcript |
|---|---|
| `en-01` | The water pipe near my home is leaking. |
| `en-02` | The drain is blocked, and dirty water is flowing onto the road. |
| `en-03` | The streetlight near the school is not working. |
| `hi-01` | मेरे घर के पास पानी की पाइप से रिसाव हो रहा है। |
| `hi-02` | नाली बंद है और गंदा पानी सड़क पर बह रहा है। |
| `hi-03` | स्कूल के पास की स्ट्रीट लाइट काम नहीं कर रही है। |
| `mr-01` | माझ्या घराजवळ पाण्याच्या पाइपमधून गळती होत आहे. |
| `mr-02` | गटार बंद आहे आणि सांडपाणी रस्त्यावर वाहत आहे. |
| `mr-03` | शाळेजवळचा रस्त्यावरील दिवा चालत नाही. |
| `mix-01` (optional) | मेरे घर के पास water pipe leaking है। |
| `mix-02` (optional) | शाळेजवळचा street light काम करत नाही. |

Save each audio file and a UTF-8 text file with the same stem, for example
`hi-01.wav` and `hi-01.txt`. The text file contains only that row's reference.
For the final pilot, put the pairs in `%LOCALAPPDATA%\nivaran-local\voice-pilot`, outside the repository. The benchmark supports `.wav`, `.mp3`, `.m4a`, `.webm`, `.ogg`, and
`.flac`, matching the voice endpoint. WAV/PCM at 16 kHz is preferred.

## Phone recording and consent

Read this consent statement before recording:

> I agree to record these short sample sentences for a local NIVARAN speech
> recognition pilot. The audio and reference text will stay on this computer
> and will not be sent to a cloud service or used to submit a grievance. I may
> ask for my recordings and results to be deleted at any time.

Continue only after the volunteer explicitly agrees. Do not record the consent
statement itself or collect the volunteer's name or contact details.

1. Ask a fluent English, Hindi, or Marathi speaker to volunteer. Explain that
   the recording will be transcribed locally for a small software pilot.
2. Obtain explicit permission before recording and confirm the speaker may
   withdraw; delete their local sample and rerun the report if they withdraw.
3. Use a quiet room, hold the phone about 20 cm away, and record one sentence
   at normal conversational volume. Do not apply voice effects or noise
   generation. A phone's native M4A recording is supported.
4. The speaker (or another fluent reviewer) checks the exact transcript in the
   table and saves it in the matching `.txt` file. Do not silently correct the
   spoken wording to match a transcript.
5. Keep recordings and reference files on the local machine. Do not send them
   to chat, cloud storage, Langfuse, or an external transcription service.
   The benchmark report contains metrics and timing only, not audio or text.

Run only in an authorized Whisper window with at least 4 GiB available system
RAM. The transcription implementation uses cached local `faster-whisper` on
CPU; it does not download model weights.

```powershell
$env:PYTHONPATH = "backend"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$pilotDir = Join-Path $env:LOCALAPPDATA "nivaran-local/voice-pilot"
python scripts/benchmark_human_speech.py --local-only --recordings-dir $pilotDir --output (Join-Path $pilotDir "metrics.json")
```

If FLEURS is used instead, `google/fleurs` is licensed CC-BY-4.0. Attribute the
dataset, limit the pilot to 10 streamed utterances per language, and keep the
model cache local. Online access is required for dataset retrieval; do not
silently run this step with offline-only Hub settings.

## Report and metrics

The report records per-language sample count, WER, CER, audio duration,
transcription latency, model source, device, and whether a real local model call
completed. It does not record references, hypotheses, raw audio, or speaker
identities. `wer` is word-level Levenshtein distance divided by reference
words. `cer` is Unicode character-level Levenshtein distance divided by
reference characters after punctuation/whitespace normalization. The script
uses the native script for Hindi and Marathi, not an English-only tokenizer.
