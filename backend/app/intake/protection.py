"""Deterministic multilingual safety signals grounded in Category Master policy."""

import re
import unicodedata


_PERSONAL_CONTEXT = {
    "i", "me", "my", "mine", "mera", "meri", "mujhe", "majha", "majhi", "mala", "her", "him", "alone", "home", "घर", "घरी",
    "मेरा", "मेरी", "मुझे", "अकेला", "अकेली", "माझा", "माझी", "मला", "एकटी",
}

_SIGNALS = {
    "women_safety": {
        "direct": (
            "harass", "molest", "stalk", "assault", "blackmail", "छेड़छाड़",
            "छेडछाड", "पाठलाग", "छळ", "यौन उत्पीड़न", "यौन शोषण",
            "लैंगिक छळ", "लैंगिक अत्याचार", "छेडछाड",
        ),
        "follow": ("follow", "peecha", "picha", "pathlag", "paathlaag", "wait", "पीछा", "पाठलाग", "पिछा", "अनुकरण"),
        "fear": ("unsafe", "afraid", "scared", "भीती", "असुरक्षित", "डर", "भय"),
        "threat": ("threat", "धमक", "धमकी", "मारपीट", "हल्ला", "त्रास", "दहशत"),
    },
    "child_safety": {
        "subject": (
            "child", "bacch", "bachch", "mulala", "mulila", "children", "kid", "minor", "बच्चा", "बच्ची", "बाल", "मुल",
            "नाबालिग", "लहान मुल", "मुलगा", "मुलगी",
        ),
        "harm": (
            "abus", "maar", "martat", "hurt", "hit", "unsafe", "molest", "exploit", "missing",
            "alone", "safety", "protect", "risk", "छळ", "मार", "धमक", "त्रास",
            "असुरक्षित", "गहाळ", "शोषण", "बदसलूक", "हानि",
        ),
    },
    "electrical_hazard": {
        "object": ("wire", "taar", "bijli", "vijechi", "cable", "electric", "voltage", "current", "तार", "बिजली", "करंट", "विद्युत"),
        "hazard": (
            "shock", "khul", "ughad", "spark", "expos", "bare", "live", "naked", "uninsulat",
            "insulation", "hazard", "hang", "fall", "झटका", "चिंगारी", "उघड",
            "खुल", "धक्का",
        ),
    },
    "immediate_threat": {
        "threat": (
            "threat", "threaten", "kill", "attack", "weapon", "harm", "hurt",
            "danger to life", "धमक", "धमकी", "जान से मार", "मार डाले", "हमला",
            "हथियार", "खतरा", "हल्ला", "जीवाला धोका", "dhamki", "dhamkavat",
            "जिवे मारण्याची धमकी", "मृत्यूची धमकी", "जिवाला धोका",
        ),
    },
    "medical_privacy": {
        "medical": (
            "medical", "वैद्यकीय", "vaidyakiya", "doctor", "hospital", "diagnos", "treatment", "health",
            "record", "हॉस्पिटल", "डॉक्टर", "मेडिकल", "आरोग्य", "रुग्णालय", "रोग",
        ),
        "disclosure": (
            "share", "ughad", "sabko bata", "disclos", "post", "reveal", "private", "confidential",
            "गोपनीय", "साझा", "बताया", "उघड", "फैलाया",
        ),
    },
}


