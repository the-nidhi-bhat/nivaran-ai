'use client';
import {useMemo,type ReactNode} from 'react';
import {CheckCircle2,Circle,History,RefreshCw,ShieldAlert,Inbox} from 'lucide-react';
import type{AuditEvent} from '@/lib/api';
import {ACTOR_GROUP,ACTOR_LABEL,formatAuditTime} from '@/components/officer/AuditTimeline';
import StatusPill from '@/components/officer/StatusPill';
import {useOfficerCopy} from '@/components/officer/officer-copy';

export type TrustTrailProps={
  events:AuditEvent[]|null;
  loading:boolean;
  error:string|null;
  unauthorized:boolean;
  canRefresh:boolean;
  onRetry:()=>void;
  grievanceId:string|null;
  caseStatus?:string|null;
  sensitive?:boolean;
};

type Stage={
  key:string;
  label:string;
  match:(event:AuditEvent)=>boolean;
};

const HUMAN_REVIEW_RULES=new Set(['SENSITIVE_HUMAN_ONLY','IDENTITY_PROTECTED_HUMAN','LOW_CONFIDENCE','CATEGORY_UNKNOWN']);

const isRoutingEvent=(event:AuditEvent)=>(event.actor==='SYSTEM_ROUTER'&&event.action==='ASSIGN_OR_ESCALATE')||
  (event.actor==='AGENT'&&event.action==='POLICY_GATE');
const isFeedbackDecision=(event:AuditEvent)=>event.actor==='POLICY_ENGINE'&&
  (event.action==='AUTO_CLOSE'||event.action==='AUTO_CLOSE_DENIED');
const isDispute=(event:AuditEvent)=>event.actor==='CITIZEN'&&event.action==='DISPUTE';

const STAGES:Stage[]=[
  {key:'citizen_intake',label:'Citizen intake',match:e=>e.actor==='CITIZEN'&&e.action==='DRAFT_CREATED'},
  {key:'citizen_confirmation',label:'Citizen confirmation and routing',match:isRoutingEvent},
  {key:'policy',label:'Policy evaluation',match:e=>e.action==='POLICY_GATE'&&(e.actor==='POLICY_ENGINE'||e.actor==='AGENT')},
  {key:'assignment',label:'Assignment',match:e=>isRoutingEvent(e)&&e.rule_code==='ROUTING_PERMITTED'},
  {key:'human_review',label:'Human review requested',match:e=>isRoutingEvent(e)&&HUMAN_REVIEW_RULES.has(e.rule_code??'')},
  {key:'completion',label:'Work completion recorded',match:e=>e.action==='WORK_COMPLETED'&&(e.actor==='DEMO_OFFICER'||e.actor==='AGENT')},
  {key:'citizen_verdict',label:'Citizen feedback',match:e=>isDispute(e)||isFeedbackDecision(e)},
  {key:'closure',label:'Closure',match:e=>isFeedbackDecision(e)&&e.action==='AUTO_CLOSE'},
  {key:'reopening',label:'Reopening',match:isDispute},
];

