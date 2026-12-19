"""Explainable *baseline* insights. Not embeddings, not a validated predictive ML model."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import math
import re
import uuid

STOP = {"and","the","are","have","for","there","with","from","was","near","in","our","this","that","please","has","not","no","at","of","to","it","my","a","is","on","we","be","due","need","very","been","by"}

def words(s: str) -> set[str]:
    return {w for w in re.findall(r"[\w]+", s.lower(), flags=re.UNICODE) if len(w)>2 and w not in STOP}

def case_memory(complaint: dict, history: list[dict], limit: int=5):
    """Lexical retrieval fallback, NOT vector RAG. Never return identity-hidden past-case content."""
    if any(complaint.get(f) for f in ('sensitive', 'identity_hiding', 'protected_disclosure_review')):
        return []
    q=words(complaint['description_redacted']); results=[]
    for row in history:
        if row['identity_hiding'] or row['sensitive'] or row.get('protected_disclosure_review'):
            continue
        other=words(row['complaint_text']); similarity=len(q & other)/max(1,len(q|other))
        category_match = row['category_id']==complaint['category_id']
        loc_match = row['broad_location_taluka'].casefold()==complaint['broad_location'].casefold()
        score=round(0.65*similarity+0.25*category_match+0.10*loc_match,3)
        if similarity > 0:
            results.append({'historical_grievance_id':row['grievance_id'],'category_id':row['category_id'],
                'score':score,'past_status':row['status'],
                'basis':'lexical_overlap + category + exact broad_taluka'})
    return sorted(results,key=lambda r:r['score'],reverse=True)[:limit]

def _parse_dt(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except Exception:
        return None


def _semantic_pair_scores(
    texts_by_id: dict[str, str],
) -> tuple[dict[tuple[str, str], float], dict[str, object]]:
    """Score text pairs with cached multilingual E5; never substitute lexical matches."""
    ids = list(texts_by_id.keys())
    if len(ids) < 2:
        return {}, {'available': False, 'reason': 'INSUFFICIENT_CASES'}
    try:
        from app.retrieval import embed
        texts = [embed.normalize_text(texts_by_id[i]) for i in ids]
        import os
        options = {"grouping": True} if os.getenv("NIVARAN_GROUPING_E5") == "1" else {}
        query_vectors = embed.encode(texts, 'query', **options)
        passage_vectors = embed.encode(texts, 'passage', **options)
        scores = {}
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a, b = ids[i], ids[j]
                forward = float(query_vectors[i] @ passage_vectors[j])
                reverse = float(query_vectors[j] @ passage_vectors[i])
                scores[tuple(sorted((a, b)))] = round((forward + reverse) / 2, 4)
        return scores, {'available': True, 'model': embed.MODEL_NAME}
    except (ImportError, OSError, RuntimeError, ValueError, IndexError, TypeError) as exc:
        return {}, {'available': False, 'reason': type(exc).__name__}


_INCIDENT_CASE_LIMIT = 250
_LOCALITY_SIMILARITY_THRESHOLD = 0.86
_SUBDISTRICT_SIMILARITY_THRESHOLD = 0.91


def _utc_datetime(value) -> datetime | None:
    parsed = _parse_dt(value)
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _validated_geo_match(a: dict, b: dict) -> str | None:
    scope_a = a.get('geographic_scope')
    scope_b = b.get('geographic_scope')
    if not isinstance(scope_a, dict) or not isinstance(scope_b, dict):
        return None
    if (
        scope_a.get('region_code') and scope_b.get('region_code')
        and scope_a.get('region_code') != scope_b.get('region_code')
    ):
        return None
    if not scope_a.get('district_code') or scope_a.get('district_code') != scope_b.get('district_code'):
        return None
    if (
        scope_a.get('subdistrict_code') and scope_b.get('subdistrict_code')
        and scope_a.get('subdistrict_code') != scope_b.get('subdistrict_code')
    ):
        return None
    if (
        scope_a.get('locality_code') and scope_b.get('locality_code')
    ):
        return 'validated_locality' if scope_a['locality_code'] == scope_b['locality_code'] else None
    if (
        scope_a.get('subdistrict_code')
        and scope_a.get('subdistrict_code') == scope_b.get('subdistrict_code')
    ):
        return 'validated_subdistrict'
    return None


def incident_analysis(cases: list[dict], *, time_window_hours: int = 72) -> dict:
    """Return review-only candidates requiring semantic, temporal and V2 scope evidence."""
    # Duplicate IDs may carry conflicting permissions or scope. Never pick
    # one version by insertion order, even if just one version is protected.
    counts = Counter(str(c.get('grievance_id')) for c in cases)
    eligible = [
        case for case in cases
        if case.get('grievance_id') and counts[str(case['grievance_id'])] == 1
        and case.get('category_id')
        and case.get('status') != 'DRAFT'
        and not case.get('identity_hiding')
        and not case.get('sensitive')
        and not case.get('protected_disclosure_review')
        and (case.get('description_redacted') or '').strip()
        and _utc_datetime(case.get('created_at') or case.get('submission_date')) is not None
        and isinstance(case.get('geographic_scope'), dict)
    ]
    eligible.sort(
        key=lambda case: (
            _utc_datetime(case.get('created_at') or case.get('submission_date')),
            str(case['grievance_id']),
        ),
        reverse=True,
    )
    truncated = len(eligible) > _INCIDENT_CASE_LIMIT
    eligible = eligible[:_INCIDENT_CASE_LIMIT]

    possible_pairs: list[tuple[str, str, str, float, float]] = []
    by_id = {str(case['grievance_id']): case for case in eligible}
    ids = sorted(by_id)
    window = timedelta(hours=time_window_hours)
    for index, first_id in enumerate(ids):
        first = by_id[first_id]
        first_time = _utc_datetime(first.get('created_at') or first.get('submission_date'))
        for second_id in ids[index + 1:]:
            second = by_id[second_id]
            if first.get('category_id') != second.get('category_id'):
                continue
            geo_match = _validated_geo_match(first, second)
            if geo_match is None:
                continue
            second_time = _utc_datetime(second.get('created_at') or second.get('submission_date'))
            span = abs((first_time - second_time).total_seconds()) / 3600
            if span > time_window_hours:
                continue
            possible_pairs.append((first_id, second_id, geo_match, span, time_window_hours))

    if not possible_pairs:
        return {
            'candidates': [],
            'analysis_mode': 'NO_METADATA_MATCHING_PAIRS',
            'semantic_available': None,
            'semantic_reason': 'NO_CATEGORY_GEOGRAPHY_TIME_MATCH',
            'eligible_case_count': len(eligible),
            'truncated': truncated,
        }

    pair_case_ids = {
        case_id for pair in possible_pairs for case_id in pair[:2]
    }
    texts = {
        case_id: str(by_id[case_id]['description_redacted'])
        for case_id in pair_case_ids
    }
    semantic_scores, semantic_status = _semantic_pair_scores(texts)
    if not semantic_status.get('available'):
        return {
            'candidates': [],
            'analysis_mode': 'NO_SEMANTIC_CANDIDATES',
            'semantic_available': False,
            'semantic_reason': semantic_status.get('reason', 'MODEL_UNAVAILABLE'),
            'eligible_case_count': len(eligible),
            'truncated': truncated,
        }

    qualified: dict[tuple[str, str], dict] = {}
    for first_id, second_id, geo_match, span, _ in possible_pairs:
        pair = (first_id, second_id)
        similarity = semantic_scores.get(pair)
        if similarity is None or not math.isfinite(similarity) or similarity > 1.00001:
            continue
        threshold = (
            _LOCALITY_SIMILARITY_THRESHOLD
            if geo_match == 'validated_locality'
            else _SUBDISTRICT_SIMILARITY_THRESHOLD
        )
        if similarity < threshold:
            continue
        geo_score = 1.0 if geo_match == 'validated_locality' else 0.7
        temporal_score = max(0.0, 1 - span / max(time_window_hours, 1))
        candidate_score = 0.60 * similarity + 0.25 * geo_score + 0.15 * temporal_score
        qualified[pair] = {
            'similarity': round(similarity, 4),
            'threshold': threshold,
            'geo_match': geo_match,
            'span_hours': round(span, 2),
            'candidate_score': round(candidate_score, 4),
        }

    groups = []
    remaining = set(pair_case_ids)
    for seed in sorted(remaining):
        if seed not in remaining:
            continue
        members = [seed]
        def strength(candidate):
            pair = tuple(sorted((seed, candidate)))
            return (-qualified.get(pair, {}).get("candidate_score", 0), candidate)
        for candidate in sorted(remaining - {seed}, key=strength):
            if all((min(candidate, member), max(candidate, member)) in qualified for member in members):
                members.append(candidate)
        remaining.difference_update(members)
        if len(members) < 2:
            continue

        member_cases = [by_id[case_id] for case_id in members]
        pair_evidence = [
            qualified[(min(a, b), max(a, b))]
            for position, a in enumerate(members)
            for b in members[position + 1:]
        ]
        signals = [
            'same_category',
            'validated_geographic_hierarchy',
            'within_configured_temporal_window',
            'multilingual_semantic_threshold_met',
        ]
        urgency_reasons = set()
        now = datetime.now(timezone.utc)
        for case in member_cases:
            status = str(case.get('status') or '')
            if status in {'REOPENED', 'PARTIALLY_RESOLVED'}:
                urgency_reasons.add('corrective_or_repeat_failure_state')
            due = _utc_datetime(case.get('due_at'))
            if due is not None:
                remaining_hours = (due - now).total_seconds() / 3600
                if remaining_hours < 0:
                    urgency_reasons.add('member_overdue')
                elif remaining_hours <= 24:
                    urgency_reasons.add('member_due_within_24h')
        severity = (
            'HIGH' if {'member_overdue', 'corrective_or_repeat_failure_state'} & urgency_reasons
            else 'ELEVATED' if urgency_reasons
            else 'NORMAL'
        )
        geo_matches = sorted({item['geo_match'] for item in pair_evidence})
        max_span = max(item['span_hours'] for item in pair_evidence)
        groups.append({
            'candidate_id': 'CAND-' + uuid.uuid4().hex[:12].upper(),
            'category_id': member_cases[0].get('category_id'),
            'grievance_ids': members,
            'count': len(members),
            'status': 'REVIEW_REQUIRED',
            'severity': severity,
            'urgency_reasons': sorted(urgency_reasons),
            'reason': (
                'Review-only candidate supported by category, validated geography, '
                'temporal proximity, and multilingual semantic similarity. '
                'No grievances were merged or closed.'
            ),
            'signals': signals,
            'evidence': {
                'category_match': True,
                'geographic_matches': geo_matches,
                'temporal_span_hours': round(max_span, 2),
                'temporal_window_hours': time_window_hours,
                'semantic_pair_count': len(pair_evidence),
                'semantic_mean_cosine': round(
                    sum(item['similarity'] for item in pair_evidence) / len(pair_evidence), 4
                ),
                'semantic_thresholds': sorted({item['threshold'] for item in pair_evidence}),
                'candidate_score': round(
                    sum(item['candidate_score'] for item in pair_evidence) / len(pair_evidence), 4
                ),
                'candidate_score_is_probability': False,
                'pairs': pair_evidence,
                'member_count': len(members),
            },
        })

    return {
        'candidates': groups,
        'analysis_mode': 'MULTILINGUAL_E5_REVIEW_CANDIDATES',
        'semantic_available': True,
        'semantic_model': semantic_status.get('model'),
        'eligible_case_count': len(eligible),
        'truncated': truncated,
    }


def incident_candidates(cases: list[dict], *, time_window_hours: int = 72):
    """Compatibility wrapper returning only candidate groups."""
    return incident_analysis(cases, time_window_hours=time_window_hours)['candidates']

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
        if (
            case.get('status') in {'DRAFT', 'CLOSED'}
            or case.get('sensitive')
            or case.get('identity_hiding')
            or case.get('protected_disclosure_review')
            or not case.get('due_at')
        ):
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
        risk_score = 0
        risk_reasons = []
        if remains < 0:
            risk_score += 50
            risk_reasons.append('DEADLINE_ELAPSED')
        else:
            risk_score += 35
            risk_reasons.append('DEADLINE_WITHIN_24_HOURS')
        if median_days is not None and remains >= 0 and remains <= median_days * 6:
            risk_score += 15
            risk_reasons.append('TIGHT_WINDOW_VS_HISTORICAL_MEDIAN')
        transfer_count = case.get('department_transfer_count')
        transfer_loops = case.get('department_transfer_loop_count')
        if transfer_loops is not None and transfer_loops > 0:
            risk_score += 20
            risk_reasons.append('DEPARTMENT_TRANSFER_LOOP')
        elif transfer_count is not None and transfer_count >= 2:
            risk_score += 10
            risk_reasons.append('REPEATED_DEPARTMENT_TRANSFERS')
        workload = case.get('department_workload')
        if workload is not None and workload >= 5:
            risk_score += 10
            risk_reasons.append('HIGH_OPEN_DEPARTMENT_WORKLOAD')
        recurrence = case.get('recurrence_count')
        if recurrence is not None and recurrence >= 1:
            risk_score += 10
            risk_reasons.append('REPEATED_LOCALITY_CATEGORY_REPORTS')
        if case.get('status') in {'REOPENED', 'PARTIALLY_RESOLVED'}:
            risk_score += 15
            risk_reasons.append('REOPENED_OR_PARTIALLY_RESOLVED')
        risk_score = min(risk_score, 100)
        risk_level = 'HIGH' if risk_score >= 70 else 'MODERATE' if risk_score >= 40 else 'LOW'
        sample_count = baseline.get('sample_count_by_category', {}).get(cat, 0)
        uncertainty = ['HEURISTIC_NOT_CALIBRATED']
        if sample_count < 5:
            uncertainty.append('LOW_HISTORICAL_SAMPLE')
        if workload is None:
            uncertainty.append('WORKLOAD_UNAVAILABLE')
        if recurrence is None:
            uncertainty.append('RECURRENCE_UNAVAILABLE')
        if transfer_count is None or transfer_loops is None:
            uncertainty.append('TRANSFER_HISTORY_UNAVAILABLE')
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
            'risk_score': risk_score,
            'risk_level': risk_level,
            'risk_reasons': risk_reasons,
            'uncertainty': uncertainty,
            'historical_baseline': {
                'median_resolution_days': median_days,
                'sample_count': sample_count,
                'model_trained': False,
            },
            'operational_context': {
                'department_workload': workload,
                'recurrence_count': recurrence,
                'department_transfer_count': transfer_count,
                'department_transfer_loop_count': transfer_loops,
            },
        })
    return sorted(alerts, key=lambda x: (x['hours_remaining'], x['grievance_id']))
