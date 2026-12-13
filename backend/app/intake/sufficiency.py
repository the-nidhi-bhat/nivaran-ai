"""Deterministic filing-sufficiency evaluation (HF-06A M4 / FR-2).

Pure function over the stored description, the citizen-selected category,
and Category Master rows. No client-supplied flags, no confidence input,
no model/classifier imports: the same normalization/token conventions as
``protection`` are reused.

SUFFICIENT requires an actionable object+problem pair in any of
en/hi/mr/mixed (Devanagari or Romanized). Optional details (dates, photos,
contact, house numbers, names) are never required.
"""

from __future__ import annotations

from .protection import _has_stem, _normalize, _tokens


# Framing words that complete a category-coherent object (a short synthetic
# report naming the selected civic subject is actionable even without a
# fully spelled-out problem state). Generic words alone never suffice:
# a coherent civic object is still required.
_FRAMING_STEMS = (
    "report", "complaint", "request", "issue", "problem", "need", "want",
    "apply", "application", "submitt", "pending", "delay", "repair", "fix",
    "fail", "fault", "damage", "service", "case",
    "install", "durust", "theek", "दुरुस्त", "मरम्मत", "ठीक", "बनवा",
    "रिपोर्ट", "शिकायत", "अनुरोध", "आवेदन", "जरूरत", "चाहिए", "समस्या",
    "तक्रार", "अर्ज", "विनंती", "गरज", "हवे", "समस्या",
    "takrar", "arj", "vinanti", "garaj", "hava", "charhe", "darkhast",
    "samadh", "nirakaran", "nond", "नोंद", "नोंदी",
)

# Theme -> category ids. Roads/footpath merge into one roads theme so that
# a footpath report mentioning the road is never ambiguous with itself.
_THEME_BY_CATEGORY = {
    "C001": "roads", "C002": "roads",
    "C003": "water_pipeline", "C004": "water_supply", "C005": "water_quality",
    "C006": "sanitation_collection", "C007": "sanitation_dumping",
    "C008": "drainage", "C009": "electricity_service",
    "C011": "health_facility", "C012": "health_facility",
    "C013": "revenue_certificate", "C014": "land_record",
    "C015": "civic_panchayat", "C016": "park", "C019": "welfare_scheme",
    "C020": "school_infra", "C021": "transport", "C022": "agriculture",
    "C023": "irrigation", "C024": "veterinary", "C025": "ration_shop",
    "C027": "disaster", "C028": "district_coordination",
    "C029": "district_coordination",
    "C010": "electricity_hazard", "C017": "women_safety",
    "C018": "child_safety", "C026": "immediate_threat",
    "C030": "medical_privacy",
}

