'use client';
import {useMemo,type ReactNode} from 'react';
import {History,RefreshCw,ShieldAlert,Inbox} from 'lucide-react';
import type{AuditEvent} from '@/lib/api';

/** Presentation only: how an actor string is visually grouped. The raw actor value is always displayed verbatim; nothing is inferred about identity. */
type ActorGroup='system'|'human'|'citizen'|'neutral';
const ACTOR_GROUP:Record<string,ActorGroup>={
  POLICY_ENGINE:'system',SYSTEM_ROUTER:'system',AI_SYSTEM:'system',
  DEMO_OFFICER:'human',HUMAN_OFFICER:'human',
  CITIZEN:'citizen',
};
/** Literal expansion of the stored actor code for readability. Unknown actors keep their raw code with no caption. */
const ACTOR_LABEL:Record<string,string>={
  POLICY_ENGINE:'Deterministic policy engine',
  SYSTEM_ROUTER:'Local assignment router',
  AI_SYSTEM:'AI system',
  HUMAN_OFFICER:'Human officer',
  DEMO_OFFICER:'Demo officer key',
  CITIZEN:'Citizen',
};

function formatTime(iso:string){
  const d=new Date(iso);
  return Number.isNaN(d.getTime())?iso:d.toLocaleString();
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
      <label className="field audit-filter"><span>Filter by grievance, actor or rule</span>
        <input value={filter} onChange={e=>onFilterChange?.(e.target.value)} placeholder="e.g. NIV-… or AUTO_CLOSE" maxLength={80} type="search"/>
      </label>
      {grievanceId&&<span className="o-flag o-flag--navy audit-scope">Scoped to <strong>{grievanceId}</strong>
        {onClearScope&&<button type="button" className="o-scope-clear" onClick={onClearScope}>Show all cases</button>}
      </span>}
      <button type="button" className="button secondary small audit-refresh" onClick={onRetry} disabled={loading||!canRefresh} title={canRefresh?'Reload the audit trail':'Enter the demo officer key first'}>
        <RefreshCw size={15}/> {loading?'Loading…':'Refresh audit'}
      </button>
    </div>
  );

  let body:ReactNode=null;
  if(loading&&!scoped){
    body=<div aria-live="polite"><p className="micro" role="status">Loading audit trail…</p>
      <div className="audit-skeleton" aria-hidden="true"/><div className="audit-skeleton" aria-hidden="true"/><div className="audit-skeleton" aria-hidden="true"/></div>;
  }else if(unauthorized){
    body=<div className="audit-state audit-state--denied" role="status">
      <ShieldAlert size={20} aria-hidden="true"/>
      <div><strong>Audit access denied (403).</strong>
      <p className="micro">The demo officer key was rejected. Check that <code>NIVARAN_DEMO_ADMIN_KEY</code> matches the value entered above, then refresh.</p>
      <button type="button" className="button secondary small" onClick={onRetry} disabled={!canRefresh}>Retry</button></div>
    </div>;
  }else if(error){
    body=<div className="audit-state audit-state--error" role="status">
      <div><strong>Audit trail could not be loaded.</strong>
      <p className="micro">{error}</p>
      <button type="button" className="button secondary small" onClick={onRetry} disabled={!canRefresh}>Retry</button></div>
    </div>;
  }else if(!scoped){
    body=<p className="micro" role="status">Enter the demo officer key and load the dashboard to retrieve the audit trail from <code>/api/officer/audit</code>.</p>;
  }else if(scoped.length===0){
    body=<div className="audit-state" role="status"><Inbox size={20} aria-hidden="true"/>
      <p className="micro">{grievanceId?<>No audit events recorded yet for <strong>{grievanceId}</strong>. Events appear once a citizen creates and confirms a server draft.</>:<>No audit events recorded yet. Events appear once a citizen creates and confirms a server draft.</>}</p></div>;
  }else if(visible.length===0){
    body=<p className="micro" role="status">No events match “{filter}”. Clear the filter to see all {scoped.length} events.</p>;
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
              {caseStatusValue&&<span className="audit-current-status"><span className="audit-current-status__label">Current case status</span><span className="status-tag audit-status">{caseStatusValue}</span></span>}
            </div>
            <time className="audit-time" dateTime={e.created_at} title={e.created_at}>{formatTime(e.created_at)}</time>
          </div>
          <div className="audit-actor-row">
            <span className={`audit-actor audit-actor--${group}`}>{e.actor}</span>
            {caption&&<span className="audit-actor-caption">{caption}</span>}
          </div>
          <p className="audit-action">{e.action}
            {e.rule_code&&<span className="audit-rule">{e.rule_code}</span>}
          </p>
          <p className="audit-reason">{e.reason}</p>
          <small className="audit-event-id">event {e.event_id.slice(0,8)}</small>
        </li>;
      })}
    </ol>;
  }

  return <section className="card" id="audit" aria-labelledby="audit-heading" aria-busy={loading}>
    <div className="icon-heading"><History size={21} aria-hidden="true"/><h2 id="audit-heading">Audit trail &amp; decision explainability</h2></div>
    <p className="micro">Up to <b>200 most recent audit events</b> are returned by <code>/api/officer/audit</code>, newest first: actor, action, timestamp, policy rule and reason. This limits what the endpoint returns per response; it does not limit how many events are stored in the database. <code>POLICY_ENGINE</code> and <code>SYSTEM_ROUTER</code> entries are deterministic policy and routing records, not AI-model decisions. Citizen tokens, raw complaint text and personal identifiers are never part of this feed.</p>
    {controls}
    {body}
    {events&&scoped&&scoped.length>0&&<p className="micro audit-count">{visible.length} of {scoped.length} event(s) shown{grievanceId?` for ${grievanceId}`:''}{query?` matching “${filter}”`:''}. Up to 200 most recent events are returned per refresh.</p>}
  </section>;
}
