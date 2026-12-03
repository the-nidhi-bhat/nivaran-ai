"""Explainable *baseline* insights. Not embeddings, not a validated predictive ML model."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import re

STOP = {"and","the","are","have","for","there","with","from","was","near","in","our","this","that","please","has","not","no","at","of","to","it","my","a","is","on","we","be","due","need","very","been","by"}

def words(s: str) -> set[str]:
    return {w for w in re.findall(r"[\w]+", s.lower(), flags=re.UNICODE) if len(w)>2 and w not in STOP}

def case_memory(complaint: dict, history: list[dict], limit: int=5):
    """Lexical retrieval fallback, NOT vector RAG. Never return identity-hidden past-case content."""
    q=words(complaint['description_redacted']); results=[]
    for row in history:
        if row['identity_hiding'] or row['sensitive']:
            continue
        other=words(row['complaint_text']); similarity=len(q & other)/max(1,len(q|other))
        category_match = row['category_id']==complaint['category_id']
        loc_match = row['broad_location_taluka'].casefold()==complaint['broad_location'].casefold()
        score=round(0.65*similarity+0.25*category_match+0.10*loc_match,3)
        if score>0:
            results.append({'historical_grievance_id':row['grievance_id'],'category_id':row['category_id'],
                'score':score,'past_status':row['status'],'resolution_text':row['resolution_text'],
                'basis':'lexical_overlap + category + exact broad_taluka'})
    return sorted(results,key=lambda r:r['score'],reverse=True)[:limit]

def _parse_dt(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except Exception:
        return None


def _semantic_pair_scores(texts_by_id: dict[str, str]) -> dict[tuple[str, str], float]:
    """Best-effort semantic similarity; advisory only, never fabricated."""
    ids = list(texts_by_id.keys())
    if len(ids) < 2:
        return {}
    try:
        from app.retrieval import embed
        texts = [embed.normalize_text(texts_by_id[i]) for i in ids]
        vecs = embed.encode(texts, 'passage')
        scores = {}
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a, b = ids[i], ids[j]
                scores[(a, b)] = round(float(vecs[i] @ vecs[j]), 4)
        return scores
    except Exception:
        return {}


def incident_candidates(cases: list[dict], *, time_window_hours: int = 72):
    """Explainable candidate incident groups. Proposals only: never merge/delete tickets."""
    groups = {}
    by_id = {}
    for case in cases:
        gid = case.get('grievance_id')
        if not gid or case.get('status') == 'DRAFT' or case.get('identity_hiding') or case.get('sensitive'):
            continue
        by_id[gid] = case
        key = (case.get('category_id', ''), str(case.get('broad_location', '')).strip().casefold())
        groups.setdefault(key, []).append(gid)

    out = []
    for (cat, location), ids in groups.items():
        if len(ids) < 2:
            continue
        ids = sorted(ids)
        member_cases = [by_id[i] for i in ids]
        signals = ['same_category', 'same_broad_locality']
        evidence = {
            'category_match': True,
            'geographic_match': 'exact_broad_location',
            'broad_location': location,
            'member_count': len(ids),
        }

        # Temporal evidence (deterministic)
        times = []
        for c in member_cases:
            dt = _parse_dt(c.get('created_at') or c.get('submission_date'))
            if dt:
                times.append(dt)
        if len(times) >= 2:
            span_hours = round((max(times) - min(times)).total_seconds() / 3600, 2)
            evidence['temporal_span_hours'] = span_hours
            evidence['temporal_window_hours'] = time_window_hours
            evidence['temporal_overlap'] = span_hours <= time_window_hours
            if span_hours <= time_window_hours:
                signals.append('temporal_proximity')

        # Semantic evidence (best-effort, advisory, no raw text exposed)
        texts_by_id = {c['grievance_id']: (c.get('description_redacted') or c.get('complaint_text') or '') for c in member_cases}
        texts_by_id = {k: v for k, v in texts_by_id.items() if str(v).strip()}
        sem_scores = _semantic_pair_scores(texts_by_id) if len(texts_by_id) >= 2 else {}
        if sem_scores:
            vals = list(sem_scores.values())
            evidence['semantic_evidence'] = {
                'available': True,
                'max_cosine': max(vals),
                'avg_cosine': round(sum(vals) / len(vals), 4),
                'pair_count': len(vals),
                'advisory_only': True,
            }
            if max(vals) >= 0.80:
                signals.append('semantic_similarity_advisory')
        else:
            evidence['semantic_evidence'] = {'available': False, 'advisory_only': True}

        out.append({
            'candidate_key': f'{cat}:{location}',
            'category_id': cat,
            'broad_location': location,
            'grievance_ids': ids,
            'count': len(ids),
            'status': 'REVIEW_REQUIRED',
            'reason': 'Deterministic candidate group: ' + ', '.join(signals) + '. Officer review required; no grievances merged or closed.',
            'signals': signals,
            'evidence': evidence,
        })
    return out

_HISTORICAL_BASELINE_CACHE: dict[str, dict] = {}


def _historical_resolution_baseline(data_dir=None) -> dict:
    """Deterministic descriptive stats from historical data; NOT a trained model."""
    from pathlib import Path
    import csv
    import statistics
    from .db import DEFAULT_DATA_DIR
    base = Path(data_dir or DEFAULT_DATA_DIR)
    key = str(base.resolve())
    if key in _HISTORICAL_BASELINE_CACHE:
        return _HISTORICAL_BASELINE_CACHE[key]
    path = base / 'mock_grievance_history.csv'
    by_cat: dict[str, list[float]] = {}
    total = 0
    if path.exists():
        with path.open(encoding='utf-8-sig', newline='') as fh:
            for row in csv.DictReader(fh):
                total += 1
                try:
                    start = datetime.fromisoformat(str(row.get('submission_date', ''))[:10]).replace(tzinfo=timezone.utc)
                    end = datetime.fromisoformat(str(row.get('resolution_date', ''))[:10]).replace(tzinfo=timezone.utc)
                except Exception:
                    continue
                if end < start:
                    continue
                days = (end - start).total_seconds() / 86400.0
                by_cat.setdefault(row.get('category_id', ''), []).append(days)
    medians = {cat: round(statistics.median(vals), 2) for cat, vals in by_cat.items() if vals}
    counts = {cat: len(vals) for cat, vals in by_cat.items()}
    result = {
        'analysis_mode': 'DETERMINISTIC_HISTORICAL_BASELINE_NOT_PREDICTIVE_AI',
        'model_trained': False,
        'history_rows': total,
        'median_resolution_days_by_category': medians,
        'sample_count_by_category': counts,
    }
    _HISTORICAL_BASELINE_CACHE[key] = result
    return result


def sla_watch(cases: list[dict], *, as_of: datetime|None=None, data_dir=None):
    """Deterministic due-date warning with historical baseline indicators; not a trained SLA model."""
    as_of = as_of or datetime.now(timezone.utc)
    baseline = _historical_resolution_baseline(data_dir)
    medians = baseline.get('median_resolution_days_by_category', {})
    alerts = []
    for case in cases:
        if case.get('status') in {'DRAFT', 'CLOSED'} or case.get('sensitive') or case.get('identity_hiding') or not case.get('due_at'):
            continue
        try:
            due = datetime.fromisoformat(case['due_at'])
        except Exception:
            continue
        remains = (due - as_of).total_seconds() / 3600
        if remains > 24:
            continue
        severity = 'OVERDUE' if remains < 0 else 'DUE_SOON'
        cat = case.get('category_id', '')
        median_days = medians.get(cat)
        risk_indicators = []
        if remains < 0:
            risk_indicators.append('deadline_elapsed')
        elif remains <= 24:
            risk_indicators.append('within_24h_deadline')
        if median_days is not None:
            risk_indicators.append('historical_median_resolution_available')
            # Explainable indicator: compare remaining hours to historical median (no prediction).
            if remains < 0:
                risk_indicators.append('overdue_vs_category_baseline')
            elif remains <= (median_days * 24 * 0.25):
                risk_indicators.append('tight_remaining_window_vs_category_median')
        alert_key = f"sla:{case['grievance_id']}:{severity}:{due.date().isoformat()}"
        alerts.append({
            'grievance_id': case['grievance_id'],
            'category_id': cat,
            'due_at': case['due_at'],
            'hours_remaining': round(remains, 1),
            'severity': severity,
            'basis': 'configured SLA due date (deterministic baseline)',
            'analysis_mode': 'DETERMINISTIC_BASELINE_NOT_PREDICTIVE_AI',
            'model_trained': False,
            'alert_key': alert_key,
            'risk_indicators': risk_indicators,
            'historical_baseline': {
                'median_resolution_days': median_days,
                'sample_count': baseline.get('sample_count_by_category', {}).get(cat, 0),
                'model_trained': False,
            },
        })
    return sorted(alerts, key=lambda x: (x['hours_remaining'], x['grievance_id']))
