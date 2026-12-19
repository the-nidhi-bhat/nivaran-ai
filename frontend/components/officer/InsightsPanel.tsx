'use client';

import {useCallback, useState} from 'react';
import {Alert, Badge, Button, Card, EmptyState, Field} from '@/components/design-system/Primitives';
import {approveIncidentCandidate, scanSlaEscalations, type OfficerCase, type SlaScanResult} from '@/lib/api';
import {caseDate, CaseStatus, protectedCase} from './CommandQueue';
import IncidentEvidenceCard, {IncidentEvidenceSummary} from './IncidentEvidenceCard';
import {officerRequest, type OfficerUser} from './command-api';
import {IntelligenceState, useIntelligenceAction} from './IntelligenceState';
import type {IntelligenceReport, NotificationFeed, RadarCandidate} from './intelligence-api';
import {useOfficerCopy} from './officer-copy';
import {useCommandData} from './use-command-data';

type Props = {token: string; cases: OfficerCase[]; onExpired: () => void; onChanged: () => void;
  onSelectCase: (id: string, section?: string) => void; departmentName: (id?: string | null) => string};

function useInsights(token: string, shift: number, onExpired: () => void) {
  const [revision, setRevision] = useState(0);
  const load = useCallback((signal: AbortSignal) => officerRequest<IntelligenceReport>(
    `/api/officer/insights?simulate_days_ahead=${shift}`, token, signal), [token, shift, revision]);
  return {result: useCommandData(load, onExpired), retry: () => setRevision(value => value + 1)};
}

function ApproveCandidate({candidate, cases, token, onApproved, onExpired}: {
  candidate: RadarCandidate; cases: OfficerCase[]; token: string; onApproved: (id: string) => void; onExpired: () => void;
}) {
  const {t} = useOfficerCopy();
  const [reason, setReason] = useState('');
  const {busy, feedback, run} = useIntelligenceAction(onExpired);
  const members = cases.filter(item => candidate.grievance_ids.includes(item.grievance_id));
  const location = members[0]?.broad_location?.trim();
  const eligible = Boolean(location && members.length === candidate.grievance_ids.length &&
    members.every(item => !protectedCase(item) && item.status !== 'DRAFT' &&
      item.category_id === candidate.category_id && item.broad_location.trim().toLowerCase() === location.toLowerCase()));
  if (!eligible || !location) return <Alert>{t('Approval requires matching authorized category and locality.')}</Alert>;
  return <form method="post" className="operation-form" onSubmit={event => {
    event.preventDefault();
    if (reason.trim().length < 10) return;
    void run(async () => {
      const input = new TextEncoder().encode(JSON.stringify([...candidate.grievance_ids].sort()));
      const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', input));
      const incidentId = 'INC-' + [...digest.slice(0, 16)].map(byte => byte.toString(16).padStart(2, '0')).join('');
      return approveIncidentCandidate({category_id: candidate.category_id, broad_location: location,
        grievance_ids: candidate.grievance_ids, rationale: reason.trim(), incident_id: incidentId}, token);
    }, response => onApproved(response.incident_id));
  }}>
    <Field label={t('Grouping rationale')}><textarea minLength={10} maxLength={1000} required value={reason} onChange={event => setReason(event.target.value)}/></Field>
    <Button variant="primary" type="submit" disabled={busy || reason.trim().length < 10}>{t('Approve group')}</Button>
    {feedback?.error && <Alert error>{t(feedback.label)}</Alert>}
  </form>;
}

export function RootCauseRadar({token, cases, onExpired, onChanged, onSelectCase, departmentName, grievanceId}: Props & {grievanceId?: string}) {
  const {t} = useOfficerCopy();
  const {result, retry} = useInsights(token, 0, onExpired);
  const [approved, setApproved] = useState<Record<string, string>>({});
  // Reopen even when a manual search replaced the previously approved record.
  const [incident, selectIncident] = useState<{id:string; revision:number}>();
  const setIncident = (id:string) => selectIncident(previous => ({id, revision:(previous?.revision ?? 0) + 1}));
  const analysis = result?.data?.incident_analysis;
  const candidates = result?.data?.incident_candidates;
  return <div id="radar" className="operational-workspace">
    <Card title={t('Incident candidates')} id="radar-heading">
      <p>{t('Related grievances keep independent IDs, workflows, and citizen verification.')}</p>
      {analysis?.analysis_mode && <Badge>{t(analysis.analysis_mode)}</Badge>}
      {analysis?.semantic_available === false && <Alert>{t('Semantic grouping is unavailable. Manual incident coordination remains available.')}</Alert>}
      {analysis?.truncated && <Alert>{t('The server limited the cases considered in this analysis.')}</Alert>}
      {!candidates ? <IntelligenceState result={result} retry={retry}/> :
        !candidates.length ? <EmptyState>{t('No suggested groups were returned.')}</EmptyState> : null}
      {candidates && <Button onClick={retry}>{t('Refresh results')}</Button>}
    </Card>
    {candidates?.map(candidate => <div key={candidate.candidate_id} className="operation-candidate">
      <IncidentEvidenceSummary candidate={candidate} cases={cases} onSelectCase={onSelectCase} departmentName={departmentName}/>
      {approved[candidate.candidate_id] ? <Button onClick={() => setIncident(approved[candidate.candidate_id])}>
        {t('Open incident')} · {approved[candidate.candidate_id]}
      </Button> : <ApproveCandidate candidate={candidate} cases={cases} token={token} onExpired={onExpired} onApproved={id => {
        setApproved(previous => ({...previous, [candidate.candidate_id]: id})); setIncident(id); onChanged();
      }}/>}
    </div>)}
    <IncidentEvidenceCard key={incident?.revision ?? 'manual'} initialIncident={incident?.id} adminKey={token} grievanceId={grievanceId} cases={cases}
      onSelectCase={onSelectCase} departmentName={departmentName} onExpired={onExpired} onChanged={onChanged}/>
  </div>;
}