export default function TrustTrail({events,loading,error,unauthorized,canRefresh,onRetry,grievanceId,caseStatus,sensitive=false}:TrustTrailProps){
  const {locale,t,statusLabel}=useOfficerCopy();

  const caseEvents=useMemo(()=>{
    if(!events||!grievanceId)return [];
    return events.filter(e=>e.grievance_id===grievanceId).slice().sort((a,b)=>a.created_at.localeCompare(b.created_at));
  },[events,grievanceId]);

  const stageViews=useMemo(()=>STAGES.map(stage=>({...stage,events:caseEvents.filter(stage.match)})),[caseEvents]);

  let body:ReactNode;
  if(unauthorized){
    body=<div className="audit-state audit-state--denied" role="status">
      <ShieldAlert size={20} aria-hidden="true"/>
      <div><strong>{t('Trust Trail access denied (403).')}</strong>
        <p className="micro">{t('Check your demo officer key and try again.')}</p>
        <button type="button" className="button secondary small" onClick={onRetry} disabled={!canRefresh}>{t('Retry')}</button></div>
    </div>;
  }else if(error){
    body=<div className="audit-state audit-state--error" role="status">
      <div><strong>{t('Trust Trail could not be loaded.')}</strong>
        <p className="micro">{error}</p>
        <button type="button" className="button secondary small" onClick={onRetry} disabled={!canRefresh}>{t('Retry')}</button></div>
    </div>;
  }else if(loading&&!events){
    body=<div aria-live="polite"><p className="micro" role="status">{t('Loading Trust Trail…')}</p>
      <div className="audit-skeleton" aria-hidden="true"/><div className="audit-skeleton" aria-hidden="true"/></div>;
  }else if(!grievanceId){
    body=<div className="audit-state" role="status"><History size={20} aria-hidden="true"/>
      <p className="micro">{t('Select a grievance from the case queue to view its case-specific Trust Trail.')}</p></div>;
  }else if(!events){
    body=<div className="audit-state" role="status"><Inbox size={20} aria-hidden="true"/>
      <p className="micro">{t('Load the dashboard to retrieve the recorded audit events for this grievance.')}</p></div>;
  }else{
    const recordedStages=stageViews.filter(stage=>stage.events.length>0).length;
    body=<>
      <div className="o-subcard" style={{marginTop:'12px'}}>
        <div className="o-subcard-head"><strong className="o-mono">{grievanceId}</strong>{caseStatus?<StatusPill label={caseStatus}/>:null}</div>
        {sensitive&&<div className="o-badges"><span className="o-flag o-flag--amber"><ShieldAlert size={13} aria-hidden="true"/> {t('Sensitive case — redacted audit fields only')}</span></div>}
        <dl className="o-fields o-fields--tight">
          <div><dt>{t('Selected grievance')}</dt><dd className="o-mono">{grievanceId}</dd></div>
          <div><dt>{t('Recorded events')}</dt><dd>{caseEvents.length}</dd></div>
          <div><dt>{t('First recorded')}</dt><dd>{caseEvents.length?formatAuditTime(caseEvents[0].created_at,locale):'—'}</dd></div>
          <div><dt>{t('Latest recorded')}</dt><dd>{caseEvents.length?formatAuditTime(caseEvents[caseEvents.length-1].created_at,locale):'—'}</dd></div>
        </dl>
      </div>

      <div className="o-subcard">
        <div className="o-subcard-head"><strong>{t('Recorded stages')}</strong><span className="o-count">{recordedStages}/{stageViews.length}</span></div>
        <ul className="trust-stages">
          {stageViews.map(stage=>{
            const recorded=stage.events.length>0;
            const latest=recorded?stage.events[stage.events.length-1]:null;
            return <li key={stage.key} className={`trust-stage${recorded?' is-recorded':''}`}>
              <span className="trust-stage-icon" aria-hidden="true">{recorded?<CheckCircle2 size={17}/>:<Circle size={17}/>}</span>
              <div>
                <strong>{t(stage.label as any)}</strong>
                <p className="micro">{recorded&&latest?`${stage.events.length} ${t('event')}${stage.events.length===1?'':'s'} · ${formatAuditTime(latest.created_at,locale)}`:t('Not recorded in audit')}</p>
              </div>
            </li>;
          })}
        </ul>
        <p className="micro o-note">{t('Stages show only matching audit events. "Not recorded" means no matching event exists in the audit log; it does not prove the action did not occur.')}</p>
      </div>

      <div className="o-subcard">
        <div className="o-subcard-head"><strong>{t('Chronological timeline')}</strong><span className="o-count">{caseEvents.length}</span></div>
        {caseEvents.length===0
          ?<div className="audit-state" role="status"><Inbox size={20} aria-hidden="true"/>
            <p className="micro">{t('No audit events are recorded for this grievance yet.')}</p></div>
          :<ol className="audit-list" aria-label={t('Chronological timeline')}>
            {caseEvents.map((event,index)=>{
              const group=ACTOR_GROUP[event.actor]||'neutral';
              const caption=ACTOR_LABEL[event.actor];
              return <li className="audit-event" key={event.event_id}>
                <div className="audit-meta">
                  <div className="audit-case"><strong>{event.grievance_id}</strong>
                    <span className="audit-current-status"><span className="audit-current-status__label">{t('event')} {index+1}</span></span>
                  </div>
                  <time className="audit-time" dateTime={event.created_at} title={event.created_at}>{formatAuditTime(event.created_at,locale)}</time>
                </div>
                <div className="audit-actor-row">
                  <span className={`audit-actor audit-actor--${group}`}>{event.actor}</span>
                  {caption&&<span className="audit-actor-caption">{statusLabel(caption)}</span>}
                </div>
                <p className="audit-action">{event.action}
                  {event.rule_code&&<span className="audit-rule">{event.rule_code}</span>}
                </p>
                {!sensitive&&event.reason&&<p className="audit-reason">{event.reason}</p>}
                <small className="audit-event-id">event {event.event_id.slice(0,8)}</small>
              </li>;
            })}
          </ol>}
        <p className="micro o-note">{t('The timeline shows recorded timestamps, actors, actions and policy rules. Free-text reasons are withheld for protected cases.')}</p>
      </div>
    </>;
  }

  return <section className="card o-card" id="trust-trail" aria-labelledby="trust-trail-heading" aria-busy={loading}>
    <div className="o-card-head">
      <div className="icon-heading"><History size={20} aria-hidden="true"/><h2 id="trust-trail-heading">{t('Trust Trail')}</h2></div>
      <button type="button" className="button secondary small" onClick={onRetry} disabled={loading||!canRefresh} title={canRefresh?t('Reload the Trust Trail'):t('Enter the demo officer key first')}>
        <RefreshCw size={15} aria-hidden="true"/> {loading?t('Loading…'):t('Refresh')}
      </button>
    </div>
    <p className="micro">{t('A case-specific view of the audit events recorded for the selected grievance. Every entry is read from the server audit log; nothing is fabricated or silently replaced.')}</p>
    <p className="micro">{t('Selected grievance')} · <strong className="o-mono">{grievanceId||t('None selected')}</strong></p>
    {body}
  </section>;
}