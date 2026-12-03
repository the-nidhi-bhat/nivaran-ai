'use client';
import {useState} from 'react';
import {useOfficerCopy} from '@/components/officer/officer-copy';
import {Network,AlarmClock,RefreshCw,ShieldAlert,Inbox,Clock,CheckCircle2,Scissors} from 'lucide-react';
import type{Insights,IncidentCandidate,SlaScanResult} from '@/lib/api';
import {approveIncidentCandidate,scanSlaEscalations,splitIncidentMember} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type InsightsPanelProps={
  insights:Insights|null;
  loading:boolean;
  error:string|null;
  unauthorized:boolean;
  canLoad:boolean;
  adminKey:string;
  simulateDays:number;
  onSimulateDays:(v:number)=>void;
  onRetry:()=>void;
  onSelectCase:(gid:string)=>void;
};

type ApprovedIncident={incident_id:string;members:string[]};

function StateBlock({loading,error,unauthorized,canLoad,onRetry,empty}:{loading:boolean;error:string|null;unauthorized:boolean;canLoad:boolean;onRetry:()=>void;empty:string}){
  const {t}=useOfficerCopy();
  if(loading)return <div aria-live="polite"><p className="micro" role="status">{t("Loading insights…")}</p><div className="o-skeleton" aria-hidden="true"/><div className="o-skeleton" aria-hidden="true"/></div>;
  if(unauthorized)return <div className="o-state o-state--denied" role="status"><ShieldAlert size={19} aria-hidden="true"/><div><strong>{t("Access denied (403).")}</strong><p className="micro">{t("Check the demo officer key, then load the dashboard again.")}</p><button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>{t("Retry")}</button></div></div>;
  if(error)return <div className="o-state o-state--error" role="status"><div><strong>{t("Insights could not be loaded.")}</strong><p className="micro">{error}</p><button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>{t("Retry")}</button></div></div>;
  return <div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">{empty}</p></div>;
}