_THEMES: dict[str, dict[str, tuple[str, ...]]] = {
    "roads": {
        "object": (
            "road", "pothole", "footpath", "pavement", "sidewalk", "barrier",
            "railing", "speed breaker", "रस्त", "सड़क", "सडक", "गड्ढे",
            "खड्डे", "फुटपाथ", "रेलिंग", "गतीरोधक", "rast", "sadak",
            "khadde", "gadde", "footpath", "tiles", "टाइल्स", "gatirodhak",
        ),
        "problem": (
            "broken", "damage", "pothole", "पडले", "तुट", "टूट", "खराब",
            "गड्ढे", "खड्डे",
            "tutl", "toot", "kharaab", "nahi", "नाही", "नहीं", "gadde",
            "khadde", "pothole",
        ),
    },
    "water_pipeline": {
        "object": (
            "pipeline", "pipe", "tap", "tank", "valve", "water", "connection",
            "नळ", "पाईप", "पाइप", "नल", "टाकी", "टंकी", "वाल्व", "झडप",
            "nal", "nalichya", "tanki", "taki", "valve",
        ),
        "problem": (
            "leak", "overflow", "flow", "गळ", "लीक", "वाहत", "गळत", "बह",
            "galat", "galti", "vahat", "beh", "overflowing", "fail", "damage",
            "broken", "break", "बंद",
        ),
    },
    "water_supply": {
        "object": (
            "water supply", "supply", "पुरवठा", "आपूर्ति", "pani purvatha",
            "water purvatha", "water bill", "paani ka bill",
            "paniyacha bill", "पानी का बिल", "पाण्याचा बिल",
            "supply", "pani", "पाणी", "पानी", "water", "connection", "pressure",
        ),
        "problem": (
            "irregular", "aniyamit", "अनियमित", "बंद", "नहीं", "nahi", "pressure",
            "hot nahi", "कम", "high", "charges", "अधिक", "jaast",
            "stopped", "stop",
        ),
    },
    "water_quality": {
        "object": (
            "colour", "color", "smell", "taste", "cloudy", "गढूळ", "वास",
            "रंग", "बदबू", "गंध", "गंदा", "vas", "rang", "badboo",
            "gandla", "gandaa", "gadul", "gandul",
        ),
        "problem": (
            "smell", "colour", "color", "cloudy", "changed", "बदल",
            "वास", "रंग", "बदबू", "badlay", "badal", "vas yeto",
            "rang badl", "गढूळ", "gandla", "gandaa", "gadul", "cloudy",
        ),
    },
    "sanitation_collection": {
        "object": (
            "collection", "garbage vehicle", "waste collection", "कचरा गाडी",
            "कचरा", "kachra", "waste", "गाडी", "gaadi",
        ),
        "problem": (
            "not come", "missed", "chuka", "चुक", "आली नाही", "नहीं आई",
            "nahi aayi", "collection chuk", "sathlay", "साचल",
            "जमा", "jama",
        ),
    },
    "sanitation_dumping": {
        "object": (
            "dumping", "garbage", "कचरा", "कचरे", "ढिग", "ढेर",
            "kachra", "kachre", "dhig", "dher", "waste",
        ),
        "problem": (
            "lying", "dump", "फेंका", "टाकत", "पडला", "ढेर लग",
            "padla", "fenka", "takat", "dhig zhal",
            "बदबू", "वास", "badboo", "ghaan",
        ),
    },
    "drainage": {
        "object": (
            "drain", "drainage", "नाला", "नाले", "गटार", "गटर", "naala",
            "nala", "gatar", "gutter",
        ),
        "problem": (
            "block", "बंद", "जमा", "साच", "पाणी साच", "band", "bhar",
            "sathl", "pani sath", "overflow", "उफन",
        ),
    },
    "electricity_service": {
        "object": (
            "streetlight", "street light", "light", "दिवे", "दिवा", "लाईट",
            "लाइट", "स्ट्रीट", "बिजली", "electricity", "meter", "मीटर", "pole",
            "खंभा", "वीज", "vij", "reading",
            "light", "dive", "diwa", "bijli", "meter",
        ),
        "problem": (
            "not working", "band", "बंद", "चालू नाही", "dark", "अंधार",
            "अंधेरा", "andhar", "andhera", "error", "गलती", "galti", "चूक", "chuk",
            "चालू", "kaam karat nahi", "band ahet", "बंद आहेत", "नहीं",
            "नाहीत", "nahi", "काम नहीं", "छाट", "trim", "permission",
            "परवानगी", "मदत",
        ),
    },
    "health_facility": {
        "object": (
            "health centre", "health center", "hospital", "आरोग्य केंद्र",
            "स्वास्थ्य केंद्र", "toilets", "शौचालय", "स्वच्छतागृह",
            "cleaning", "सफाई",
            "health", "aarogya", "kendra", "toilet", "safai",
        ),
        "problem": (
            "not clean", "no regular", "not cleaned", "unclean",
            "सफाई होत नाही", "नहीं होती", "tras", "परेशानी",
            "difficult", "कठीण", "hot nahi", "nahi hoti",
        ),
    },
    "revenue_certificate": {
        "object": (
            "certificate", "प्रमाणपत्र", "प्रमाण पत्र", "application", "अर्ज",
            "आवेदन", "arj", "pramanpatra", "certificate",
        ),
        "problem": (
            "not received", "pending", "delay", "मिळाले नाही", "नहीं मिला",
            "nahi mila", "स्थिति", "stithi", "status", "status tapasa",
        ),
    },
    "land_record": {
        "object": (
            "record", "नोंद", "नोंदी", "land record", "जमीन", "zameen",
            "jamin", "nond", "record",
        ),
        "problem": (
            "spelling", "wrong", "correction", "चूक", "galat", "chukicha",
            "दुरुस्त", "theek", "durust", "correction",
        ),
    },
    "civic_panchayat": {
        "object": (
            "panchayat", "ग्रामपंचायत", "ग्राम पंचायत", "hall", "सभागृह",
            "counter", "ग्रामपंचायत सभागृह", "panchayat",
        ),
        "problem": (
            "closed", "बंद", "permission", "परवानगी", "anumati", "hava",
            "चाहिए", "बैठक", "baithak", "meeting",
        ),
    },
    "district_coordination": {
        "object": (
            "department", "विभाग", "कार्यालय", "विभागाला", "civic",
            "नागरिक", "नागरी", "nagarik",
            "departmen", "विभागात",
        ),
        "problem": (
            "wrong", "गलत", "assigned", "misrouted", "चुकीच्या", "भूल",
            "galat", "chuki", "repeated", "repeat", "unresolved", "again",
            "punha", "parat", "varamvar", "बारंवार", "पुन्हा", "अनिराकृत",
            "निराकरण नाही", "समाधान नाही", "sodavla nahi",
        ),
    },
    "park": {
        "object": (
            "park", "garden", "playground", "बाग", "उद्यान", "park",
            "maidan", "मैदान",
        ),
        "problem": (
            "broken", "damage", "dirty", "खराब", "तुटल", "गंदा",
            "tutl", "kharab", "ganda",
        ),
    },
    "welfare_scheme": {
        "object": (
            "scheme", "pension", "योजना", "पेंशन", "लाभ", "yojana",
            "penshan", "labh",
        ),
        "problem": (
            "delay", "pending", "not received", "विलंब", "प्रलंबित",
            "nahi mila", "vilamb", "pralambit",
        ),
    },
    "school_infra": {
        "object": (
            "school", "classroom", "शाळा", "शाला", "वर्ग", "विद्यालय",
            "shala", "school", "varg",
        ),
        "problem": (
            "broken", "damage", "no water", "तुटल", "खराब", "कमरा",
            "tutl", "kharab",
        ),
    },
    "transport": {
        "object": (
            "bus", "bus stop", "transport", "बस", "वाहतूक", "bus",
            "thamb", "stop",
        ),
        "problem": (
            "broken", "damage", "damaged", "तुटल", "खराब", "tutl",
            "kharab", "nahi",
        ),
    },
    "agriculture": {
        "object": (
            "farm", "crop", "agriculture", "शेती", "पीक", "कृषि", "sheti",
            "peet", "krishi",
        ),
        "problem": (
            "damage", "pest", "disease", "नुकसान", "कीड", "रोग",
            "nuksan", "keed", "rog",
        ),
    },
    "irrigation": {
        "object": (
            "canal", "irrigation", "कालवा", "सिंचन", "पाट", "nahar",
            "kalva", "sinchan",
        ),
        "problem": (
            "leak", "broken", "dry", "तुटल", "गळ", "सुकल",
            "tutl", "gal", "sukal",
        ),
    },
    "veterinary": {
        "object": (
            "cattle", "animal", "veterinary", "पशु", "जनावर", "गुरे",
            "pashu", "janavar", "gure",
        ),
        "problem": (
            "treat", "sick", "आजारी", "उपचार", "aajari", "upchar",
            "nahi",
        ),
    },
    "ration_shop": {
        "object": (
            "ration", "grain", "राशन", "धान्य", "ration", "dhanya",
            "dukan",
        ),
        "problem": (
            "not getting", "closed", "short", "बंद", "मिळत नाही",
            "nahi milat", "band",
        ),
    },
    "disaster": {
        "object": (
            "flood", "storm", "पुरा", "वादळ", "पाउस", "baarish",
            "vadhal",
        ),
        "problem": (
            "damage", "block", "तुटल", "नुकसान", "band", "tutl",
            "nuksaan",
        ),
    },
    "electricity_hazard": {
        "object": ("wire", "cable", "तार", "बिजली", "करंट", "विद्युत", "वीज"),
        "problem": ("shock", "spark", "bare", "live", "झटका", "चिंगार", "ठिणग"),
    },
    "women_safety": {
        "object": ("महिला", "स्त्री", "मुलगी", "women", "girl"),
        "problem": ("harass", "छेड़छाड़", "पाठलाग", "follow", "unsafe"),
    },
    "child_safety": {
        "object": ("child", "बच्चा", "मुल", "minor", "kid"),
        "problem": ("hurt", "abus", "unsafe", "exploit"),
    },
    "immediate_threat": {
        "object": ("attack", "weapon", "हल्ला"),
        "problem": ("threat", "धमकी", "kill", "मार"),
    },
    "medical_privacy": {
        "object": ("medical", "report", "मेडिकल", "उपचार", "आजार"),
        "problem": ("share", "disclos", "private", "confidential", "गोपनीय"),
    },
}


