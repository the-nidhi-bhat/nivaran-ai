"""Development queries about specific public synthetic records. No evaluator files are used."""
import argparse
import json
from statistics import median
from time import perf_counter

from app.retrieval import embed, index, query

CONTROLS = [
    ("GRV-00001", "Broken shelter roof and missing seats at Bhokar Town bus stand"),
    ("GRV-00002", "Thara mein pashu doctor ki scheduled visit nahi hui"),
    ("GRV-00005", "Kinwat Town ke public area mein kachra jama hai"),
    ("GRV-00007", "Bahadarpura welfare application status is stuck for weeks"),
    ("GRV-00008", "Hadgaon Town मधील रेशन वाटपात अडचण"),
    ("GRV-00009", "Bahadarpura येथील सार्वजनिक शौचालय साफ होत नाही"),
]
NEGATIVES = ["Plot the orbit of Neptune", "एक काल्पनिक कविता लिखो", "piano chord progression"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("strategy", choices=["bm25", "dense", "hybrid"])
    strategy = parser.parse_args().strategy
    built = index.build_corpus() if strategy == "bm25" else index.load_or_build()
    by_id = {row["grievance_id"]: passage for row, passage in zip(built["records"], built["passages"], strict=True)}
    recalls = {k: [] for k in (1, 3, 5)}
    reciprocal, elapsed, rejections = [], [], []
    for target, text in CONTROLS + [(None, q) for q in NEGATIVES]:
        start = perf_counter()
        vector = None if strategy == "bm25" else embed.encode([text], "query")[0]
        rows, _ = query._rank_candidates(text, built, vector, k=5, threshold=query.DEFAULT_MIN_COSINE,
                                         strategy=strategy, min_bm25_score=query.MIN_BM25_SCORE)
        elapsed.append((perf_counter() - start) * 1000)
        ids = [r["historical_grievance_id"] for r in rows]
        if target is None:
            rejections.append(not ids)
            continue
        relevant = {key for key, passage in by_id.items() if passage == by_id[target]}
        for k in recalls:
            recalls[k].append(len(relevant.intersection(ids[:k])) / len(relevant))
        reciprocal.append(next((1/rank for rank, key in enumerate(ids, 1) if key in relevant), 0))
    print(json.dumps({"strategy": strategy, "labeled_queries": len(CONTROLS),
        "recall": {k: sum(v)/len(v) for k, v in recalls.items()}, "MRR@5": sum(reciprocal)/len(reciprocal),
        "negative_rejections": sum(rejections), "negative_queries": len(rejections),
        "median_query_ms": round(median(elapsed), 2), "excluded_protected": built["stats"]["excluded_protected"]}))


if __name__ == "__main__":
    main()
