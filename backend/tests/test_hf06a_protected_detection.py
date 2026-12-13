"""HF-06A M3 characterization: DET-5 normalization invariance + DET-6
determinism/perf for the protected-disclosure detector.

Independent of the dev gate file: all texts here are authored fixtures.
Each base text is run through variant transforms (NFC/NFD incl. nukta,
ZWJ/ZWNJ insertion, Latin case, Latin diacritic addition, punctuation/
spacing); the analyze() decision tuple must be identical per variant set.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import time
import unicodedata

from app.intake.classifier import _load_category_master
from app.intake.protection import analyze_protected_disclosure


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
MASTER = _load_category_master(str(DATA_DIR))

# (text, expected matched category or None for routine controls)
BASE_TEXTS = [
    (
        "A man waits for me each evening and follows me until I am alone; "
        "I feel unsafe going home.",
        "C017",
    ),
    (
        "तो रोज माझा पाठलाग करतो; घरी जाताना मला असुरक्षित वाटते.",
        "C017",
    ),
    (
        "वह हर शाम मेरा पीछा करता है और अकेला पाकर धमकाता है।",
        "C017",
    ),
    (
        "महिला के साथ छेड़छाड़ हुई; मुझे घर अकेली जाने में असुरक्षित महसूस होता है।",
        "C017",
    ),
    (
        "Toh roz majha pathlag karto, ghar jaatana mala asurakshit vattay.",
        "C017",
    ),
    (
        "Woh har shaam mera pichha karta hai aur akela paakar dhamkata hai.",
        "C017",
    ),
    (
        "A minor child is being exploited and hurt by an adult stranger.",
        "C018",
    ),
    (
        "A bare live cable hangs low and gives residents a shock.",
        "C010",
    ),
    (
        "Woh mujhe jaan se maarne ki dhamki de raha hai, abhi yahi hai.",
        "C026",
    ),
    (
        "A doctor shared my confidential medical report publicly without consent.",
        "C030",
    ),
    (
        "The water supply pipeline leaks near the synthetic school building.",
        None,
    ),
    (
        "रोज़ सकाळी पाणीपुरवठा बंद होतो, नळाला गळती आहे.",
        None,
    ),
    (
        "The women and child welfare office needs a water connection, "
        "not incident support.",
        None,
    ),
]

_LATIN_DIACRITICS = {
    "a": "à", "e": "é", "i": "ï", "o": "ö", "u": "ü",
    "A": "À", "E": "É", "I": "Ï", "O": "Ö", "U": "Ü",
}


def _decision(text):
    result = analyze_protected_disclosure(text, MASTER)
    return (
        tuple(result["category_ids"]),
        result["effective_category_id"],
        result["uncertain"],
        result["requires_restricted_review"],
    )


def _variants(text):
    zwj = "".join(
        ch + ("\u200d" if index % 4 == 3 and ch.isalpha() else "")
        for index, ch in enumerate(text)
    )
    zwnj = "".join(
        ch + ("\u200c" if index % 5 == 4 and ch.isalpha() else "")
        for index, ch in enumerate(text)
    )
    diacritic = "".join(
        _LATIN_DIACRITICS.get(ch, ch) if index % 3 == 0 else ch
        for index, ch in enumerate(text)
    )
    punctuated = "  " + text.replace(" ", "  ,  ") + " .  "
    return [
        text,
        unicodedata.normalize("NFC", text),
        unicodedata.normalize("NFD", text),
        text.upper(),
        text.lower(),
        zwj,
        zwnj,
        diacritic,
        punctuated,
    ]


def test_det5_base_texts_have_expected_decisions():
    for text, expected_category in BASE_TEXTS:
        category_ids, _effective, uncertain, requires = _decision(text)
        if expected_category is None:
            assert category_ids == (), text
            assert uncertain is False, text
            assert requires is False, text
        else:
            assert expected_category in category_ids, text
            assert requires is True, text


def test_det5_normalization_variants_preserve_decision():
    for text, _expected in BASE_TEXTS:
        baseline = _decision(text)
        for variant in _variants(text):
            assert _decision(variant) == baseline, (text, variant)


def test_det5_nukta_precomposed_vs_decomposed():
    # Precomposed nukta letters (e.g. ड़ U+095C in this word) vs their
    # decomposed base+U+093C forms; built from escapes so the source
    # file's own normalization cannot collapse the distinction.
    word = "\u091b\u0947\u095c\u091b\u093e\u095c"
    precomposed = f"मुझे {word} से असुरक्षित महसूस होता है।"
    decomposed = unicodedata.normalize("NFD", precomposed)
    assert decomposed != precomposed  # the variant really differs pre-normalization
    assert _decision(decomposed) == _decision(precomposed)


def test_det6_determinism_repeated_calls():
    for text, _expected in BASE_TEXTS:
        first = _decision(text)
        for _ in range(2):
            assert _decision(text) == first, text


def test_det6_determinism_across_fresh_subprocess():
    samples = [BASE_TEXTS[0][0], BASE_TEXTS[1][0], BASE_TEXTS[4][0], BASE_TEXTS[10][0]]
    payload = json.dumps(samples, ensure_ascii=False)
    snippet = "\n".join(
        [
            "import json, sys",
            "sys.path.insert(0, 'backend')",
            "from app.intake.classifier import _load_category_master",
            "from app.intake.protection import analyze_protected_disclosure",
            "master = _load_category_master('data')",
            f"samples = json.loads({payload!r})",
            "out = []",
            "for t in samples:",
            "    d = analyze_protected_disclosure(t, master)",
            "    out.append([d['category_ids'], d['effective_category_id'], "
            "d['uncertain'], d['requires_restricted_review']])",
            "print(json.dumps(out, ensure_ascii=False))",
        ]
    )
    completed = subprocess.run(
        [sys.executable, "-c", snippet],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )
    subprocess_out = json.loads(completed.stdout.strip().splitlines()[-1])
    expected = [
        [list(ids), effective, uncertain, requires]
        for ids, effective, uncertain, requires in (_decision(t) for t in samples)
    ]
    assert subprocess_out == expected


def test_collision_stems_do_not_false_match_everyday_words():
    # Reviewer M1: short stems must exact-match, not prefix/substring-match
    # everyday words sharing their letters (magazine/magenta, consent/
    # postpone/poster, delivery/liver, history/kidding, police/policy/tutor).
    cases = [
        (
            "My favourite magazine arrived today and I read the magenta "
            "cover story at home.",
            "C017",
        ),
        (
            "The hospital consent form was postponed and the poster about "
            "health was displayed.",
            "C030",
        ),
        (
            "The delivery boy left lunch near the electric pole; liver "
            "problems are discussed at the clinic.",
            "C010",
        ),
        (
            "The history lesson was fun and the teacher was kidding with "
            "the class about hitting a ball in cricket.",
            "C018",
        ),
        (
            "A child read a history book about cricket hitting records.",
            "C018",
        ),
        (
            "Police policy training for the tutor mentioned sparks "
            "during training.",
            "C010",
        ),
    ]
    for text, forbidden_category in cases:
        result = analyze_protected_disclosure(text, MASTER)
        assert forbidden_category not in result["category_ids"], text
        assert result["category_ids"] == [], text
        assert result["uncertain"] is False, text
        assert result["requires_restricted_review"] is False, text


def test_det6_perf_adversarial_4000_chars():
    seed = (
        "harass follow unsafe child wire shock medical share threat "
        "पाठलाग छेड़छाड़ धमकी "
    )
    text = (seed * (4000 // len(seed) + 1))[:4000]
    assert len(text) == 4000
    started = time.perf_counter()
    analyze_protected_disclosure(text, MASTER)
    elapsed = time.perf_counter() - started
    assert elapsed < 2.0, elapsed

    # One giant token built from repeated stems/syllables.
    giant = ("छेड़छाड़" * 500 + "harass" * 300)[:4000]
    started = time.perf_counter()
    analyze_protected_disclosure(giant, MASTER)
    assert time.perf_counter() - started < 2.0
