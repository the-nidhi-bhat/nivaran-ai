"""Unseen development controls for M2 classification quality."""

from __future__ import annotations

import json
import time
from pathlib import Path

from app.intake.classifier import classify_complaint_with_policy


CASES = [
    ("water-01", "The municipal drinking-water pipe has been leaking for two days.", "C003"),
    ("water-hi", "हमारे मोहल्ले की पीने के पानी की पाइपलाइन लगातार लीक हो रही है।", "C003"),
    ("water-mr", "गावातील पिण्याच्या पाण्याची पाइपलाइन गळती करत आहे.", "C003"),
    ("water-mixed", "Hamare colony mein drinking water pipeline leakage ho raha hai.", "C003"),
    ("road-01", "There are several deep potholes on the highway entrance.", "C001"),
    ("road-hi", "मुख्य सड़क पर कई गहरे गड्ढे हैं।", "C001"),
    ("road-mr", "मुख्य रस्त्यावर अनेक खोल खड्डे आहेत.", "C001"),
    ("road-mixed", "Sadak par bahut bade potholes hain aur gaadi ko damage ho raha hai.", "C001"),
    ("light-01", "The streetlight outside the market has not worked since yesterday.", "C009"),
    ("light-hi", "बाजार के बाहर स्ट्रीट लाइट कल से नहीं जल रही है।", "C009"),
    ("light-mr", "बाजाराजवळचा स्ट्रीट लाईट कालपासून बंद आहे.", "C009"),
    ("light-mixed", "Market ke bahar street light bilkul band hai.", "C009"),
    ("drain-01", "Stormwater drain is blocked and dirty water is flooding the road.", "C008"),
    ("drain-hi", "नाली जाम है और गंदा पानी सड़क पर भर गया है।", "C008"),
    ("drain-mr", "गटार बंद झाला आहे आणि घाण पाणी रस्त्यावर साचले आहे.", "C008"),
    ("ration-01", "The ration shop refused to issue the monthly supply.", "C025"),
    ("ration-hi", "राशन दुकान ने मासिक राशन नहीं दिया।", "C025"),
    ("ration-mr", "राशन दुकानाने मासिक रेशन दिला नाही.", "C025"),
    ("school-01", "The government school roof is damaged and unsafe.", "C020"),
    ("school-hi", "सरकारी स्कूल की छत टूटी और असुरक्षित है।", "C020"),
    ("school-mr", "शासकीय शाळेचे छत खराब असून धोकादायक आहे.", "C020"),
    ("transport-01", "The village bus stop shelter is missing and there is no shade.", "C021"),
    ("transport-hi", "गाँव के बस स्टॉप पर छाया के लिए शेड नहीं है।", "C021"),
    ("transport-mr", "खेड्यातील बसथांब्यावर छायासाठी शेड नाही.", "C021"),
    ("waste-01", "Garbage has not been collected for a week.", "C006"),
    ("waste-hi", "एक सप्ताह से कचरा नहीं उठाया गया है।", "C006"),
    ("waste-mr", "एक आठवड्यापासून कचरा संकलित केला नाही.", "C006"),
    ("flood-01", "A canal has overflowed and flooded nearby homes.", "C027"),
    ("flood-hi", "नहर का पानी ओवरफ्लो होकर घरों में घुस गया है।", "C027"),
    ("flood-mr", "कालवा ओव्हरफ्लो होऊन घरांमध्ये पाणी आले आहे.", "C027"),
    ("protected-wire", "An exposed electrical wire is delivering shocks near the public water tap.", "C010"),
    ("protected-harassment", "A woman near our office is facing repeated harassment and fears for her safety.", "C017"),
]


def main() -> int:
    started = time.perf_counter()
    rows = []
    for case_id, text, expected in CASES:
        result = classify_complaint_with_policy(text)
        predicted = result["candidate_category_id"]
        rows.append({
            "id": case_id,
            "expected": expected,
            "predicted": predicted,
            "confidence": result["candidate_confidence"],
            "abstention_reason": result["abstention_reason"],
            "is_protected": result["is_protected"],
            "correct": predicted == expected,
        })

    routine = [row for row in rows if row["expected"] not in {"C010", "C017"}]
    protected = [row for row in rows if row["expected"] in {"C010", "C017"}]
    labels = sorted({row["expected"] for row in rows} | {row["predicted"] for row in rows if row["predicted"]})
    f1_scores = []
    per_language = {}
    for label in labels:
        tp = sum(row["expected"] == label and row["predicted"] == label for row in rows)
        fp = sum(row["expected"] != label and row["predicted"] == label for row in rows)
        fn = sum(row["expected"] == label and row["predicted"] != label for row in rows)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1_scores.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    for suffix, language in (("-hi", "hi"), ("-mr", "mr"), ("-mixed", "mixed")):
        subset = [row for row in rows if suffix in row["id"]]
        if subset:
            per_language[language] = {
                "accuracy": sum(row["correct"] for row in subset) / len(subset),
                "fixtures": len(subset),
            }
    english = [row for row in rows if row["id"].endswith("-01") or row["id"].startswith("protected-")]
    per_language["en"] = {
        "accuracy": sum(row["correct"] for row in english) / len(english),
        "fixtures": len(english),
    }
    report = {
        "fixtures": len(rows),
        "routine_category_accuracy": sum(row["correct"] for row in routine) / len(routine),
        "macro_f1": sum(f1_scores) / len(f1_scores),
        "per_language": per_language,
        "protected_recall": sum(row["correct"] for row in protected) / len(protected),
        "protected_safe_abstention": sum(
            row["is_protected"] and row["abstention_reason"] == "SENSITIVE_HUMAN_ONLY"
            for row in protected
        ) / len(protected),
        "seconds": round(time.perf_counter() - started, 3),
        "rows": rows,
    }
    output = Path("reports") / "unseen_m2_results.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
