"""Open synthetic case-ID probes and controlled incident grouping checks."""
from itertools import combinations
import json
import time
import os
import math
from statistics import median
from statistics import mean
from unittest.mock import patch

if __package__:
    from .accept_models import peak_mb
else:
    from accept_models import peak_mb
from app import insights
from app.retrieval import index, query

PROBES = {
    "bus shelter damaged roof Bhokar Town": "GRV-00001",
    "Thara पशुवैद्य scheduled visit": "GRV-00002",
    "Kinwat Town litter public area": "GRV-00005",
    "Bahadarpura welfare application unchanged": "GRV-00007",
    "Hadgaon Town राशन distribution": "GRV-00008",
    "Bahadarpura public शौचालय cleaned": "GRV-00009",
    "open plot dumped garbage Jamb": "GRV-00012",
    "Rui नाली जाम water stagnating": "GRV-00013",
    "Ardhapur Town ration distribution": "GRV-00014",
    "Pathrad school washroom broken": "GRV-00015",
    "Tamsa irregular पाणी supply": "GRV-00016",
}


EXPANDED = {
    "Pimparkhed incorrect department routing": {"GRV-00017"},
    "Mukhed Town सड़क के पास damaged pipe": {"GRV-00020"},
    "Wai agricultural extension visit": {"GRV-00022"},
    "Kinwat Town पाईप गळती": {"GRV-00023"},
    "Lahan drainage problem returned": {"GRV-00024"},
    "Jamb पावसानंतर drain overflowing": {"GRV-00025"},
    "Sindhi public facility sanitation problem": {"GRV-00026"},
    "Umri Town water colour looks wrong": {"GRV-00028"},
    "Wazirabad bus stop board gone": {"GRV-00029"},
    "Pangri park benches broken": {"GRV-00030"},
    "Narsi residence certificate pending": {"GRV-00031"},
    "Mudkhed Town फुटपाथ तुटला": {"GRV-00033"},
    "Malegaon welfare scheme status delay": {"GRV-00034"},
    "ration distribution at Hadgaon Town and Ardhapur Town": {"GRV-00008","GRV-00014"},
}


def retrieval(strategy="bm25", probes=None):
    from app.retrieval import embed
    started = time.perf_counter()
    corpus = index.build_corpus() if strategy == "bm25" else index.load_or_build()
    assert corpus["stats"]["excluded_protected"] > 0
    build_ms = (time.perf_counter()-started)*1000
    ranks, times = [], []
    recalls = {k:[] for k in (1,3,5)}
    for text, expected in (probes or PROBES).items():
        targets = {expected} if isinstance(expected,str) else expected
        assert targets <= {r["grievance_id"] for r in corpus["records"]}
        t = time.perf_counter()
        matches, _ = query._rank_candidates(
            text, corpus, None if strategy == "bm25" else embed.encode([text], "query")[0],
            k=5, threshold=query.DEFAULT_MIN_COSINE, strategy=strategy, min_bm25_score=query.MIN_BM25_SCORE)
        times.append((time.perf_counter()-t)*1000)
        ids = [row["historical_grievance_id"] for row in matches]
        assert len(ids) == len(set(ids))
        ranks.append(next((i for i,gid in enumerate(ids,1) if gid in targets),0))
        for k in recalls:
            recalls[k].append(len(targets.intersection(ids[:k]))/len(targets))
    return {"queries":len(ranks), "execution_failure_rate":0, "peak_process_mb":peak_mb(),
            "fallback":"direct ranking, failures abort this gate", "target_ranks_zero_if_missing":ranks,
            "index_prepare_ms":round(build_ms,2), "matrix_mb":corpus["stats"].get("matrix_mb",0),
            "cache_hit":corpus["stats"].get("cache_hit"), "digest":corpus["stats"]["dataset_digest"],
            "median_ms":round(median(times),2), "p95_ms":round(sorted(times)[math.ceil(.95*len(times))-1],2),
            "miss_at_5":ranks.count(0), "mrr_at_5":mean(1/r if r else 0 for r in ranks),
            **{f"recall_at_{k}":mean(values) for k,values in recalls.items()}}