def _normalize(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    normalized = "".join(
        character for character in normalized
        if unicodedata.category(character) != "Cf"
    )
    return "".join(
        character if (
            character.isalnum() or unicodedata.category(character).startswith("M")
        ) else " "
        for character in normalized
    ).strip()


def _tokens(text: str) -> set[str]:
    tokens: set[str] = set()
    current: list[str] = []
    for character in text:
        if character.isalnum() or unicodedata.category(character).startswith("M"):
            current.append(character)
        elif current:
            tokens.add("".join(current))
            current.clear()
    if current:
        tokens.add("".join(current))
    return tokens


def _has_stem(tokens: set[str], stems: tuple[str, ...]) -> bool:
    return any(token.startswith(stem) for token in tokens for stem in stems)


def _has_phrase(text: str, phrases: tuple[str, ...]) -> bool:
    return any(_normalize(phrase) in text for phrase in phrases)


def _family(entry: dict) -> str | None:
    subcategory = _normalize(str(entry.get("subcategory") or ""))
    tokens = _tokens(subcategory)
    if "wire" in tokens or "electrical" in tokens:
        return "electrical_hazard"
    if "confidential" in tokens and ("medical" in tokens or "health" in tokens):
        return "medical_privacy"
    if "threat" in tokens and ("safety" in tokens or "public" in tokens):
        return "immediate_threat"
    if "child" in tokens and ("safety" in tokens or "protection" in tokens):
        return "child_safety"
    if "women" in tokens or "harassment" in tokens:
        return "women_safety"
    return None


def _protected(entry: dict) -> bool:
    return any(
        value is True or str(value).strip().casefold() in {"true", "1"}
        for value in (entry.get("sensitive"), entry.get("identity_hiding"))
    )


def _family_signal(family: str, text: str, tokens: set[str]) -> tuple[bool, bool]:
    signals = _SIGNALS[family]
    if family == "women_safety":
        direct = _has_stem(tokens, signals["direct"])
        gender_context = _has_stem(
            tokens, (
                "women", "girl", "महिला", "महिल", "स्त्री", "स्त्रिय",
                "मुलगी", "मुलीं", "औरत", "लड़की",
            )
        )
        safety_word = _has_stem(tokens, ("safety", "सुरक्षा", "सुरक्षित"))
        direct = direct or (gender_context and safety_word)
        personal = bool(tokens & _PERSONAL_CONTEXT)
        followed = _has_stem(tokens, signals["follow"])
        afraid = _has_stem(tokens, signals["fear"])
        threatened = _has_stem(tokens, signals["threat"])
        strong = (
            direct or (followed and personal) or (afraid and personal)
            or (threatened and personal and gender_context)
        )
        uncertain = not strong and (
            followed or afraid or (threatened and personal)
        )
        return strong, uncertain
    if family == "child_safety":
        subject = _has_stem(tokens, signals["subject"])
        harm = _has_stem(tokens, signals["harm"])
        return subject and harm, harm and not subject
    if family == "electrical_hazard":
        electrical = _has_stem(tokens, signals["object"])
        hazard = _has_stem(tokens, signals["hazard"]) or _has_phrase(
            text, ("without insulation", "bare conductor", "live cable")
        )
        return electrical and hazard, hazard and not electrical
    if family == "immediate_threat":
        threat = _has_stem(tokens, signals["threat"]) or _has_phrase(
            text, ("danger to life", "जान से मार", "जीवाला धोका")
        )
        return threat, False
    medical = _has_stem(tokens, signals["medical"])
    disclosure = _has_stem(tokens, signals["disclosure"]) or "sabko bata" in text
    disclosure = disclosure or (
        medical and _has_stem(tokens, ("leak", "leaked", "leakage", "लीक"))
    )
    return medical and disclosure, disclosure and not medical


def analyze_protected_disclosure(description: str, master: list[dict]) -> dict:
    """Return policy-relevant protected matches without relying on model output."""
    text = _normalize(description)
    if not text:
        return {
            "category_ids": [],
            "effective_category_id": None,
            "requires_restricted_review": False,
            "uncertain": False,
        }

    mentioned_ids = {
        match.casefold()
        for match in re.findall(r"\bc\d{3,}\b", text, flags=re.IGNORECASE)
    }
    tokens = _tokens(text)
    matched: list[str] = []
    uncertain = False

    for entry in master:
        if not _protected(entry):
            continue
        category_id = str(entry.get("category_id") or "").strip().upper()
        if not category_id:
            continue
        if category_id.casefold() in mentioned_ids:
            matched.append(category_id)
            continue

        family = _family(entry)
        if family:
            strong, unclear = _family_signal(family, text, tokens)
            if strong:
                matched.append(category_id)
            uncertain = uncertain or unclear
            continue

        label = _normalize(
            str(entry.get("subcategory") or "") + " " + str(entry.get("category") or "")
        )
        meaningful = {
            token for token in _tokens(label)
            if len(token) > 3 and token not in {"issue", "concern", "public", "service"}
        }
        overlap = meaningful & tokens
        if len(overlap) >= 2:
            uncertain = True

    category_ids = sorted(set(matched))
    ambiguous = len(category_ids) > 1
    return {
        "category_ids": category_ids,
        "effective_category_id": category_ids[0] if len(category_ids) == 1 else None,
        "requires_restricted_review": bool(category_ids or uncertain),
        "uncertain": uncertain or ambiguous,
    }
