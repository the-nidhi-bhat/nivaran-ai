"""Open synthetic case-ID probes and controlled incident grouping checks."""
from itertools import combinations
import json
from statistics import mean
from unittest.mock import patch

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


def retrieval(strategy="bm25"):
    from app.retrieval import embed
    corpus = index.build_corpus() if strategy == "bm25" else index.load_or_build()
    ranks = []
    for text, expected in PROBES.items():
        assert expected in corpus["ids"]
        matches, _ = query._rank_candidates(
            text, corpus, None if strategy == "bm25" else embed.encode([text], "query")[0],
            k=5, threshold=query.DEFAULT_MIN_COSINE, strategy=strategy, min_bm25_score=query.MIN_BM25_SCORE)
        ids = [row["historical_grievance_id"] for row in matches]
        ranks.append(ids.index(expected)+1 if expected in ids else 0)
    return {"queries":len(ranks), "target_ranks_zero_if_missing":ranks,
            "mrr_at_5":mean(1/r if r else 0 for r in ranks),
            **{f"hit_at_{k}":mean(0 < r <= k for r in ranks) for k in (1,3,5)}}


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
             case("I"), case("I", sensitive=True), case("J")]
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
            "recall":len(actual & expected)/len(expected), "identities_retained":len(cases)}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-e5", action="store_true", help="Use only the locally cached model")
    args = parser.parse_args()
    results = {"bm25":retrieval(), "grouping_logic":grouping()}
    if args.live_e5:
        results.update(dense=retrieval("dense"), hybrid=retrieval("hybrid"), live_grouping=grouping(True))
    print(json.dumps(results, indent=2))
