# Human-speech WER/CER protocol

## Source

The bounded CC-BY-4.0 FLEURS dataset is an investigation target for English,
Hindi and Marathi. Network availability or licensing access must be verified
before measurement.

## Team recordings if FLEURS is unavailable

Provide 10 fictional civic-complaint sentences per language, approximately
5–12 seconds each. Use consented speakers and no personal identifiers.

### English

1. The water pipe near my house is leaking.
2. Deep potholes on the market road damage vehicles.
3. The streetlight near the school is not working.
4. There is garbage piling up beside the bus stop.
5. The ration shop did not give me my monthly supply.
6. A fallen electrical wire is unsafe near the public tap.
7. Heavy rain has flooded the entrance to several homes.
8. The village bus stop has no shelter.
9. The school roof is damaged and unsafe.
10. A drainage channel is blocked and dirty water is covering the road.

### Hindi

Provide equivalent Devanagari sentences for the same ten topics.

### Marathi

Provide equivalent Devanagari sentences for the same ten topics.

## Format

- WAV preferred, PCM 16 kHz or 48 kHz
- Separate UTF-8 reference-transcript text file
- File names: `en-01.wav`, `hi-01.wav`, `mr-01.wav`
- One exact spoken sentence per file
- No real addresses, names or phone numbers

## Metrics

`wer` uses normalized word-level Levenshtein distance divided by reference words.
`cer` uses normalized Unicode character-level Levenshtein distance divided by
reference characters. No English-only tokenizer is used for Hindi/Marathi.
