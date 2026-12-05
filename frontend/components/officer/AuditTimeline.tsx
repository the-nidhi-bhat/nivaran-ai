'use client';
import {useOfficerCopy} from '@/components/officer/officer-copy';
import {useMemo,type ReactNode} from 'react';
import {History,RefreshCw,ShieldAlert,Inbox} from 'lucide-react';
import type{AuditEvent} from '@/lib/api';

/** Presentation only: how an actor string is visually grouped. The raw actor value is always displayed verbatim; nothing is inferred about identity. */
export type ActorGroup='system'|'human'|'citizen'|'neutral';
export const ACTOR_GROUP:Record<string,ActorGroup>={
  POLICY_ENGINE:'system',SYSTEM_ROUTER:'system',AI_SYSTEM:'system',
  DEMO_OFFICER:'human',HUMAN_OFFICER:'human',
  CITIZEN:'citizen',
};
/** Literal expansion of the stored actor code for readability. Unknown actors keep their raw code with no caption. */
export const ACTOR_LABEL:Record<string,string>={
  POLICY_ENGINE:'Deterministic policy engine',
  SYSTEM_ROUTER:'Local assignment router',
  AI_SYSTEM:'AI system',
  HUMAN_OFFICER:'Human officer',
  DEMO_OFFICER:'Demo officer key',
  CITIZEN:'Citizen',
};

export function formatAuditTime(iso:string,locale:string){
  const d=new Date(iso);
  return Number.isNaN(d.getTime())?iso:d.toLocaleString(locale);
}

export type AuditTimelineProps={
  events:AuditEvent[]|null;
  loading:boolean;
  error:string|null;
  unauthorized:boolean;
  canRefresh?:boolean;
  onRetry:()=>void;
  caseStatus?:Record<string,string>;
  grievanceId?:string|null;
  onClearScope?:()=>void;
  filter?:string;
  onFilterChange?:(v:string)=>void;
};

export default function AuditTimeline({events,loading,error,unauthorized,canRefresh=true,onRetry,caseStatus,grievanceId,onClearScope,filter='',onFilterChange}:AuditTimelineProps){
  const {locale,t,statusLabel}=useOfficerCopy();
  const query=filter.trim().toLowerCase();
  const scoped=useMemo(()=>{
    if(!events)return null;
    if(!grievanceId)return events;
    return events.filter(e=>e.grievance_id===grievanceId);
  },[events,grievanceId]);
  const visible=useMemo(()=>{
    if(!scoped)return [];
    if(!query)return scoped;
    return scoped.filter(e=>[e.grievance_id,e.action,e.actor,e.rule_code??''].some(v=>v.toLowerCase().includes(query)));
  },[scoped,query]);

  const controls=(
    <div className="audit-controls">
      <label className="field audit-filter"><span>{t("Filter by grievance, actor or rule")}</span>
        <input value={filter} onChange={e=>onFilterChange?.(e.target.value)} placeholder="e.g. NIV-… or AUTO_CLOSE" maxLength={80} type="search"/>
      </label>
      {grievanceId&&<span className="o-flag o-flag--navy audit-scope">{t("Scoped to")} <strong>{grievanceId}</strong>
        {onClearScope&&<button type="button" className="o-scope-clear" onClick={onClearScope}>{t("Show all cases")}</button>}
      </span>}
      <button type="button" className="button secondary small audit-refresh" onClick={onRetry} disabled={loading||!canRefresh} title={canRefresh?t("Reload the audit trail"):t("Enter the demo officer key first")}>
        <RefreshCw size={15}/> {loading?t("Loading…"):t("Refresh audit")}
      </button>
    </div>
  );

  let body:ReactNode=null;
  if(loading&&!scoped){
    body=<div aria-live="polite"><p className="micro" role="status">{t("Loading audit trail…")}</p>
      <div className="audit-skeleton" aria-hidden="true"/><div className="audit-skeleton" aria-hidden="true"/><div className="audit-skeleton" aria-hidden="true"/></div>;
  }else if(unauthorized){
    body=<div className="audit-state audit-state--denied" role="status">
      <ShieldAlert size={20} aria-hidden="true"/>
      <div><strong>{t("Audit access denied (403).")}</strong>
      <p className="micro">{t("Check your authenticated bearer session and try again.")}</p>
      <button type="button" className="button secondary small" onClick={onRetry} disabled={!canRefresh}>{t("Retry")}</button></div>
    </div>;
  }else if(error){
    body=<div className="audit-state audit-state--error" role="status">
      <div><strong>{t("Audit trail could not be loaded.")}</strong>
      <p className="micro">{error}</p>
      <button type="button" className="button secondary small" onClick={onRetry} disabled={!canRefresh}>{t("Retry")}</button></div>
    </div>;
  }else if(!scoped){
    body=<p className="micro" role="status">{t("Load the workspace to view recorded decisions.")}</p>;
  }else if(scoped.length===0){
    body=<div className="audit-state" role="status"><Inbox size={20} aria-hidden="true"/>
      <p className="micro">{t("No audit events in this view.")}</p></div>;
  }else if(visible.length===0){
    body=<p className="micro" role="status">{t("No matching events. Clear the filter to see the full list.")}</p>;
  }else{
    body=<ol className="audit-list">
      {visible.map(e=>{
        const group=ACTOR_GROUP[e.actor]||'neutral';
        const caption=ACTOR_LABEL[e.actor];
        const caseStatusValue=caseStatus?.[e.grievance_id];
        return <li className="audit-event" key={e.event_id}>
          <div className="audit-meta">
            <div className="audit-case">
              <strong>{e.grievance_id}</strong>
              {caseStatusValue&&<span className="audit-current-status"><span className="audit-current-status__label">{t("Current case status")}</span><span className="status-tag audit-status">{statusLabel(caseStatusValue)}</span></span>}
            </div>
            <time className="audit-time" dateTime={e.created_at} title={e.created_at}>{formatAuditTime(e.created_at,locale)}</time>
          </div>
          <div className="audit-actor-row">
            <span className={`audit-actor audit-actor--${group}`}>{e.actor}</span>
            {caption&&<span className="audit-actor-caption">{statusLabel(caption)}</span>}
          </div>
          <p className="audit-action">{e.action}
            {e.rule_code&&<span className="audit-rule">{e.rule_code}</span>}
          </p>
          {e.reason&&<p className="audit-reason">{e.reason}</p>}
          <small className="audit-event-id">{t("event")} {e.event_id.slice(0,8)}</small>
        </li>;
      })}
    </ol>;
  }

  return <section className="card" id="audit" aria-labelledby="audit-heading" aria-busy={loading}>
    <div className="icon-heading"><History size={21} aria-hidden="true"/><h2 id="audit-heading">{t("Decision audit trail")}</h2></div>
    <p className="micro">{t("The latest 200 events show the actor, time, action, policy rule and reason. The server records policy and routing decisions.")}</p>
    {controls}
    {body}
    {events&&scoped&&scoped.length>0&&<p className="micro audit-count">{t("Events shown")} · {visible.length} / {scoped.length}</p>}
  </section>;
}
