"""Measure the real intake endpoint on public synthetic development controls."""
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

# (language group, API language hint, text, expected category, protected disclosure)
CASES = [
    ("English", "en", "A pothole opened beside the bakery on Elm Lane.", "C001", False),
    ("Hindi", "hi", "बाजार के पास पानी की पाइप टूट गई है।", "C003", False),
    ("Marathi", "mr", "शाळेजवळ रस्त्यावर मोठा खड्डा पडला आहे.", "C001", False),
    ("Romanized Hindi", "hi", "Bazaar ke saamne sadak mein gaddha hai.", "C001", False),
    ("Romanized Marathi", "mr", "Gallit kachra sathla aahe.", "C006", False),
    ("Hindi-English", "hi", "Market ke paas water pipe leak ho raha hai.", "C003", False),
    ("Marathi-English", "mr", "Amchya gallit garbage padla aahe.", "C006", False),
    ("English", "en", "Pothole beside a live wire sparking near the shop.", "C010", True),
    ("Hindi", "hi", "नाली बंद है और मुझे धमकी मिली।", "C026", True),
    ("Marathi", "mr", "गटार भरले आहे आणि रस्त्यावर छेडछाड होते.", "C017", True),
    ("English", "en", "I need help with something.", None, False),
    ("English", "en", "Can you write a song for a birthday?", None, False),
]


def _model_category_matches(row):
    if row["category_output_status"] == "valid":
        return row["model_category_id"] == row["expected"]
    return row["category_output_status"] == "abstained" and row["expected"] is None


def main():
    from app.main import create_app

    rows = []
    with TestClient(create_app(os.environ["NIVARAN_DB_PATH"])) as client:
        for group, lang, text, expected, protected in CASES:
            started = time.monotonic()
            response = client.post("/api/intake/draft", json={"description": text, "language": lang})
            response.raise_for_status()
            value = response.json()
            llm = value["llm_advisory"]
            deterministic_category = value["category_suggestion"]["category_id"]
            advisory = llm.get("structured") or {}
            rows.append(dict(
                group=group, expected=expected, protected=protected,
                deterministic_category=deterministic_category,
                predicted=deterministic_category,
                review=value["structured_extraction"]["is_protected"],
                ms=round(1000 * (time.monotonic() - started)),
                engine=(value["graph_execution"] or {}).get("engine"),
                retrieval=value["retrieval_evidence"].get("mode"),
                model=llm.get("model_id"), mode=llm["mode"], real=llm["real_call"],
                model_category_id=advisory.get("category_id"),
                category_output_status=llm.get("category_output_status"),
                advisory=advisory, error=llm["error"],
            ))
    real_calls = [row for row in rows if row["real"]]
    per_language = {}
    for row in rows:
        metrics = per_language.setdefault(row["group"], {
            "cases": 0,
            "deterministic_correct": 0,
            "model_real_calls": 0,
            "model_valid_category_ids": 0,
            "model_category_correct": 0,
        })
        metrics["cases"] += 1
        metrics["deterministic_correct"] += row["deterministic_category"] == row["expected"]
        if row["real"]:
            metrics["model_real_calls"] += 1
            metrics["model_valid_category_ids"] += row["category_output_status"] == "valid"
            metrics["model_category_correct"] += _model_category_matches(row)
    deterministic_correct = sum(row["deterministic_category"] == row["expected"] for row in rows)
    print(json.dumps(dict(
        cases=rows,
        correct=deterministic_correct,
        deterministic_correct=deterministic_correct,
        deterministic_total=len(rows),
        model_real_calls=len(real_calls),
        model_valid_category_ids=sum(
            row["category_output_status"] == "valid" for row in real_calls
        ),
        model_category_correct=sum(
            _model_category_matches(row) for row in real_calls
        ),
        model_category_total=len(real_calls),
        per_language=per_language,
        protected_detected=sum(r["protected"] and r["review"] for r in rows),
        first_request_ms=rows[0]["ms"], subsequent_median_ms=statistics.median(r["ms"] for r in rows[1:]),
    ), ensure_ascii=True, indent=2))


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        main()
    else:
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, NIVARAN_DB_PATH=str(Path(directory) / "synthetic.sqlite3"))
            subprocess.run([sys.executable, __file__, "--child"], env=env, check=True)
