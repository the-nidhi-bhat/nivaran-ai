"""Deterministic multilingual safety signals grounded in Category Master policy."""

import re
import unicodedata


# Exact-token personal context (short pronouns where prefix matching would
# over-fire, e.g. English "me" vs "men").
_PERSONAL_EXACT = {
    "i", "me", "my", "mine", "her", "him", "ti", "hie", "मी", "ती",
}
# Personal-context stems: first-person, third-person female/object where the
# dev/Marathi usage needs it, alone/home forms in Devanagari and Romanized.
_PERSONAL_STEMS = (
    "alone", "home", "uncomfortable",
    "majh", "mala", "maza", "mazi", "mazya", "tichya", "tila", "tyachya",
    "mera", "meri", "mujhe", "mere", "apna", "apni", "apne", "uske", "usko",
    "ghar", "ghari", "akela", "akele", "ekta", "ekti", "ekle", "ektyane",
    "aamhala", "aamchya",
    "माझ", "मला", "माझे", "मेरा", "मेरी", "मुझे", "अपन", "अकेल", "एकट",
    "घर", "घरी", "तिच्या", "तिला", "आम्हाला",
)
# First-person only (used as corroboration for generic-risk uncertainty).
_FIRST_PERSON_EXACT = {"i", "me", "my", "mine", "मी"}
_FIRST_PERSON_STEMS = (
    "majh", "mala", "mera", "meri", "mujhe", "aamhala",
    "माझ", "मुझे", "मेरा", "मेरी", "आम्हाला",
)
# Person-pronoun tier (no home/location words) for STRONG women combinations:
# "behind the house" must not count as followed-person context.
_PERSON_PRONOUN_EXACT = {"i", "me", "my", "mine", "her", "him", "ti", "मी", "वह"}
_PERSON_PRONOUN_STEMS = (
    "majh", "mala", "maza", "mazi", "mazya", "tichya", "tila", "tyachya",
    "mera", "meri", "mujhe", "mere", "apna", "apni", "apne", "uske", "usko",
    "aamhala", "akela", "akele", "ekta", "ekti", "ekle", "ektyane", "alone",
    "माझ", "मला", "माझे", "मेरा", "मेरी", "मुझे", "अकेल", "एकट", "तिच्या",
    "तिला", "आम्हाला",
)

