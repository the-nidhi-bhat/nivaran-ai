'use client';
import {useOfficerCopy} from '@/components/officer/officer-copy';
import {Network,AlarmClock,RefreshCw,ShieldAlert,Inbox,Clock} from 'lucide-react';
import type{Insights} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type InsightsPanelProps={
  insights:Insights|null;
  loading:boolean;
  error:string|null;
  unauthorized:boolean;
  canLoad:boolean;
  simulateDays:number;
  onSimulateDays:(v:number)=>void;
  onRetry:()=>void;
  onSelectCase:(gid:string)=>void;
};

function StateBlock({loading,error,unauthorized,canLoad,onRetry,empty}:{loading:boolean;error:string|null;unauthorized:boolean;canLoad:boolean;onRetry:()=>void;empty:string}){
  const {locale,t,statusLabel}=useOfficerCopy();
  if(loading)return <div aria-live="polite"><p className="micro" role="status">{t("Loading insights…")}</p><div className="o-skeleton" aria-hidden="true"/><div className="o-skeleton" aria-hidden="true"/></div>;
  if(unauthorized)return <div className="o-state o-state--denied" role="status"><ShieldAlert size={19} aria-hidden="true"/><div><strong>{t("Access denied (403).")}</strong><p className="micro">{t("Check the demo officer key, then load the dashboard again.")}</p><button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>{t("Retry")}</button></div></div>;
  if(error)return <div className="o-state o-state--error" role="status"><div><strong>{t("Insights could not be loaded.")}</strong><p className="micro">{error}</p><button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>{t("Retry")}</button></div></div>;
  return <div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">{empty}</p></div>;
}

export default function InsightsPanel({insights,loading,error,unauthorized,canLoad,simulateDays,onSimulateDays,onRetry,onSelectCase}:InsightsPanelProps){
  const {locale,t,statusLabel}=useOfficerCopy();
  const radar=insights?.incident_candidates;
  const sla=insights?.sla_alerts;
  const hasData=!!insights;

  return <>
    <section className="card o-card" id="radar" aria-labelledby="radar-heading">
      <div className="o-card-head">
        <div className="icon-heading"><Network size={20} aria-hidden="true"/><h2 id="radar-heading">{t("RootCause Radar")}</h2></div>
      </div>
      <p className="micro">{t("Cases with the same category and locality are proposed for review. Each keeps its own reference. Group approval is unavailable.")}</p>
      {!hasData||loading||error||unauthorized
        ? <StateBlock loading={loading} error={error} unauthorized={unauthorized} canLoad={canLoad} onRetry={onRetry} empty={t("No candidate groups to show until the dashboard is loaded.")}/>
        : radar&&radar.length>0
          ? <ul className="o-radar">
              {radar.map(g=><li key={g.candidate_key} className="o-radar-item">
                <div className="o-radar-top"><strong>{g.category_id} · {g.broad_location}</strong><span className="o-count">{g.count} {t("cases")}</span></div>
                <div className="o-badges"><StatusPill label={g.status}/></div>
                <p className="o-radar-reason">{g.reason}</p>
                <div className="o-chip-row">
                  {g.grievance_ids.map(id=><button key={id} type="button" className="o-chip" onClick={()=>onSelectCase(id)} aria-label={`${t("Case detail")} · ${id}`}>{id}</button>)}
                </div>
              </li>)}
            </ul>
          : <div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">{t("No candidate groups right now. Two or more non-protected cases in the same category and broad locality are required.")}</p></div>}
      {insights&&<p className="micro o-note">{t("Analysis method")} · <code>{insights.analysis_mode}</code></p>}
    </section>

    <section className="card o-card" id="sla" aria-labelledby="sla-heading">
      <div className="o-card-head">
        <div className="icon-heading"><AlarmClock size={20} aria-hidden="true"/><h2 id="sla-heading">{t("SLA Rescue")}</h2></div>
        {insights?.simulated_clock&&<StatusPill label={`${t("Test clock")} +${insights.simulated_days_ahead}`} tone="amber"/>}
      </div>
      <p className="micro">{t("Warnings compare the configured deadline with the selected clock.")}</p>
      <div className="o-sim-control">
        <label className="field o-field" htmlFor="sim-clock"><span><Clock size={13} aria-hidden="true"/> {t("Simulated clock")}</span>
          <select id="sim-clock" value={simulateDays} onChange={e=>onSimulateDays(Number(e.target.value))} disabled={!canLoad||(!hasData&&!error)}>
            {[0,1,2,3,4,5,7,10,15].map(d=><option key={d} value={d}>{d===0?t("Real time (no shift)"):`+${d} ${t("days")}`}</option>)}
          </select>
        </label>
        <p className="micro">{t("Move the clock forward to inspect test alerts.")}</p>
      </div>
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
