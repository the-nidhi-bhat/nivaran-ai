"""Deterministic multilingual safety signals grounded in Category Master policy."""

import re
import unicodedata


_PERSONAL_CONTEXT = {
    "i", "me", "my", "mine", "her", "him", "alone", "home", "घर", "घरी",
    "मेरा", "मेरी", "मुझे", "अकेला", "अकेली", "माझा", "माझी", "मला", "एकटी",
}

_SIGNALS = {
    "women_safety": {
        "direct": (
            "harass", "molest", "stalk", "assault", "blackmail", "छेड़छाड़",
            "छेडछाड", "पाठलाग", "छळ", "उत्पीड़न", "उत्पीडन", "यौन",
            "बलात्कार", "गैरवाजवी स्पर्श", "लैंगिक", "छेडणे", "स्पर्श",
            "eve teasing", "inappropriate touch", "sexual harassment",
            "bad touch", "bad behaviour", "women abuse", "grop", "advances",
            "विनयभंग", "विनय",
        ),
        "follow": ("follow", "wait", "पीछा", "पाठलाग", "झपाट"),
        "fear": ("unsafe", "afraid", "scared", "भीती", "असुरक्षित", "डर", "धोका"),
        "threat": ("threat", "धमक", "धमकी", "मारपीट", "हल्ला", "त्रास", "बदमाश"),
    },
    "child_safety": {
        "subject": (
            "child", "children", "kid", "minor", "daughter", "son", "girl", "boy",
            "teen", "adolescent", "बच्चा", "बच्ची", "बाल", "नाबालिग", "लड़का",
            "लड़की", "मुल", "मुलगा", "मुलगी",
        ),
        "harm": (
            "abus", "hurt", "hit", "unsafe", "molest", "exploit", "missing",
            "alone", "safety", "protect", "risk", "छळ", "मार", "धमक", "त्रास",
            "असुरक्षित", "गहाळ", "शोषण", "उत्पीड़न", "उत्पीडन", "अत्याचार",
            "लैंगिक", "बेळा", "मारहाण", "भिती", "धोका",
        ),
    },
    "electrical_hazard": {
        "object": (
            "wire", "cable", "electric", "voltage", "current", "conductor",
            "तार", "बिजली", "करंट", "विद्युत", "वीज", "विद्युतप्रवाह",
        ),
        "hazard": (
            "shock", "spark", "expos", "bare", "live", "naked", "uninsulat",
            "insulation", "hazard", "hang", "fall", "झटका", "चिंगारी", "उघड",
            "खुल", "धक्का", "टुट", "तुट", "सुट", "गेला", "चपकी", "अलगीकरण",
        ),
    },
    "immediate_threat": {
        "threat": (
            "threat", "threaten", "kill", "attack", "weapon", "harm", "hurt",
            "danger to life", "धमक", "धमकी", "जान से मार", "मार डाले", "हमला",
            "हथियार", "खतरा", "हल्ला", "जीवाला धोका", "dhamki", "dhamkavat",
            "बंदूक", "पिस्तौल", "चाकू", "बॉम्ब", "bomb", "gun", "knife",
            "जीवाला मार", "मारण्याची धमकी", "मारेन", "जिवे मार",
        ),
    },
    "medical_privacy": {
        "medical": (
            "medical", "doctor", "hospital", "diagnos", "treatment", "health",
            "record", "hiv", "aids", "pregnancy", "blood", "lab report",
            "lab",
            "हॉस्पिटल", "डॉक्टर", "मेडिकल", "आरोग्य", "रुग्णालय", "रोग",
            "गर्भ", "रक्त", "एचआयव्ही", "एड्स", "लॅब रिपोर्ट", "आरोग्य नोंद",
        ),
        "disclosure": (
            "share", "disclos", "post", "reveal", "private", "confidential",
            "gossip", "forward", "publish", "everyone", "गोपनीय",
            "साझा", "बताया", "उघड", "फैलाया", "सार्वजनिक", "सर्वांना",
            "कोणाला सांगू", "पब्लिश",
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
                "women", "woman", "girl", "female", "महिला", "महिल",
                "स्त्री", "स्त्रिय", "मुलगी", "मुलीं",
            )
        )
        safety_word = _has_stem(
            tokens, ("safety", "सुरक्षा", "सुरक्षित", "धोक")
        )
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
    disclosure = _has_stem(tokens, signals["disclosure"])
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
    strong_families: set[str] = set()
    uncertain_families: set[str] = set()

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
                strong_families.add(family)
            if unclear:
                uncertain_families.add(family)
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

    # A bare protected-category word, or another one-to-three-word fragment,
    # is insufficient to identify a concrete protected disclosure. Preserve it
    # for human review, but never turn it into an effective category.
    sparse_terms = {
        "child", "children", "kid", "minor", "bacha", "बच्चा", "बच्ची",
        "wire", "cable", "electric", "तार", "बिजली", "करंट", "वीज",
        "threat", "dhamki", "धमकी", "खतरा",
        "medical", "hospital", "doctor", "report", "हॉस्पिटल", "रिपोर्ट",
        "harass", "molest", "stalk", "छेडछाड", "छेड़छाड़", "पाठलाग",
    }
    sparse = len(tokens) <= 3 and bool(tokens & sparse_terms)
    if sparse:
        matched.clear()
        uncertain = True

    category_ids = sorted(set(matched))
    strong_other_uncertainty = bool(
        strong_families
        and any(family not in strong_families for family in uncertain_families)
    )
    ambiguous = len(category_ids) > 1 or strong_other_uncertainty
    return {
        "category_ids": category_ids,
        "effective_category_id": category_ids[0] if len(category_ids) == 1 else None,
        "requires_restricted_review": bool(category_ids or uncertain),
        "uncertain": uncertain or ambiguous,
    }