def _entry_for(category_lookup, category_id):
    if category_lookup is None:
        return None
    if callable(category_lookup):
        try:
            return category_lookup(category_id)
        except Exception:
            return None
    if isinstance(category_lookup, dict):
        entry = category_lookup.get(category_id) or category_lookup.get(
            str(category_id).upper()
        )
        return entry
    # Iterable of master rows.
    for entry in category_lookup:
        try:
            if str(entry.get("category_id") or "").strip().upper() == category_id:
                return entry
        except AttributeError:
            continue
    return None


def _stem_hits(tokens, stems):
    # Each distinct normalized stem counts at most once, even if the theme
    # tables list it twice (e.g. "footpath"/"light" duplicates).
    hits = 0
    seen = set()
    for stem in stems:
        normalized_stem = _normalize(stem)
        if not normalized_stem or normalized_stem in seen:
            continue
        seen.add(normalized_stem)
        # Stem may be a phrase (e.g. "water supply"); those are checked by
        # the caller via token sets only for single-token stems.
        if " " in normalized_stem:
            continue
        if _has_stem(tokens, (normalized_stem,)):
            hits += 1
    return hits


def _phrase_hits(normalized_text, phrases):
    hits = 0
    seen = set()
    for phrase in phrases:
        normalized_phrase = _normalize(phrase)
        if not normalized_phrase or normalized_phrase in seen:
            continue
        seen.add(normalized_phrase)
        if normalized_phrase in normalized_text:
            hits += 1
    return hits


