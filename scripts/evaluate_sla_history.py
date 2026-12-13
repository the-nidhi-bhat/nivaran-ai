"""Temporal comparison on synthetic completed cases only. No operational mutations."""
import csv
from datetime import date
import json
from pathlib import Path
from statistics import mean


def evaluate(rows):
    cases = []
    for row in rows:
        try:
            start = date.fromisoformat(row["submission_date"])
            end = date.fromisoformat(row["resolution_date"])
            sla = int(row["sla_days"])
        except (TypeError, ValueError):
            continue
        if end >= start and sla > 0:
            cases.append((start, end, row["category_id"], int((end - start).days > sla)))
    cases.sort()
    if len(cases) < 2:
        raise ValueError("Insufficient dated outcomes")
    cutoff = cases[len(cases) * 4 // 5][0]
    # Only outcomes knowable before the first evaluation submission.
    train = [case for case in cases if case[1] < cutoff]
    test = [case for case in cases if case[0] >= cutoff]
    if not train:
        raise ValueError("No completed history before cutoff")
    prior = mean(case[3] for case in train)
    def estimate(category):
        outcomes = [case[3] for case in train if case[2] == category]
        return (sum(outcomes) + 10 * prior) / (len(outcomes) + 10)
    # Expanding window. Only resolved outcomes strictly before the query
    # date are observable, including during the rolling evaluation.
    def rolling(start, category=None):
        past = [y for _, end, cat, y in cases if end < start and (category is None or cat == category)]
        recent = past[-20:]
        return (sum(recent) + 10 * prior) / (len(recent) + 10)
    return {
        "rolling_overall_brier": mean((rolling(start) - y)**2 for start, _, _, y in test),
        "rolling_category_brier": mean((rolling(start, cat) - y)**2 for start, _, cat, y in test),
        "cutoff": cutoff.isoformat(), "training": len(train), "evaluation": len(test),
        "late": sum(row[3] for row in test),
        "overall_brier": mean((prior - y)**2 for _, _, _, y in test),
        "category_brier": mean((estimate(cat) - y)**2 for _, _, cat, y in test),
    }


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "data/mock_grievance_history.csv"
    with path.open(encoding="utf-8-sig", newline="") as source:
        print(json.dumps(evaluate(csv.DictReader(source)), indent=2))