def grouping(live=False):
    # Scores are controlled inputs to isolate the grouping logic from E5 quality.
    def case(gid, locality="L", day=1, **flags):
        return dict(grievance_id=gid, category_id="C003", status="ASSIGNED",
                    description_redacted={
                        "A": "Water pipe leaking by the school gate",
                        "B": "स्कूल के गेट पर पानी का पाइप लीक है",
                        "D": "पाण्याच्या पाइपला बाजारात गळती लागली आहे",
                        "E": "The water pipe at the market is leaking",
                        "J": "The hospital tank overflows daily",
                    }.get(gid, "Water pipe leaking by the school gate"),
                    created_at=f"2026-02-{day:02d}T12:00:00Z",
                    geographic_scope=dict(district_code="D", subdistrict_code="S",
                                          locality_code=locality), **flags)
    cases = [case("A"), case("B"), case("C", day=6), case("D", "N"),
             case("E", "N"), case("F", protected_disclosure_review=True),
             case("G", sensitive=True), case("H", identity_hiding=True),
             case("I"), case("I", sensitive=True), case("J"),
             case("K", locality=None, day=12)]
    def score(texts):
        assert set(texts) == set("ABDEJ")
        return ({pair: 0.82 if "J" in pair else 0.94
                for pair in combinations(sorted(texts), 2)}, {"available":True, "model":"controlled"})
    from contextlib import nullcontext
    with nullcontext() if live else patch.object(insights, "_semantic_pair_scores", score):
        analysis = insights.incident_analysis(cases)
        if not analysis["semantic_available"]:
            raise RuntimeError("Semantic grouping unavailable")
        groups = analysis["candidates"]
    actual = {pair for g in groups for pair in combinations(sorted(g["grievance_ids"]), 2)}
    expected = {("A","B"), ("D","E")}
    return {"controlled_pairs" if not live else "live_pairs":len(actual), "precision":len(actual & expected)/max(1,len(actual)),
            "recall":len(actual & expected)/len(expected), "f1":2*len(actual & expected)/(len(actual)+len(expected)),
            "false_positives": sorted(actual-expected), "misses":sorted(expected-actual),
            "member_ids":sorted({gid for pair in actual for gid in pair})}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-e5", action="store_true", help="Use only the locally cached model")
    args = parser.parse_args()
    if args.live_e5:
        from complete_backend import available_mb
        free = available_mb()
        if free is None or free < 4096:
            print(json.dumps(dict(blocked="memory", available_mb=free, required_mb=4096)))
            raise SystemExit(2)
        os.environ.update(NIVARAN_USE_E5="1", NIVARAN_E5_BATCH_SIZE="2",
                          HF_HUB_OFFLINE="1", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
    results = {"bm25":retrieval(), "expanded":retrieval(probes=EXPANDED), "grouping_logic":grouping()}
    if args.live_e5:
        results["available_before_mb"] = free
        for strategy in ("dense","hybrid"):
            results[strategy] = retrieval(strategy)
            results[strategy+"_expanded"] = retrieval(strategy,EXPANDED)
        results["live_grouping"] = grouping(True)
        results["peak_process_mb"] = peak_mb()
        results["default"] = "bm25"
        results["hybrid_improved"] = all(
            results["hybrid"+suffix][metric] >= results[base][metric]
            for suffix,base in [("","bm25"),("_expanded","expanded")]
            for metric in ("recall_at_1","recall_at_3","recall_at_5","mrr_at_5")
        ) and results["hybrid_expanded"]["mrr_at_5"] > results["expanded"]["mrr_at_5"]
        from app.retrieval import embed
        embed.reset()
    print(json.dumps(results, indent=2))
