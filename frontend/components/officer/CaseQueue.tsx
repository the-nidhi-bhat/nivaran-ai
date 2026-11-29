'use client';
import {type ReactNode} from 'react';
import {Inbox,Search,ShieldAlert} from 'lucide-react';
import type{OfficerCase} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type CaseQueueProps={
  cases:OfficerCase[];
  loading:boolean;
  loaded:boolean;
  error:string|null;
  unauthorized:boolean;
  canLoad:boolean;
  selectedId:string|null;
  onSelect:(id:string)=>void;
  query:string;
  onQuery:(v:string)=>void;
  statusFilter:string;
  onStatusFilter:(v:string)=>void;
  onRetry:()=>void;
};

/** Sensitive descriptions and identity-protected localities are excluded from both search matching and display. */
function searchable(c:OfficerCase){
  return [c.grievance_id,c.category_id,c.status,c.sensitive?'':c.description_redacted,c.identity_hiding?'':c.broad_location].join(' ').toLowerCase();
}

export default function CaseQueue({cases,loading,loaded,error,unauthorized,canLoad,selectedId,onSelect,query,onQuery,statusFilter,onStatusFilter,onRetry}:CaseQueueProps){
  const q=query.trim().toLowerCase();
  const statuses=[...new Set(cases.map(c=>c.status))].sort();
  const visible=cases.filter(c=>(statusFilter?c.status===statusFilter:true)&&(!q||searchable(c).includes(q)));

  let body:ReactNode=null;
  if(loading&&cases.length===0){
    body=<div aria-live="polite"><p className="micro" role="status">Loading case queue…</p>
      <div className="o-skeleton" aria-hidden="true"/><div className="o-skeleton" aria-hidden="true"/><div className="o-skeleton" aria-hidden="true"/></div>;
  }else if(unauthorized){
    body=<div className="o-state o-state--denied" role="status"><ShieldAlert size={19} aria-hidden="true"/>
      <div><strong>Queue access denied (403).</strong><p className="micro">The demo officer key was rejected. Enter the matching <code>NIVARAN_DEMO_ADMIN_KEY</code> and load the dashboard again.</p>
      <button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>Retry</button></div></div>;
  }else if(error){
    body=<div className="o-state o-state--error" role="status"><div><strong>Case queue could not be loaded.</strong><p className="micro">{error}</p>
      <button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>Retry</button></div></div>;
  }else if(!loaded){
    body=<div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">Enter the demo officer key and load the dashboard to view the queue.</p></div>;
  }else if(cases.length===0){
    body=<div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">No grievances in the queue yet. Cases appear here after a citizen confirms a server draft.</p></div>;
  }else if(visible.length===0){
    body=<p className="micro" role="status">No cases match the current search or filter. {cases.length} case(s) in the queue.</p>;
  }else{
    body=<ul className="o-queue">
      {visible.map(c=>{
        const selected=c.grievance_id===selectedId;
        const protectedLocality=!!c.identity_hiding;
        const restricted=!!c.sensitive;
        return <li key={c.grievance_id}>
          <button type="button" aria-pressed={selected} className={`o-queue-row${selected?' is-selected':''}`} onClick={()=>onSelect(c.grievance_id)}>
            <span className="o-queue-top"><strong>{c.grievance_id}</strong><StatusPill label={c.status}/></span>
            <span className="o-queue-desc">{restricted?'Sensitive case — details restricted in this view.':c.description_redacted}</span>
            <span className="o-queue-meta">
              <span>{c.category_id}</span>
              <span aria-hidden="true">·</span>
              <span>{protectedLocality?'Locality protected':c.broad_location}</span>
              {restricted&&<><span aria-hidden="true">·</span><span className="o-flag o-flag--amber">Sensitive review</span></>}
              {protectedLocality&&<><span aria-hidden="true">·</span><span className="o-flag o-flag--navy">Identity protected</span></>}
              {c.due_at&&<><span aria-hidden="true">·</span><span>Due {new Date(c.due_at).toLocaleDateString()}</span></>}
            </span>
          </button>
        </li>;
      })}
    </ul>;
  }

  return <section className="card o-card" id="queue" aria-labelledby="queue-heading">
    <div className="o-card-head">
      <div className="icon-heading"><Search size={20} aria-hidden="true"/><h2 id="queue-heading">Case queue</h2></div>
      <span className="o-count">{cases.length>0?`${visible.length}/${cases.length}`:''}</span>
    </div>
    <div className="o-controls">
      <label className="field o-field"><span>Search</span>
        <input type="search" value={query} onChange={e=>onQuery(e.target.value)} placeholder="Grievance ID, category, locality" maxLength={80} disabled={cases.length===0}/>
      </label>
      <label className="field o-field"><span>Status</span>
        <select value={statusFilter} onChange={e=>onStatusFilter(e.target.value)} disabled={statuses.length===0}>
          <option value="">All statuses</option>
          {statuses.map(s=><option key={s} value={s}>{s}</option>)}
        </select>
      </label>
      {statusFilter&&<button type="button" className="button secondary small" onClick={()=>onStatusFilter('')}>Clear filter</button>}
    </div>
    {body}
    <p className="micro o-note">Queue rows are keyboard selectable. Protected categories never show restricted descriptions or identity-protected localities.</p>
  </section>;
}