export default function InsightsPanel({insights,loading,error,unauthorized,canLoad,adminKey,simulateDays,onSimulateDays,onRetry,onSelectCase}:InsightsPanelProps){
  const {locale,t}=useOfficerCopy();
  const [approved,setApproved]=useState<Record<string,ApprovedIncident>>({});
  const [busy,setBusy]=useState<string|null>(null);
  const [actionError,setActionError]=useState<string|null>(null);
  const [slaScan,setSlaScan]=useState<SlaScanResult|null>(null);
  const [slaBusy,setSlaBusy]=useState(false);
  const [slaError,setSlaError]=useState<string|null>(null);
  const radar=insights?.incident_candidates;
  const sla=insights?.sla_alerts;
  const hasData=!!insights;

  async function approveGroup(g:IncidentCandidate){
    if(!adminKey||busy)return;
    setBusy(`approve:${g.candidate_key}`);setActionError(null);
    try{
      const result=await approveIncidentCandidate({
        category_id:g.category_id,
        broad_location:g.broad_location,
        grievance_ids:g.grievance_ids,
        rationale:`Officer approved the proposed ${g.category_id} group for ${g.broad_location}. Similarity is review evidence, not proof of one incident.`,
      },adminKey);
      setApproved(prev=>({...prev,[g.candidate_key]:{incident_id:result.incident_id,members:result.members.map(m=>m.grievance_id)}}));
    }catch(e){
      setActionError(e instanceof Error?e.message:'The incident group could not be approved.');
    }finally{setBusy(null);}
  }

  async function splitMember(incidentId:string,gid:string){
    if(!adminKey||busy)return;
    setBusy(`split:${gid}`);setActionError(null);
    try{
      const result=await splitIncidentMember(incidentId,gid,adminKey);
      setApproved(prev=>{
        const next={...prev};
        for(const [key,value] of Object.entries(next)){
          if(value.incident_id===incidentId)next[key]={...value,members:value.members.filter(id=>id!==gid)};
        }
        return next;
      });
      if(result.members_remaining<2)setActionError(null);
    }catch(e){
      setActionError(e instanceof Error?e.message:'The member could not be split from the group.');
    }finally{setBusy(null);}
  }

  async function persistSla(){
    if(!adminKey||slaBusy)return;
    setSlaBusy(true);setSlaError(null);
    try{setSlaScan(await scanSlaEscalations(simulateDays,adminKey));}
    catch(e){setSlaError(e instanceof Error?e.message:'SLA escalations could not be persisted.');}
    finally{setSlaBusy(false);}
  }

  return <>
    <section className="card o-card" id="radar" aria-labelledby="radar-heading">
      <div className="o-card-head">
        <div className="icon-heading"><Network size={20} aria-hidden="true"/><h2 id="radar-heading">{t("RootCause Radar")}</h2></div>
      </div>
      <p className="micro">{t("Cases with the same category and locality are proposed for review. Each keeps its own reference. Similarity is review evidence, not proof of a single incident.")}</p>
      {actionError&&<p className="o-warn" role="alert">{actionError}</p>}
      {!hasData||loading||error||unauthorized
        ? <StateBlock loading={loading} error={error} unauthorized={unauthorized} canLoad={canLoad} onRetry={onRetry} empty={t("No candidate groups to show until the dashboard is loaded.")}/>
        : radar&&radar.length>0
          ? <ul className="o-radar">
              {radar.map(g=>{
                const group=approved[g.candidate_key];
                const approving=busy===`approve:${g.candidate_key}`;
                return <li key={g.candidate_key} className="o-radar-item">
                  <div className="o-radar-top"><strong>{g.category_id} · {g.broad_location}</strong><span className="o-count">{g.count} {t("cases")}</span></div>
                  <div className="o-badges"><StatusPill label={g.status}/></div>
                  <p className="o-radar-reason">{g.reason}</p>
                  <div className="o-chip-row">
                    {g.grievance_ids.map(id=><button key={id} type="button" className="o-chip" onClick={()=>onSelectCase(id)} aria-label={`${t("Case detail")} · ${id}`}>{id}</button>)}
                  </div>
                  {group
                    ? <div className="o-radar-approved">
                        <p className="micro"><CheckCircle2 size={14} aria-hidden="true"/> {t("Incident group")} <code>{group.incident_id}</code></p>
                        <ul className="o-chip-row" aria-label={t("Incident members")}>
                          {group.members.map(id=><li key={id} className="o-chip-row__item">
                            <button type="button" className="o-chip" onClick={()=>onSelectCase(id)} aria-label={`${t("Case detail")} · ${id}`}>{id}</button>
                            <button type="button" className="button secondary small" onClick={()=>void splitMember(group.incident_id,id)}
                              disabled={!!busy} aria-label={`${t("Split member")} · ${id}`}>
                              <Scissors size={13} aria-hidden="true"/> {busy===`split:${id}`?t("Working…"):t("Split")}
                            </button>
                          </li>)}
                        </ul>
                        <p className="micro">{t("Splitting removes only the coordination link. The grievance, its ID and its audit history are preserved.")}</p>
                      </div>
                    : <button type="button" className="button secondary small" onClick={()=>void approveGroup(g)} disabled={!canLoad||!adminKey||!!busy}
                        aria-busy={approving}>
                        <RefreshCw size={14} aria-hidden="true"/> {approving?t("Approving…"):t("Approve group")}
                      </button>}
                </li>;
              })}
            </ul>
          : <div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">{t("No candidate groups right now. Two or more non-protected cases in the same category and broad locality are required.")}</p></div>}
      {insights&&<p className="micro o-note">{t("Analysis method")} · <code>{insights.analysis_mode}</code></p>}
    </section>

    <section className="card o-card" id="sla" aria-labelledby="sla-heading">
      <div className="o-card-head">
        <div className="icon-heading"><AlarmClock size={20} aria-hidden="true"/><h2 id="sla-heading">{t("SLA Rescue")}</h2></div>
        {insights?.simulated_clock&&<StatusPill label={`${t("Test clock")} +${insights.simulated_days_ahead}`} tone="amber"/>}
      </div>
      <p className="micro">{t("Warnings compare the configured deadline with the selected clock. Persisting an escalation writes an idempotent notification and audit event.")}</p>
      <div className="o-sim-control">
        <label className="field o-field" htmlFor="sim-clock"><span><Clock size={13} aria-hidden="true"/> {t("Simulated clock")}</span>
          <select id="sim-clock" value={simulateDays} onChange={e=>onSimulateDays(Number(e.target.value))} disabled={!canLoad||(!hasData&&!error)}>
            {[0,1,2,3,4,5,7,10,15].map(d=><option key={d} value={d}>{d===0?t("Real time (no shift)"):`+${d} ${t("days")}`}</option>)}
          </select>
        </label>
        <p className="micro">{t("Move the clock forward to inspect test alerts.")}</p>
      </div>
      <div className="o-actions-row">
        <button type="button" className="button secondary small" onClick={()=>void persistSla()} disabled={!canLoad||!adminKey||slaBusy}
          aria-busy={slaBusy}>
          <AlarmClock size={14} aria-hidden="true"/> {slaBusy?t("Persisting…"):t("Persist SLA escalations")}
        </button>
        <p className="micro">{t("Deterministic historical baseline · no trained model")}</p>
      </div>
      {slaError&&<p className="o-warn" role="alert">{slaError}</p>}
      {slaScan&&<div className="o-state" role="status">
        <CheckCircle2 size={19} aria-hidden="true"/>
        <p className="micro">{t("Escalation scan")}: {slaScan.persisted_count} {t("new")} · {slaScan.duplicate_count} {t("duplicate")} · {slaScan.alerts.length} {t("alerts")} {t("at clock")} +{slaScan.simulated_days_ahead} {t("days")}</p>
      </div>}
      {!hasData||loading||error||unauthorized
        ? <StateBlock loading={loading} error={error} unauthorized={unauthorized} canLoad={canLoad} onRetry={onRetry} empty={t("No SLA alerts to show until the dashboard is loaded.")}/>
        : sla&&sla.length>0
          ? <ul className="o-sla">
              {sla.map(a=><li key={a.grievance_id} className="o-sla-item">
                <div className="o-sla-top">
                  <button type="button" className="o-chip o-chip--strong" onClick={()=>onSelectCase(a.grievance_id)} aria-label={`${t("Case detail")} · ${a.grievance_id}`}>{a.grievance_id}</button>
                  <StatusPill label={a.severity}/>
                </div>
                <p className="micro">{a.hours_remaining} {t("hours remaining")} · {new Date(a.due_at).toLocaleString(locale)}</p>
                <p className="micro">{a.basis}</p>
              </li>)}
            </ul>
          : <div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">{t("No due-soon or overdue alerts at the current clock.")}</p></div>}
      {insights?.simulated_clock&&<p className="micro o-warn">{t("Test clock")} · +{insights.simulated_days_ahead} {t("days")}</p>}
    </section>
  </>;
}
