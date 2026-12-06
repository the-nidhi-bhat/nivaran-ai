"""Create a chronological baseline split; DO NOT claim this evaluates classifiers by itself."""
import csv
from pathlib import Path
base=Path(__file__).resolve().parents[1]/'data'
source=base/'mock_grievance_history.csv'
with source.open(encoding='utf-8-sig',newline='') as fp:rows=list(csv.DictReader(fp));fields=list(rows[0])
rows.sort(key=lambda r:(r['submission_date'],r['grievance_id']))
cut=int(len(rows)*.8)
for name,split in [('train',rows[:cut]),('holdout',rows[cut:])]:
    out=Path(__file__).resolve().parent/f'{name}_ids.csv'
    with out.open('w',newline='',encoding='utf-8') as fp:
        writer=csv.writer(fp);writer.writerow(['grievance_id','submission_date']);writer.writerows([[r['grievance_id'],r['submission_date']] for r in split])
    print(name,len(split),out.name)
print('WARNING: no duplicate-pair labels; cannot claim duplicate precision without manual annotation.')
print('WARNING: SLA-breach AUC on resolved-only records is subject to censoring/selection bias.')
