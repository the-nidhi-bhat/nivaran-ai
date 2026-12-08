"""Validate the three source CSVs using stdlib, without external dependencies."""
from pathlib import Path
import csv, json
ROOT=Path(__file__).resolve().parents[1]/'data'
def read(name):
    with (ROOT/name).open(encoding='utf-8-sig',newline='') as fh:return list(csv.DictReader(fh))

def main():
    c=read('grievance_category_master.csv');h=read('mock_grievance_history.csv');d=read('department_directory.csv')
    counts={'categories':len(c),'history':len(h),'departments':len(d)}
    assert counts=={'categories':30,'history':800,'departments':20},counts
    assert len({r['category_id'] for r in c})==len(c)
    assert len({r['grievance_id'] for r in h})==len(h)
    assert len({r['department_id'] for r in d})==len(d)
    category_ids={r['category_id'] for r in c};department_ids={r['department_id'] for r in d}
    assert all(r['category_id'] in category_ids and r['department_id'] in department_ids for r in h)
    assert all(r['responsible_department_id'] in department_ids for r in c)
    sensitive=[r['category_id'] for r in c if r['sensitive'].lower()=='true' or r['identity_hiding'].lower()=='true']
    assert all(r['auto_resolution_allowed'].lower()=='false' for r in c if r['category_id'] in sensitive)
    assert all(r['ai_auto_closed'].lower()=='false' for r in h if r['sensitive'].lower()=='true')
    locations=sorted({r['broad_location_taluka'] for r in h})
    print(json.dumps({'scope':'SYNTHETIC_NANDED_DEMO','counts':counts,'talukas':locations,'protected_category_count':len(sensitive),'join_integrity':'PASS','mock_only':True},indent=2))
if __name__=='__main__':main()
