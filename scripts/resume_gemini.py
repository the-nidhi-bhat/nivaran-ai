"""Durable, synthetic-only Gemini comparison. The old aggregate has no row identities."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import time

from accept_models import IntakeInput, IntakeService, SyntheticTrial, fixtures, metrics, latency, peak_mb


def save(path, data):
    temp = path.with_suffix(".tmp")
    with temp.open("w", encoding="utf8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())
    from complete_backend import replace_checkpoint
    replace_checkpoint(temp, path)


def summarize(events, model, offset):
    samples = fixtures()[:90]
    latest = {e["id"]:e for e in events}
    rows = list(latest.values())
    valid = [e for e in rows if e["mode"] == "validated"]
    fallback = [e for e in rows if e["mode"] != "validated"]
    real = [e for e in rows if e["inference"]]
    def score(group, field):
        return metrics([(e["lang"], e["expected"], e[field]) for e in group])
    return dict(model=model, fixture="validation_v1", offset=offset, requested=90,
                attempted=len(rows), unattempted=90-len(rows), validated=len(valid),
                retryable_503=[e["id"] for e in rows if e["mode"]=="http_503"],
                rejected=len(real)-len(valid), failed=len(rows)-len(real),
                inference_coverage=len(real)/90, validated_coverage=len(valid)/90,
                actual_inferences=sum(e["inference"] for e in events),
                http_attempts=sum(e["requests"] for e in events),
                outcomes=dict(Counter(e["mode"] for e in events)),
                language={lang:{key:sum(e["lang"] == lang for e in group)
                                for key,group in (("attempted",rows),("validated",valid),("actual",real))}
                          for lang in sorted({s[0] for s in samples})},
                grounding_rejection_rate=sum(e["mode"]=="ungrounded" for e in real)/len(real) if real else None,
                conditional=score(valid,"prediction"), end_to_end=score(rows,"final"),
                offline_paired=score(rows,"offline"), fallback=score(fallback,"offline"),
                fallback_correct=sum(e["offline"]==e["expected"] for e in fallback),
                latency=latency([e["ms"] for e in real]), warm=latency([e["ms"] for e in real[1:]]),
                peak_process_mb=peak_mb(), retry_at_epoch=events[-1]["retry_at"] if events else 0)


def resume(folder, offset=22, limit=90, pause=4, fill=False, retry_503=None, report_only=False):
    if not 0 <= offset < 90 or not 1 <= limit <= 90:
        raise ValueError("Invalid range")
    folder.mkdir(parents=True, exist_ok=True)
    trial = SyntheticTrial("gemini")
    path = folder / (trial.model+"-v1.json")
    events = json.loads(path.read_text()) if path.exists() else []
    samples = fixtures()[:90]
    approved = {f"v1-{i:03d}":(lang,label) for i,(lang,_,label) in enumerate(samples)}
    if any(approved.get(e["id"]) != (e["lang"],e["expected"]) for e in events):
        raise ValueError("Checkpoint fixture mismatch")
    latest = {e["id"]:e for e in events}
    if retry_503 and latest.get(retry_503,{}).get("mode") != "http_503":
        raise ValueError("Only a currently failed HTTP 503 fixture may be retried")
    if report_only:
        report = dict(summarize(events,trial.model,offset),stop="checkpoint")
        original = folder/"gemini-summary.json"
        report["peak_process_mb"] = None
        if original.exists():
            report["recorded_peak_mb"] = json.loads(original.read_text()).get("peak_process_mb")
        return report
    if len(latest)==90 and not retry_503 and all(
            e["inference"] or e["mode"]=="http_503" for e in latest.values()):
        return resume(folder,offset,report_only=True)
    service = IntakeService()
    done = {e["id"] for e in events if e["inference"] or e["mode"] in
            ("invalid_schema","ungrounded","invalid_category")}
    reason = "range_complete"
    pending = events and events[-1]["retry_at"] > time.time()
    if pending or not os.getenv("NIVARAN_TRIAL_GEMINI_KEY"):
        reason = "cooldown" if pending else "missing_key"
    else:
        calls = 0
        order = list(range(offset,90))
        if fill or retry_503:
            order.extend(range(offset))
        for i in order:
            lang,text,label = samples[i]
            uid = f"v1-{i:03d}"
            if retry_503 and uid != retry_503:
                continue
            if not retry_503 and latest.get(uid,{}).get("mode")=="http_503":
                continue
            if uid in done:
                continue
            if calls >= limit:
                reason = "limit"
                break
            if calls:
                time.sleep(pause)
            offline = service.build_structured_draft(IntakeInput(text,lang))["candidate_category_id"]
            before = trial.attempts
            result = trial.evaluate(i)
            if trial.attempts == before:
                reason = result.mode
                break
            calls += 1
            prediction = result.structured.get("category_id") if result.ok else None
            events.append(dict(id=uid, lang=lang, expected=label, prediction=prediction,
                               offline=offline, final=prediction if result.ok else offline,
                               inference=result.real_call, mode=result.mode, ms=result.latency_ms,
                               requests=trial.attempts-before, retry_at=trial.retry_at, epoch=time.time()))
            if retry_503:
                original = path.with_suffix(".original.json")
                if not original.exists():
                    import shutil
                    for source in (path,folder/"gemini-summary.json",folder/"gemini.md"):
                        if source.exists():
                            shutil.copyfile(source,source.with_suffix(".original"+source.suffix))
            save(path, events)
            if result.mode.startswith("http_4") or trial.failures >= 3:
                reason = result.mode
                break
    report = dict(summarize(events, trial.model, offset), stop=reason)
    save(folder/"gemini-summary.json", report)
    (folder/"gemini.md").write_text("# Gemini synthetic benchmark\n\n" +
        "\n".join(f"- {key} = {value}" for key,value in report.items()), encoding="utf8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offset",type=int,default=22)
    parser.add_argument("--limit",type=int,default=90)
    parser.add_argument("--report-only",action="store_true")
    parser.add_argument("--retry-503")
    parser.add_argument("--fill",action="store_true")
    args = parser.parse_args()
    os.environ["NIVARAN_USE_E5"] = "0"
    print(json.dumps(resume(Path("test-results/backend-acceptance"), args.offset, args.limit, fill=args.fill, retry_503=args.retry_503,
                            report_only=args.report_only)))