export function SlaRescue({token, cases, user, onExpired, onChanged, onSelectCase, departmentName}: Props & {user: OfficerUser}) {
  const {t, locale} = useOfficerCopy();
  const [shift, setShift] = useState(0);
  const [scan, setScan] = useState<SlaScanResult>();
  const [revision, setRevision] = useState(0);
  const {result, retry} = useInsights(token, shift, onExpired);
  const {busy, feedback, run} = useIntelligenceAction(onExpired);
  const loadNotifications = useCallback((signal: AbortSignal) =>
    officerRequest<NotificationFeed>('/api/notifications?channel=sla_rescue', token, signal), [token, revision]);
  const notifications = useCommandData(shift === 0 ? loadNotifications : null, onExpired);
  const report = result?.data;
  const alerts = report?.sla_alerts;
  const simulated = report?.simulated_clock;
  const number = new Intl.NumberFormat(locale, {maximumFractionDigits: 1});
  return <div id="sla" className="operational-workspace">
    <Card title={t('Deadline monitoring')} id="sla-heading">
      <Badge tone={shift ? 'amber' : 'blue'}>{t(shift ? 'Simulated results' : 'Real time (no shift)')}</Badge>
      <p>{t('Deterministic historical baseline · no trained model')}</p>
      <label className="v4-field" htmlFor="sim-clock">{t('Simulated clock')}
        <select id="sim-clock" disabled={busy} value={shift} onChange={event => {setShift(Number(event.target.value)); setScan(undefined);}}>
          {[0, 1, 2, 3, 4, 5, 7, 10, 15].map(days => <option key={days} value={days}>{days ? `+${days} ${t('days')}` : t('Real time (no shift)')}</option>)}
        </select>
      </label>
      {user.role === 'regional_admin' && <div className="operation-links"><Button disabled={busy || shift > 0}
        onClick={() => void run(() => scanSlaEscalations(0, token), value => {
          setScan(value); setRevision(count => count + 1); retry(); onChanged();
        })}>{t('Persist SLA escalations')}</Button></div>}
      {shift > 0 && <p>{t('Simulated alerts are read-only and do not change the dashboard or queue.')}</p>}
      {feedback?.error && <Alert error>{t(feedback.label)}</Alert>}
      {scan && !shift && <Alert>{t('Escalation scan')} · {scan.persisted_count} {t('new')} · {scan.duplicate_count} {t('duplicate')} · {caseDate(scan.as_of, locale, true)}</Alert>}
      {alerts ? <Button onClick={() => {retry(); setRevision(count => count + 1);}}>{t('Refresh results')}</Button> : <IntelligenceState result={result} retry={retry}/>}
    </Card>
    {alerts?.length === 0 && <EmptyState>{t('No due-soon or overdue alerts at the current clock.')}</EmptyState>}
    {alerts?.map(alert => {
      const record = cases.find(item => item.grievance_id === alert.grievance_id && !protectedCase(item));
      const escalation = notifications?.data?.notifications.find(item => item.grievance_id === alert.grievance_id && item.event_key === alert.alert_key);
      return <Card key={alert.grievance_id} title={alert.grievance_id} id={`sla-${alert.grievance_id}`}>
        <div className="operation-flags"><Badge tone={alert.severity === 'OVERDUE' ? 'red' : 'amber'}>{t(alert.severity)}</Badge>
          {record && <CaseStatus status={record.status}/>} {simulated && <Badge tone="amber">{t('Simulated results')}</Badge>}</div>
        <dl className="command-facts operation-facts">
          <dt>{t('SLA deadline')}</dt><dd>{caseDate(alert.due_at, locale, true)}</dd>
          <dt>{t(alert.severity === 'OVERDUE' ? 'Hours overdue' : 'Hours remaining')}</dt><dd>{number.format(Math.abs(alert.hours_remaining))}</dd>
          <dt>{t('Department')}</dt><dd>{departmentName(record?.department_id)}</dd>
          {alert.risk_score != null && <><dt>{t('Heuristic risk score')}</dt><dd>{number.format(alert.risk_score)} / 100 · {alert.risk_level}</dd></>}
          {!simulated && <><dt>{t('Escalation state')}</dt><dd>{escalation ? t(escalation.state) : t(notifications?.data ? 'No matching escalation recorded' : 'Escalation state unavailable')}</dd></>}
        </dl>
        <p>{alert.basis}</p>
        {alert.risk_reasons?.length > 0 && <ul className="operation-records">{alert.risk_reasons.map(reason => <li key={reason}>{t(reason)}</li>)}</ul>}
        {alert.uncertainty?.length > 0 && <p>{t('Uncertainty')} · {alert.uncertainty.map(t).join(', ')}</p>}
        {record && <div className="operation-links">
          <Button onClick={() => onSelectCase(record.grievance_id)}>{t('Open Case Workbench')}</Button>
          <Button onClick={() => onSelectCase(record.grievance_id, 'policy-certificate')}>{t('Policy Decision Certificate')}</Button>
        </div>}
      </Card>;
    })}
  </div>;
}
