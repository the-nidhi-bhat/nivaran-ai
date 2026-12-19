"""Score frozen synthetic v1 in isolation. No model switch or label tuning."""
import argparse
from collections import Counter
import json
import math
import os
from statistics import mean, median
import time

from app.intake.protection import analyze_protected_disclosure
from app.intake.service import IntakeInput, IntakeService
from app.llm.candidates import fixtures, SyntheticTrial, _master, private_predict, VERSION


def latency(samples):
    if not samples:
        return None
    return dict(n=len(samples), median_ms=round(median(samples),3),
                p95_ms=round(sorted(samples)[math.ceil(.95*len(samples))-1],3))


def peak_mb():
    import sys
    if sys.platform != "win32":
        import resource
        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1)
    import ctypes as c
    data = (c.c_size_t * 12)()
    handle = c.c_void_p(-1)
    if c.windll.psapi.GetProcessMemoryInfo(handle, c.byref(data), c.sizeof(data)):
        return round(data[1]/2**20,1)


def metrics(rows):
    if not rows:
        return {"n":0}
    labels = {r[1] for r in rows if r[1]}
    f1 = []
    for label in labels:
        tp = sum(t == p == label for _, t, p in rows)
        f1.append(2*tp/sum((t == label)+(p == label) for _, t, p in rows))
    return dict(n=len(rows), exact=round(mean(t == p for _, t, p in rows),4),
                macro_f1=round(mean(f1),4) if f1 else None,
                language={lang:round(mean(t == p for l,t,p in rows if l==lang),4)
                          for lang in sorted({r[0] for r in rows})},
                abstained_correctly=sum(t is p is None for _,t,p in rows),
                must_abstain=sum(t is None for _,t,p in rows))


def run(provider, limit):
    service = IntakeService()
    trial = SyntheticTrial(provider) if provider in ("gemini","groq") else None
    master = _master()
    protected = {r["category_id"] for r in master if "True" in (r["sensitive"],r["identity_hiding"])}
    rows, timing, modes, checks = [], [], Counter(), Counter()
    if not 1 <= limit <= 150:
        raise ValueError("Limit must be 1 to 150")
    for i, (lang, text, expected) in enumerate(fixtures()[:min(limit,90 if trial else 150)]):
        start = time.perf_counter()
        if provider == "offline":
            draft = service.build_structured_draft(IntakeInput(text, lang))
            prediction = draft["candidate_category_id"]
            hold = analyze_protected_disclosure(text, master)["requires_restricted_review"]
            checks["protected_total"] += expected in protected
            checks["protected_misses"] += expected in protected and not hold
            checks["routine_holds"] += expected is not None and expected not in protected and hold
            checks["clarification_present"] += expected is None and bool(draft["open_questions"])
            checks["duration_extracted"] += expected == "C003" and any(
                x in text and ("3" in x or "३" in x) for x in draft["extracted_facts"])
            checks["facts_without_source"] += sum(str(fact).casefold() not in text.casefold()
                                                   for fact in draft["extracted_facts"])
            checks["facts_total"] += len(draft["extracted_facts"])
        else:
            result = trial.evaluate(i) if trial else private_predict(text)
            modes[result.mode] += 1
            checks["actual_inferences"] += result.real_call
            if not result.ok:
                backup = service.build_structured_draft(IntakeInput(text, lang))
                checks["fallback_runs"] += 1
                checks["fallback_correct"] += backup["candidate_category_id"] == expected
                if result.mode in ("http_401","http_403","http_429","missing_key","circuit_open"):
                    break
                continue
            prediction = result.structured["category_id"]
            assert prediction is None or prediction in {r["category_id"] for r in master}
            checks["accepted_schema"] += 1
            checks["raw_protected_misses"] += expected in protected and prediction not in protected
        rows.append((lang, expected, prediction))
        timing.append(1000*(time.perf_counter()-start))
    return {"provider":trial.model if trial else VERSION if provider=="sparse" else "offline",
            "scores":metrics(rows), "first_ms":round(timing[0],3) if timing else None,
            "warm":latency(timing[1:]),"checks":dict(checks),"modes":dict(modes),
            "http_attempts":trial.attempts if trial else 0,"peak_process_mb":peak_mb()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=["sparse","offline","gemini","groq"])
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    os.environ["NIVARAN_USE_E5"] = "0"
    print(json.dumps(run(args.provider, args.limit or (1 if args.provider in ("gemini","groq") else 150)),indent=2))