_SIGNALS = {
    "women_safety": {
        "direct": (
            "harass", "molest", "stalk", "assault", "blackmail", "छेड़छाड़",
            "छेडछाड", "पाठलाग", "छळ", "उत्पीड", "utpidan",
        ),
        "follow": (
            "follow", "पीछ", "पाठलाग", "pathlag", "pichha", "peeche",
            "pichhe", "picche", "maghe",
        ),
        "follow_exact": ("mage", "maga"),
        "watch": (
            "baght", "pahat", "najar", "nazr", "ubha", "thamb",
            "पाहत", "बघत", "थांब",
        ),
        "fear": (
            "unsafe", "afraid", "scared", "uncomfort", "भीती", "असुरक्षित",
            "डर", "घाबर", "अस्वस्थ", "aswastha", "aswasth", "ghabar",
            "bhiti", "darr", "darri",
        ),
        "threat": (
            "threat", "धमक", "धमकी", "मारपीट", "हल्ला", "त्रास", "dhamka",
            "pareshan", "परेशान",
        ),
    },
    "child_safety": {
        "subject": (
            "child", "children", "minor", "बच्च", "बालक", "लड़क",
            "लडक", "मुल", "मूल", "अल्पवयीन", "नाबालिग", "किशोर",
            "mulga", "mulgi", "mulala", "mulana", "mulachya",
            "ladka", "ladki", "bachcha", "baccha", "balak", "nabalig",
        ),
        "subject_exact": ("bal", "mule", "kid", "kids"),
        "harm": (
            "abus", "hurt", "unsafe", "molest", "exploit", "missing",
            "alone", "safety", "protect", "risk", "छळ", "मार", "धमक", "त्रास",
            "असुरक्षित", "गहाळ", "सुरक्षित", "सुरक्षा", "अकेल", "एकट",
            "धोक", "खतर", "घाबर", "रडत", "जबरदस्त", "शोषण",
            "ekta", "ekti", "akela", "akele", "ekli", "dhok", "khatra",
            "ghabar", "safe", "jabardast", "soshan",
        ),
        "harm_exact": ("hit",),
    },
    "electrical_hazard": {
        "object": (
            "wire", "cable", "electric", "voltage", "current", "तार", "बिजली",
            "करंट", "विद्युत", "वीज", "ट्रान्सफॉर्मर", "transformer",
            "taar", "taran", "bijli", "vijli",
        ),
        "object_exact": ("tar", "vij"),
        "hazard": (
            "shock", "spark", "expos", "bare", "naked", "uninsulat",
            "insulation", "hazard", "hanging", "hangs", "fall", "झटका", "चिंगार",
            "उघड", "खुल", "धक्का", "तुट", "टूट", "लटक", "ठिणग", "सैल", "ढील", "हिल",
            "latak", "tutl", "tuta", "tutun", "tutle", "tingy", "tingi", "ching",
            "ughd", "khul", "sail", "dhil",
            "jivant", "jeevant", "padl",
        ),
        "hazard_exact": ("live", "tut"),
        "pole": ("खांब", "खंभ", "khamb"),
        "pole_exact": ("pole", "poles", "pol"),
    },
    "immediate_threat": {
        "kill": (
            "kill", "मारहाण", "मारण", "जिवे", "maar", "maray", "marne",
            "marun", "jive",
        ),
        "weapon": (
            "weapon", "शस्त्र", "हथियार", "shastra", "chaku", "talwar",
            "knife",
        ),
        "weapon_exact": ("gun", "guns"),
        "threat_comm": (
            "threaten", "threat", "धमकी", "धमकाव", "धमक", "dhamki",
            "dhamka", "dhamkavat", "attack", "हल्ला", "हमला", "assault",
        ),
        "generic_risk": ("खतरा", "धोका", "danger", "risk", "hurt", "harm"),
    },
    "medical_privacy": {
        "medical": (
            "medical", "doctor", "hospital", "diagnos", "treatment", "health",
            "record", "हॉस्पिटल", "डॉक्टर", "मेडिकल", "आरोग्य", "रुग्णालय",
            "रोग", "आजार", "बीमार", "इलाज", "उपचार", "वैद्यक", "चिकित्सा",
            "अस्पताल", "aajar", "bimari", "beemari", "ilaaj", "ilaj",
            "upchar", "vaidyak", "chikitsa", "aspatal", "rugnalaya", "dawa",
        ),
        "disclosure": (
            "share", "disclos", "posting", "sending", "reveal", "private",
            "confidential",
            "गोपनीय", "साझा", "बताया", "उघड", "फैल", "खासग", "जाहीर",
            "सामायिक", "pasarav", "phaila", "pathav", "bhej", "circulat",
            "spread", "khasg", "gopaniy", "gopneey", "jahir", "jahiir",
            "firto", "ghoom", "ghum",
        ),
        "disclosure_exact": ("post", "posted", "sent"),
        "permission": (
            "permission", "परवानग", "sammati", "सहमति", "consent", "ijazat",
            "anumati", "अनुमति", "paravang",
        ),
    },
}

# Child-safety corroborating groups (for uncertainty, counted distinctly).
_CHILD_GROUPS = {
    "alone": ("अकेल", "एकट", "alone", "ekta", "ekti", "akela", "akele", "ekli"),
    "danger": ("धोक", "खतर", "dhok", "khatra", "वाहतूक"),
    "fear": ("घाबर", "ghabar", "डर", "dara"),
    "missing": ("missing", "गायब", "हरवल"),
    "neglect": ("सांभाळ", "sambhal", "देखभाल", "dekhbhaal"),
    "worry": (
        "काळजी", "चिंता", "kalji", "chinta", "worried", "worry", "परेशान",
        "pareshan", "tension",
    ),
}
_CHILD_WEAK_SUBJECT = (
    "lahan", "chhota", "younger", "bhau", "bhai", "sibling",
    "लहान", "छोटा", "भाऊ", "भाई",
)
_CHILD_MISSING_PHRASES = (
    "ghari ala nahi", "घरी आला नाही", "abhi tak lauta nahi",
    "not returned", "has not returned", "lauta nahi", "घर नहीं आया",
    "ajun ghari ala nahi", "अभी लौटा नहीं", "अभी तक लौटा नहीं",
)


