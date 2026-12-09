'use client';

import {useState} from 'react';
import {Alert, Badge, Button, Card, Field} from '@/components/design-system/Primitives';
import {IncidentEvidenceSummary} from '@/components/officer/IncidentEvidenceCard';
import type {IncidentRecord, IntelligenceReport} from '@/components/officer/intelligence-api';
import {encoded, locked, type Notifications, type Queue} from './api';
import {Data, Records, CaseLink, useAuditData, useAuditor} from './shared';
import {useAuditCopy} from './copy';

export function Incidents() {
  const {t} = useAuditCopy();
  const {open} = useAuditor();
  const [id, setId] = useState('');
  const recorded = useAuditData<IncidentRecord>(id ? '/api/incident-groups/' + encoded(id) : null);
  const report = useAuditData<IntelligenceReport>('/api/officer/insights');
  return <>
    <Card title={t('Find a recorded incident')} id="auditor-incident-lookup">
      <p>{t('Auditors can look up a known incident ID. The auditor API does not provide a regional incident directory or recorded grouping method.')}</p>
      <form method="post" className="admin-filters" onSubmit={event => {
        event.preventDefault();
        setId(String(new FormData(event.currentTarget).get('incident')).trim());
      }}>
        <Field label={t('Incident ID')}><input name="incident" required maxLength={80}/></Field>
        <Button variant="primary" type="submit">{t('Open incident')}</Button>
      </form>
    </Card>
    {id && <Data source={recorded}>{record => <>
      <IncidentEvidenceSummary record={record}/>
      <div className="admin-actions">{record.members.map(member => <CaseLink key={member.grievance_id} id={member.grievance_id}/>)}</div>
    </>}</Data>}
    <Card title={t('Advisory incident candidates')} id="audit-incident-candidates">
      <Data source={report}>{data => <>
        {data.incident_analysis?.semantic_available === false && <Alert>{t('Semantic grouping is unavailable. Manual incident coordination remains available.')}</Alert>}
        {data.incident_analysis?.truncated && <Alert>{t('The server limited the cases considered in this analysis.')}</Alert>}
        {data.incident_candidates.map(candidate => <IncidentEvidenceSummary key={candidate.candidate_id} candidate={candidate} onSelectCase={open}/>)}
        {!data.incident_candidates.length && <p>{t('No suggested groups were returned.')}</p>}
      </>}</Data>
    </Card>
  </>;
}

export function SlaAudit() {
  const {t, count, date} = useAuditCopy();
  const [shift, setShift] = useState(0);
  const insights = useAuditData<IntelligenceReport>(`/api/officer/insights?simulate_days_ahead=${shift}`);
  const notices = useAuditData<Notifications>('/api/notifications?channel=sla_rescue');
  const [page, setPage] = useState(1);
  const overdue = useAuditData<Queue>(`/api/officer/queue?overdue=true&page=${page}&limit=20`);
  return <>
    <Card title={t('Deadline risk estimates')} id="auditor-risk">
      <Field label={t('Simulated clock')}><select value={shift} onChange={event => setShift(Number(event.target.value))}>
        <option value={0}>{t('Real time (no shift)')}</option><option value={5}>+5 {t('days')}</option>
        <option value={10}>+10 {t('days')}</option>
      </select></Field>
      <Badge tone={shift ? 'amber' : 'blue'}>{t(shift ? 'Simulated results' : 'Real time (no shift)')}</Badge>
      <p>{t('Scores are deterministic estimates computed on request. Recorded notifications appear separately.')}</p>
      <Data source={insights}>{result => <Records name="Deadline risk estimates" headers={['Grievance ID', 'SLA deadline', 'Risk score', 'Risk explanation']}
        rows={result.sla_alerts.map(alert => ({id: alert.alert_key, cells: [
          <CaseLink id={alert.grievance_id}/>, date(alert.due_at),
          Number.isFinite(alert.risk_score) ? count(alert.risk_score) : t('Unavailable'),
          alert.risk_reasons?.map(t).join(' · ') || alert.basis,
        ]}))}/>}</Data>
    </Card>
    <Card title={t('Recorded SLA escalations')} id="audit-escalations">
      <Data source={notices}>{data => <Records name="Recorded SLA escalations" headers={['Grievance ID', 'Recorded event', 'Status', 'Timestamp']}
        rows={data.notifications.map(item => ({id: item.notification_id, cells: [
          <CaseLink id={item.grievance_id}/>, item.event_key ?? '—', t(item.state), date(item.created_at),
        ]}))}/>}</Data>
    </Card>
    <Card title={t('Overdue grievances')} id="audit-overdue">
      <p>{t('Overdue duration uses the recorded deadline and the current browser time.')}</p>
      <Data source={overdue}>{data => <>
        <Records name="Overdue grievances" headers={['Grievance ID', 'SLA deadline', 'Overdue hours']}
          rows={data.cases.map(row => ({id: row.grievance_id, cells: [
            <CaseLink id={row.grievance_id}/>, date(row.due_at),
            !locked(row) && row.due_at ? count(Math.max(0, (Date.now() - Date.parse(row.due_at)) / 3600000)) : t('Withheld'),
          ]}))}/>
        <div className="admin-actions">
          <Button disabled={page <= 1} onClick={() => setPage(n => n - 1)}>{t('Previous')}</Button>
          <Button disabled={page * 20 >= data.pagination.total} onClick={() => setPage(n => n + 1)}>{t('Next')}</Button>
        </div>
      </>}</Data>
    </Card>
  </>;
}
