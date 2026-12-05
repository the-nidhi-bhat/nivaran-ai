'use client';
import {useOfficerCopy} from '@/components/officer/officer-copy';
import {useState,type ReactNode} from 'react';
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
  return [c.grievance_id,c.category_id,c.department_id,c.status,(c.sensitive||c.identity_hiding)?'':c.description_redacted,(c.sensitive||c.identity_hiding)?'':c.broad_location].join(' ').toLowerCase();
}

export default function CaseQueue({cases,loading,loaded,error,unauthorized,canLoad,selectedId,onSelect,query,onQuery,statusFilter,onStatusFilter,onRetry}:CaseQueueProps){
  const {locale,t,statusLabel}=useOfficerCopy();
  const [sort,setSort]=useState('newest');
  const q=query.trim().toLowerCase();
  const statuses=[...new Set(cases.map(c=>c.status))].sort();
  const visible=cases.filter(c=>(statusFilter?c.status===statusFilter:true)&&(!q||searchable(c).includes(q)));

  if(sort==='deadline'){
    visible.sort((a,b)=>(a.due_at||'9999').localeCompare(b.due_at||'9999'));
  }else if(sort==='review'){
    visible.sort((a,b)=>Number(b.status==='HUMAN_REVIEW')-Number(a.status==='HUMAN_REVIEW'));
  }

  let body:ReactNode=null;
  if(loading&&cases.length===0){
    body=<div aria-live="polite"><p className="micro" role="status">{t("Loading case queue…")}</p>
      <div className="o-skeleton" aria-hidden="true"/><div className="o-skeleton" aria-hidden="true"/><div className="o-skeleton" aria-hidden="true"/></div>;
  }else if(unauthorized){
    body=<div className="o-state o-state--denied" role="status"><ShieldAlert size={19} aria-hidden="true"/>
      <div><strong>{t("Queue access denied (403).")}</strong><p className="micro">{t("Check your authenticated bearer session and try again.")}</p>
      <button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>{t("Retry")}</button></div></div>;
  }else if(error){
    body=<div className="o-state o-state--error" role="status"><div><strong>{t("Case queue could not be loaded.")}</strong><p className="micro">{error}</p>
      <button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>{t("Retry")}</button></div></div>;
  }else if(!loaded){
    body=<div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">{t("Sign in with an authorized officer session to view the queue.")}</p></div>;
  }else if(cases.length===0){
    body=<div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">{t("No server drafts or confirmed grievances yet.")}</p></div>;
  }else if(visible.length===0){
    body=<p className="micro" role="status">{t("No cases match your filters.")}</p>;
  }else{
    body=<ul className="o-queue">
      {visible.map(c=>{
        const selected=c.grievance_id===selectedId;
        const protectedLocality=!!c.identity_hiding;
        const restricted=!!c.sensitive;
        return <li key={c.grievance_id}>
          <button type="button" aria-pressed={selected} className={`o-queue-row${selected?' is-selected':''}`} onClick={()=>onSelect(c.grievance_id)}>
            <span className="o-queue-top"><strong>{c.grievance_id}</strong><StatusPill label={c.status}/></span>
            <span className="o-queue-desc">{(restricted||protectedLocality)?t("Sensitive case — details restricted in this view."):c.description_redacted}</span>
            <span className="o-queue-meta">
              <span>{c.category_id}</span>
              {c.department_id&&<span>{c.department_id}</span>}
              <span aria-hidden="true">·</span>
              <span>{(restricted||protectedLocality)?t("Locality protected"):c.broad_location}</span>
              {restricted&&<><span aria-hidden="true">·</span><span className="o-flag o-flag--amber">{t("Sensitive review")}</span></>}
              {protectedLocality&&<><span aria-hidden="true">·</span><span className="o-flag o-flag--navy">{t("Identity protected")}</span></>}
              {c.due_at&&<><span aria-hidden="true">·</span><span>{t("Due")} {new Date(c.due_at).toLocaleDateString(locale)}</span></>}
            </span>
          </button>
        </li>;
      })}
    </ul>;
  }

  return <section className="card o-card" id="queue" aria-labelledby="queue-heading">
    <div className="o-card-head">
      <div className="icon-heading"><Search size={20} aria-hidden="true"/><h2 id="queue-heading">{t("Case queue")}</h2></div>
      <span className="o-count">{cases.length>0?`${visible.length}/${cases.length}`:''}</span>
    </div>
    <div className="o-controls">
      <label className="field o-field"><span>{t("Search")}</span>
        <input type="search" value={query} onChange={e=>onQuery(e.target.value)} placeholder={t("Grievance ID, category, locality")} maxLength={80} disabled={cases.length===0}/>
      </label>
      <label className="field o-field"><span>{t("Status")}</span>
        <select value={statusFilter} onChange={e=>onStatusFilter(e.target.value)} disabled={statuses.length===0}>
          <option value="">{t("All statuses")}</option>
          {statuses.map(s=><option key={s} value={s}>{statusLabel(s)}</option>)}
        </select>
      </label>
      <label className="field o-field"><span>{t("Order by")}</span>
        <select value={sort} onChange={e=>setSort(e.target.value)} disabled={!cases.length}>
          <option value="newest">{t("Newest first")}</option>
          <option value="deadline">{t("Nearest deadline")}</option>
          <option value="review">{t("Human review first")}</option>
        </select>
      </label>
      {statusFilter&&<button type="button" className="button secondary small" onClick={()=>onStatusFilter('')}>{t("Clear filter")}</button>}
    </div>
    {body}
    <p className="micro o-note">{t("Restricted details are withheld.")}</p>
  </section>;
}
