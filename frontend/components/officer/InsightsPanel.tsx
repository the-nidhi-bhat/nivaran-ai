'use client';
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
  if(loading)return <div aria-live="polite"><p className="micro" role="status">Loading insights…</p><div className="o-skeleton" aria-hidden="true"/><div className="o-skeleton" aria-hidden="true"/></div>;
  if(unauthorized)return <div className="o-state o-state--denied" role="status"><ShieldAlert size={19} aria-hidden="true"/><div><strong>Access denied (403).</strong><p className="micro">Check the demo officer key, then load the dashboard again.</p><button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>Retry</button></div></div>;
  if(error)return <div className="o-state o-state--error" role="status"><div><strong>Insights could not be loaded.</strong><p className="micro">{error}</p><button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>Retry</button></div></div>;
  return <div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">{empty}</p></div>;
}

export default function InsightsPanel({insights,loading,error,unauthorized,canLoad,simulateDays,onSimulateDays,onRetry,onSelectCase}:InsightsPanelProps){
  const radar=insights?.incident_candidates;
  const sla=insights?.sla_alerts;
  const hasData=!!insights;

  return <>
    <section className="card o-card" id="radar" aria-labelledby="radar-heading">
      <div className="o-card-head">
        <div className="icon-heading"><Network size={20} aria-hidden="true"/><h2 id="radar-heading">RootCause Radar</h2></div>
      </div>
      <p className="micro">Deterministic baseline: same category + broad locality. Proposals only — no ticket is ever merged or closed from here.</p>
      {!hasData||loading||error||unauthorized
        ? <StateBlock loading={loading} error={error} unauthorized={unauthorized} canLoad={canLoad} onRetry={onRetry} empty="No candidate groups to show until the dashboard is loaded."/>
        : radar&&radar.length>0
          ? <ul className="o-radar">
              {radar.map(g=><li key={g.candidate_key} className="o-radar-item">
                <div className="o-radar-top"><strong>{g.category_id} · {g.broad_location}</strong><span className="o-count">{g.count} cases</span></div>
                <div className="o-badges"><StatusPill label={g.status}/></div>
                <p className="o-radar-reason">{g.reason}</p>
                <div className="o-chip-row">
                  {g.grievance_ids.map(id=><button key={id} type="button" className="o-chip" onClick={()=>onSelectCase(id)} title={`Open ${id} in the case workspace`}>{id}</button>)}
                </div>
              </li>)}
            </ul>
          : <div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">No candidate groups right now. Two or more non-protected cases in the same category and broad locality are required.</p></div>}
      {insights&&<p className="micro o-note">analysis_mode: <code>{insights.analysis_mode}</code> — not a trained or semantic model.</p>}
    </section>

    <section className="card o-card" id="sla" aria-labelledby="sla-heading">
      <div className="o-card-head">
        <div className="icon-heading"><AlarmClock size={20} aria-hidden="true"/><h2 id="sla-heading">SLA Rescue</h2></div>
        {insights?.simulated_clock&&<StatusPill label={`SIMULATED +${insights.simulated_days_ahead}d`} tone="amber"/>}
      </div>
      <p className="micro">Deterministic due-date warnings from the configured SLA — not a predictive model.</p>
      <div className="o-sim-control">
        <label className="field o-field" htmlFor="sim-clock"><span><Clock size={13} aria-hidden="true"/> Simulated clock (scenario testing only)</span>
          <select id="sim-clock" value={simulateDays} onChange={e=>onSimulateDays(Number(e.target.value))} disabled={!canLoad||!hasData}>
            {[0,1,2,3,4,5,7,10,15].map(d=><option key={d} value={d}>{d===0?'Real time (no shift)':`+${d} day${d>1?'s':''} ahead`}</option>)}
          </select>
        </label>
        <p className="micro">Applies <code>simulate_days_ahead</code> to <code>/api/officer/insights</code>. Results are explicitly labeled and never presented as real early warnings.</p>
      </div>
      {!hasData||loading||error||unauthorized
        ? <StateBlock loading={loading} error={error} unauthorized={unauthorized} canLoad={canLoad} onRetry={onRetry} empty="No SLA alerts to show until the dashboard is loaded."/>
        : sla&&sla.length>0
          ? <ul className="o-sla">
              {sla.map(a=><li key={a.grievance_id} className="o-sla-item">
                <div className="o-sla-top">
                  <button type="button" className="o-chip o-chip--strong" onClick={()=>onSelectCase(a.grievance_id)} title={`Open ${a.grievance_id} in the case workspace`}>{a.grievance_id}</button>
                  <StatusPill label={a.severity}/>
                </div>
                <p className="micro">{a.hours_remaining}h remaining · due {new Date(a.due_at).toLocaleString()}</p>
                <p className="micro">{a.basis}</p>
              </li>)}
            </ul>
          : <div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">No due-soon or overdue alerts at the current clock.</p></div>}
      {insights?.simulated_clock&&<p className="micro o-warn">Simulated clock active (+{insights.simulated_days_ahead} days). These are test values, not live warnings.</p>}
    </section>
  </>;
}
