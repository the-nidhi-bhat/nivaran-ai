"""Open development probes only. Never load independent evaluator inputs."""
from collections import Counter
import csv
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
DATA = ROOT / "data"
PROBES = {
    "Pipeline leakage": (
        "The supply pipe is leaking beside the market.",
        "बाजार के पास पानी की पाइपलाइन लीक हो रही है।",
        "बाजाराजवळ पाण्याच्या पाइपमधून गळती होते.",
    ),
    "Irregular water supply": (
        "Water supply stops every morning before the tanks fill.",
        "सुबह नल में पानी नहीं आता है।",
        "सकाळी नळाला पाणी येत नाही.",
    ),
    "Streetlight not working": (
        "The streetlight at the school gate is not working.",
        "स्कूल के सामने स्ट्रीट लाइट बंद है।",
        "शाळेजवळ रस्त्यावरील दिवा बंद आहे.",
    ),
    "Missed waste collection": (
        "Garbage has not been collected at the bus stop for three days.",
        "बस स्टॉप से कचरा उठाया नहीं गया।",
        "बस थांब्यावरचा कचरा उचलला नाही.",
    ),
    "Potholes / damaged roads": (
        "Multiple potholes have damaged the road to the clinic.",
        "अस्पताल की सड़क पर बहुत गड्ढे हैं।",
        "दवाखान्याजवळ रस्त्यावर खड्डे पडले आहेत.",
    ),
}


def evaluate():
    os.environ.update(NIVARAN_USE_E5="0", NIVARAN_LLM_PROVIDER="none", HF_HUB_OFFLINE="1")
    from app.intake.service import IntakeInput, IntakeService

    with (DATA / "grievance_category_master.csv").open(encoding="utf-8-sig") as file:
        master = {r["subcategory"]: r for r in csv.DictReader(file)}
    allowed = {r["category_id"] for r in master.values()
               if all(r[key].lower() == "false" for key in ("sensitive", "identity_hiding"))}
    service = IntakeService(data_dir=DATA, k=5)
    rows = []
    for name, examples in PROBES.items():
        expected = master[name]["category_id"]
        if expected not in allowed:
            raise ValueError("Probe requires a routine category")
        for language, text in zip(("en", "hi", "mr"), examples, strict=True):
            draft = service.build_structured_draft(IntakeInput(text, language))
            retrieval = draft["retrieval_context"]
            if retrieval["ranking_method"] != "bm25" or retrieval["retrieval_status"] == "NO_RESULTS":
                raise ValueError("BM25 unavailable")
            ranked = [r["category_id"] for r in retrieval["results"]]
            if not set(ranked) <= allowed:
                raise ValueError("Protected result")
            rank = ranked.index(expected) + 1 if expected in ranked else 0
            rows.append((language, expected, draft["candidate_category_id"], rank))

    def report(group):
        n = len(group)
        truth = Counter(y for _, y, _, _ in group)
        predicted = Counter(p for _, _, p, _ in group)
        correct = Counter(y for _, y, p, _ in group if y == p)
        return {
            "n": n, "candidate_accuracy": sum(correct.values()) / n,
            "macro_f1": sum(2 * correct[y] / (truth[y] + predicted[y]) for y in truth) / len(truth),
            "no_candidate": predicted[None],
            "category_hit_at_k": {k: sum(0 < r <= k for *_, r in group) / n for k in (1, 3, 5)},
            "category_mrr_at_5": sum(1/r for *_, r in group if r) / n,
        }

    return {lang: report([r for r in rows if lang == "all" or r[0] == lang])
            for lang in ("all", "en", "hi", "mr")}


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
