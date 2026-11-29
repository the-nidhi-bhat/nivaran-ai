'use client';
import {FileSearch,History,MapPin,ShieldAlert} from 'lucide-react';
import type{Category,Department,OfficerCase,WorkOrder} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type CaseDetailProps={
  record:OfficerCase|null;
  loading:boolean;
  workOrder:WorkOrder|null;
  department:Department|null;
  categories:Category[];
  onFindMemory:(gid:string)=>void;
  onShowAudit:(gid:string)=>void;
};

function formatTs(iso?:string|null){
  if(!iso)return null;
  const d=new Date(iso);
  return Number.isNaN(d.getTime())?iso:d.toLocaleString();
}

export default function CaseDetail({record,loading,workOrder,department,categories,onFindMemory,onShowAudit}:CaseDetailProps){
  if(!record){
    return <section className="card o-card" id="case-detail" aria-labelledby="detail-heading">
      <div className="o-card-head"><div className="icon-heading"><FileSearch size={20} aria-hidden="true"/><h2 id="detail-heading">Case detail</h2></div></div>
      <div className="o-state" role="status"><FileSearch size={19} aria-hidden="true"/>
        <p className="micro">{loading?'Loading case queue…':'Select a case from the queue to review its status, department, due date and linked work order. Details are composed only from authorized queue data — no citizen tracking credentials are used.'}</p></div>
    </section>;
  }

  const category=categories.find(c=>c.category_id===record.category_id);
  const protectedLocality=!!record.identity_hiding;
  const restricted=!!record.sensitive;

  return <section className="card o-card" id="case-detail" aria-labelledby="detail-heading">
    <div className="o-card-head">
      <div className="icon-heading"><FileSearch size={20} aria-hidden="true"/><h2 id="detail-heading">Case detail</h2></div>
      <StatusPill label={record.status}/>
    </div>
    <p className="o-case-id">{record.grievance_id}</p>

    <div className="o-badges">
      {restricted&&<span className="o-flag o-flag--amber"><ShieldAlert size={13} aria-hidden="true"/> Sensitive — human review only</span>}
      {protectedLocality&&<span className="o-flag o-flag--navy"><ShieldAlert size={13} aria-hidden="true"/> Identity protected</span>}
    </div>

    <p className="o-detail-desc">{restricted?'Description withheld in this view. Sensitive grievances stay under human review and are never auto-closed.':record.description_redacted}</p>

    <dl className="o-fields">
      <div><dt>Category</dt><dd>{category?`${category.category} — ${category.subcategory}`:record.category_id}</dd></div>
      <div><dt>Broad locality</dt><dd className="o-inline"><MapPin size={14} aria-hidden="true"/>{protectedLocality?'Protected — not shown':record.broad_location}</dd></div>
      <div><dt>Department</dt><dd>{record.department_id?(department?.department_name||record.department_id):'Not yet assigned'}</dd></div>
      <div><dt>Created</dt><dd>{formatTs(record.created_at)||'—'}</dd></div>
      <div><dt>Due date</dt><dd>{formatTs(record.due_at)||'Awaiting confirmation'}</dd></div>
      <div><dt>SLA basis</dt><dd>Category Master SLA (deterministic)</dd></div>
    </dl>

    {workOrder&&<div className="o-subcard">
      <div className="o-subcard-head"><strong>Linked work order</strong><StatusPill label={workOrder.state}/></div>
      <dl className="o-fields o-fields--tight">
        <div><dt>Work order</dt><dd className="o-mono">{workOrder.work_order_id}</dd></div>
        <div><dt>Department</dt><dd>{workOrder.department_id}</dd></div>
        <div><dt>Officer completion assertion</dt><dd>{workOrder.officer_verified?'Assertion recorded — citizen confirmation still required':'Not asserted yet'}</dd></div>
        {workOrder.completion_note&&<div className="o-field-wide"><dt>Completion note</dt><dd>{workOrder.completion_note}</dd></div>}
        {workOrder.completed_at&&<div><dt>Asserted at</dt><dd>{formatTs(workOrder.completed_at)}</dd></div>}
      </dl>
      <p className="micro">An officer assertion is not independently verified repair evidence. Closure still requires citizen confirmation under ProofLock.</p>
    </div>}

    <div className="action-row o-detail-actions">
      <button type="button" className="button secondary" onClick={()=>onFindMemory(record.grievance_id)}><History size={16}/> Find supporting past cases</button>
      <button type="button" className="button secondary" onClick={()=>onShowAudit(record.grievance_id)}><FileSearch size={16}/> Show this case's audit</button>
    </div>
  </section>;
}
