"""Verifiable descriptive statistics only; these are NOT prediction accuracies."""
import csv
from collections import Counter
from datetime import date
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]/'data'
def load(filename):
    with (BASE/filename).open(encoding='utf-8-sig',newline='') as fp:return list(csv.DictReader(fp))

def main():
    h=load('mock_grievance_history.csv');c=load('grievance_category_master.csv')
    resolved=[r for r in h if r['resolution_date']]
    delayed=[r for r in resolved if (date.fromisoformat(r['resolution_date'])-date.fromisoformat(r['submission_date'])).days>int(r['sla_days'])]
    auto=[r for r in h if r['ai_auto_closed']=='True']
    flags=[r['category_id'] for r in c if r['sensitive']=='True']
    print('Dataset: synthetic demonstration records (not government data)')
    print('History:',len(h),'Categories:',len(c),'Sensitive category IDs:',','.join(flags))
    print('Resolved with resolution_date:',len(resolved),'SLA-overrun:',len(delayed),'rate:',round(len(delayed)/len(resolved)*100,1))
    print('Auto-closed:',len(auto),'Feedback:',dict(Counter(r['citizen_feedback'] for r in auto)))
    print('Sensitive auto-closed records:',sum(r['ai_auto_closed']=='True' and r['sensitive']=='True' for r in h))
if __name__=='__main__':main()
