# Spoken input review

One synthetic utterance per language. Windows SAPI for English and eSpeak NG for Hindi and Marathi. Scores count word insertions, deletions and substitutions after NFC normalization, case folding, punctuation removal and whitespace splitting. These samples cannot estimate human speech accuracy.

Local faster-whisper small returned real inference for all three Chromium captures. The raw WAVs already have severe errors in Hindi and Marathi. This rules out browser encoding as the sole cause. Explicit language hints match each input. The relative contributions of synthetic pronunciation and model limitations remain unresolved. No cloud fallback was used.

## en

The water pipe outside the school is leaking. Please send someone to repair the water pipe.

**WAV** · 0/16 word edits (0.0%)

The water pipe outside the school is leaking. Please send someone to repair the water pipe.

**Chromium** · 0/16 word edits (0.0%)

The water pipe outside the school is leaking. Please send someone to repair the water pipe.

## hi

हमारे गाँव में तीन दिन से पानी नहीं आ रहा है। कृपया जल्दी से पानी की समस्या ठीक करें।

**WAV** · 12/19 word edits (63.2%)

तो मागे गान में दिन दिन से पानी नहीं आरवाख़े क्रिप्या जल दिसे पानी की समस्या तीख करे

**Chromium** · 11/19 word edits (57.9%)

तो मागे गं में दिन दिन से पानी नहीं आरगा है क्रिप्या जल दी से पानी की समस्या तीख करे

## mr

आमच्या गावात तीन दिवसांपासून पाणी येत नाही. कृपया पाण्याची समस्या लवकर सोडवा.

**WAV** · 14/12 word edits (116.7%)

आ मेच्या दा मात इंदिं सापा सुन्ठा निये तागी प्रुप्या पान्या ती समस्या लाँगर सुद्वा

**Chromium** · 16/12 word edits (133.3%)

आ मेच्या दाबात दिन दिन सापा सुन पानी एत आपी क्रुप्या पान्या की समस्या लब कर सुद्वा
