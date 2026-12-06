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
            rows.append(dict(
                group=group, expected=expected, protected=protected,
                predicted=value["category_suggestion"]["category_id"],
                review=value["structured_extraction"]["is_protected"],
                ms=round(1000 * (time.monotonic() - started)),
                engine=(value["graph_execution"] or {}).get("engine"),
                retrieval=value["retrieval_evidence"].get("mode"),
                model=llm.get("model_id"), mode=llm["mode"], real=llm["real_call"],
                advisory=llm["structured"], error=llm["error"],
            ))
    print(json.dumps(dict(
        cases=rows, correct=sum(r["predicted"] == r["expected"] for r in rows),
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