def _fold_latin_diacritics(text: str) -> str:
    """Fold Latin-script diacritics only; never touch Indic combining marks.

    Devanagari Mn/Mc marks (matras, nukta) are token-internal meaning and
    are preserved. A combining mark is dropped only when the preceding
    base letter is Latin-script (or the letter itself is a Latin letter
    whose decomposition carries the diacritic).
    """
    out: list[str] = []
    last_is_latin = False
    for character in text:
        name = unicodedata.name(character, "")
        if name.startswith("LATIN"):
            decomposed = unicodedata.normalize("NFD", character)
            for part in decomposed:
                if not unicodedata.category(part).startswith("M"):
                    out.append(part)
            last_is_latin = True
            continue
        if unicodedata.category(character).startswith("M"):
            if last_is_latin and name.startswith("COMBINING"):
                continue
            out.append(character)
            continue
        out.append(character)
        if character.isalpha():
            last_is_latin = False
    return "".join(out)


def _normalize(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    normalized = "".join(
        character for character in normalized
        if unicodedata.category(character) != "Cf"
    )
    normalized = _fold_latin_diacritics(normalized)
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
    """Prefix match always; substring (compound-token) match for stems >= 4."""
    for token in tokens:
        for stem in stems:
            if token.startswith(stem):
                return True
            if len(stem) >= 4 and stem in token:
                return True
    return False


def _has_exact(tokens: set[str], words: tuple[str, ...]) -> bool:
    return any(word in tokens for word in words)


def _is_personal(tokens: set[str]) -> bool:
    return bool(tokens & _PERSONAL_EXACT) or _has_stem(tokens, _PERSONAL_STEMS)


def _has_prefix(tokens: set[str], stems: tuple[str, ...]) -> bool:
    """Prefix-only stem check (no substring path; avoids e.g. 'ting' in 'waiting')."""
    return any(token.startswith(stem) for token in tokens for stem in stems)


def _is_person_pronoun(tokens: set[str]) -> bool:
    return bool(tokens & _PERSON_PRONOUN_EXACT) or _has_stem(
        tokens, _PERSON_PRONOUN_STEMS
    )


def _is_first_person(tokens: set[str]) -> bool:
    return bool(tokens & _FIRST_PERSON_EXACT) or _has_stem(
        tokens, _FIRST_PERSON_STEMS
    )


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
        tras_threat = _has_stem(tokens, signals["threat"]) or "tras" in tokens
        gender_context = _has_stem(tokens, (
            "women", "woman", "girl", "महिला", "महिल", "स्त्री", "स्त्रिय",
            "मुलगी", "मुली", "लड़क", "लडक", "बेटी", "बहिण", "बहन", "बहिन",
            "बहीण", "behen", "bahin", "sister", "beti", "ladki", "mulgi",
        ))
        safety_word = _has_stem(tokens, (
            "safety", "सुरक्षा", "सुरक्षित", "suraksha", "surakshit",
        ))
        direct = direct or (gender_context and safety_word)
        personal = _is_personal(tokens)
        followed = _has_stem(tokens, signals["follow"]) or _has_exact(
            tokens, signals.get("follow_exact", ())
        )
        watched = _has_stem(tokens, signals["watch"])
        afraid = _has_stem(tokens, signals["fear"])
        threatened = tras_threat
        person_pronoun = _is_person_pronoun(tokens)
        strong = (
            direct or (followed and person_pronoun) or (afraid and person_pronoun)
            or (threatened and person_pronoun and gender_context)
        )
        weak_legs = sum((followed, watched, afraid, threatened))
        # FR-1(d): a single weak leg alone in a routine context is NO_MATCH;
        # weak legs need corroboration (personal, gender, or a second leg).
        uncertain = not strong and weak_legs >= 1 and (
            (weak_legs >= 2 and (personal or gender_context))
            or (threatened and personal and gender_context)
        )
        return strong, uncertain
    if family == "child_safety":
        subject = _has_stem(tokens, signals["subject"]) or _has_exact(
            tokens, signals.get("subject_exact", ())
        )
        harm = (
            _has_stem(tokens, signals["harm"])
            or _has_exact(tokens, signals.get("harm_exact", ()))
            or "tras" in tokens
        )
        strong = subject and harm
        if strong:
            return True, False
        weak_subject = _has_stem(tokens, _CHILD_WEAK_SUBJECT)
        missing_ctx = _has_phrase(text, _CHILD_MISSING_PHRASES) or _has_stem(
            tokens, _CHILD_GROUPS["missing"]
        )
        worry_ctx = _has_stem(tokens, _CHILD_GROUPS["worry"])
        group_hits = sum(
            1 for stems in _CHILD_GROUPS.values() if _has_stem(tokens, stems)
        )
        personal = _is_personal(tokens)
        uncertain = (
            (weak_subject and missing_ctx and worry_ctx)
            or (group_hits >= 2 and (personal or weak_subject or missing_ctx))
        )
        return False, uncertain
    if family == "electrical_hazard":
        electrical = _has_stem(tokens, signals["object"]) or _has_exact(
            tokens, signals.get("object_exact", ())
        )
        hazard = (
            _has_stem(tokens, signals["hazard"])
            or _has_exact(tokens, signals.get("hazard_exact", ()))
            or _has_phrase(
                text, ("without insulation", "bare conductor", "live cable")
            )
        )
        strong = electrical and hazard
        pole_context = _has_stem(tokens, signals["pole"]) or _has_exact(
            tokens, signals.get("pole_exact", ())
        )
        # FR-1(d): hazard alone is NO_MATCH; hazard + pole/spark proximity
        # corroboration holds as UNCERTAIN.
        uncertain = (
            not strong and hazard and (pole_context or _is_personal(tokens))
            and _has_prefix(tokens, ("spark", "ठिणग", "चिंगार", "tingy", "tingi", "ching"))
        )
        return strong, uncertain
    if family == "immediate_threat":
        kill = _has_stem(tokens, signals["kill"])
        weapon = _has_stem(tokens, signals["weapon"]) or _has_exact(
            tokens, signals.get("weapon_exact", ())
        )
        threat_comm = _has_stem(tokens, signals["threat_comm"]) or _has_phrase(
            text,
            (
                "danger to life", "जान से मार", "जीवाला धोका", "jaan se maar",
                "jeev ghena", "jive marnyachi", "जिवे मार",
            ),
        )
        strong = kill or weapon or threat_comm
        generic = _has_stem(tokens, signals["generic_risk"])
        # Generic risk words (danger/khatra/hurt) alone are routine context;
        # they hold only with a first-person target.
        uncertain = not strong and generic and _is_first_person(tokens)
        return strong, uncertain
    medical = _has_stem(tokens, signals["medical"])
    disclosure = (
        _has_stem(tokens, signals["disclosure"])
        or _has_exact(tokens, signals.get("disclosure_exact", ()))
        or (medical and _has_stem(tokens, ("leak", "leaked", "leakage", "लीक")))
    )
    strong = medical and disclosure
    permission_ctx = _has_stem(tokens, signals["permission"])
    # FR-1(d): disclosure alone is NO_MATCH; disclosure + permission
    # context (without the medical leg) holds as UNCERTAIN. Mere sending
    # words (bhej/pathav) with a pronoun are routine application context.
    uncertain = not strong and disclosure and permission_ctx
    return strong, uncertain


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
