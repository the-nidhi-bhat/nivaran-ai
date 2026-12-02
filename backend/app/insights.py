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

def incident_candidates(cases: list[dict]):
    """Only proposals: same category + broad locality. Never delete/merge tickets."""
    groups={}
    for case in cases:
        if case['status']=='DRAFT' or case['identity_hiding'] or case['sensitive']:
            continue
        key=(case['category_id'],case['broad_location'].strip().casefold())
        groups.setdefault(key,[]).append(case['grievance_id'])
    return [{'candidate_key':f'{cat}:{location}','category_id':cat,'broad_location':location,
         'grievance_ids':sorted(ids),'count':len(ids),'status':'REVIEW_REQUIRED',
         'reason':'Same category and broad locality (heuristic only; semantic/time validation pending)'}
         for (cat,location),ids in groups.items() if len(ids)>1]

def sla_watch(cases: list[dict], *, as_of: datetime|None=None):
    """Deterministic due-date warning; not a trained SLA model."""
    as_of=as_of or datetime.now(timezone.utc)
    alerts=[]
    for case in cases:
        if case['status'] in {'DRAFT','CLOSED'} or case.get('sensitive') or case.get('identity_hiding') or not case.get('due_at'):
            continue
        due=datetime.fromisoformat(case['due_at']); remains=(due-as_of).total_seconds()/3600
        if remains<=24:
            alerts.append({'grievance_id':case['grievance_id'],'due_at':case['due_at'],
                'hours_remaining':round(remains,1),'severity':'OVERDUE' if remains<0 else 'DUE_SOON',
                'basis':'configured SLA due date (deterministic baseline)'})
    return sorted(alerts,key=lambda x:x['hours_remaining'])