def _signal_hits(normalized_text, tokens, stems):
    """Distinct-signal count: each distinct stem/phrase counts at most
    once (table duplicates collapsed by _stem_hits/_phrase_hits set
    tracking). Distinct items remain additive across stems and phrases."""
    singles = [s for s in stems if " " not in _normalize(s)]
    phrases = [s for s in stems if " " in _normalize(s)]
    return _stem_hits(tokens, tuple(singles)) + _phrase_hits(
        normalized_text, tuple(phrases)
    )


def evaluate_filing_sufficiency(description, selected_category_id, category_lookup=None):
    """Deterministic R2 sufficiency/ambiguity evaluation.

    Returns {"filing_sufficiency": SUFFICIENT|INSUFFICIENT,
             "filing_ambiguity": NONE|SAFETY|ROUTINE_CATEGORY,
             "clarification_reasons": [...]}.
    SAFETY is owned by the protection detector and is layered by the
    caller; this evaluator never emits it.
    """
    text = description or ""
    normalized = _normalize(text)
    tokens = _tokens(normalized)
    selected = str(selected_category_id or "").strip().upper()
    selected_theme = _THEME_BY_CATEGORY.get(selected)

    scores = {}
    strong_themes = []
    any_object = False
    for theme, signals in _THEMES.items():
        obj = _signal_hits(normalized, tokens, signals["object"])
        prob = _signal_hits(normalized, tokens, signals["problem"])
        if obj:
            any_object = True
        score = obj + prob
        if obj and prob:
            strong_themes.append((theme, score))
        if score:
            scores[theme] = score

    framing = _stem_hits(tokens, _FRAMING_STEMS) > 0

    if strong_themes:
        top_score = max(score for _theme, score in strong_themes)
        tied = [theme for theme, score in strong_themes if score == top_score]
        # Ambiguity: >=2 distinct strong routine themes with no dominant
        # theme (tied top score), or explicit citizen hedging between
        # categories ("whether X or Y", "samjat nahi", "both conditions").
        # Incidental mentions and strictly-lower second themes do not block.
        hedge = (
            _stem_hits(tokens, ("samjat", "समजत"))
            or _phrase_hits(
                normalized,
                (
                    "समझ नहीं", "samajh nahi", "whether", "unsure",
                    "not clear", "difficult to tell", "both condition",
                    "दोन्ही स्थिती", "दोनों स्थित", "donhi condition",
                    "हे समजत नाही", "he samjat nahi",
                ),
            )
            > 0
        )
        selected_tied = selected_theme in tied
        if len(strong_themes) >= 2 and (
            hedge or (len(tied) >= 2 and not selected_tied)
        ):
            return {
                "filing_sufficiency": "SUFFICIENT",
                "filing_ambiguity": "ROUTINE_CATEGORY",
                "clarification_reasons": ["CATEGORY_AMBIGUOUS_FOR_ROUTING"],
            }
        return {
            "filing_sufficiency": "SUFFICIENT",
            "filing_ambiguity": "NONE",
            "clarification_reasons": [],
        }

    # No strong object+problem pair anywhere. A concrete civic object in
    # any theme plus framing/need language is actionable enough to route
    # (the citizen-selected category governs routing; ambiguity above is
    # the only multi-category block). Vague texts with no civic object at
    # all remain INSUFFICIENT.
    if any_object and framing:
        return {
            "filing_sufficiency": "SUFFICIENT",
            "filing_ambiguity": "NONE",
            "clarification_reasons": [],
        }

    return {
        "filing_sufficiency": "INSUFFICIENT",
        "filing_ambiguity": "NONE",
        "clarification_reasons": ["INSUFFICIENT_INFORMATION_FOR_ROUTING"],
    }
