'use client';

import {useState} from 'react';
import {Badge, Button, Card} from '@/components/design-system/Primitives';
import {RootCauseRadar, SlaRescue} from '@/components/officer/InsightsPanel';
import IncidentEvidenceCard from '@/components/officer/IncidentEvidenceCard';
import NotificationsPanel from '@/components/officer/NotificationsPanel';
import {safeOperationalNote} from '@/components/officer/PolicyDecisionCertificate';
import {forOfficer, type Directory, type Escalation, type Incident} from './api';
import {Data, Records, useAdmin, useAdminData, useFormat} from './shared';
import {useAdminCopy} from './copy';
import {useCaseSet} from './Overview';

function useOperationContext() {
  const {t}=useAdminCopy();
  const {token, user, expire, refresh, openCase} = useAdmin();
  const directory = useAdminData<Directory>('/api/admin/departments');
  const names = new Map(directory.result?.data?.departments.map(item => [item.department_id, t(item.department_name)]));
  return {token, user: {...user, department_assignment: null}, onExpired: expire, onChanged: refresh, onSelectCase: openCase,
    departmentName: (id?: string | null) => id ? names.get(id) ?? id : '—'};
}

export function Incidents() {
  const {t} = useAdminCopy();
  const {date} = useFormat();
  const ctx = useOperationContext();
  const records = useAdminData<{incidents: Incident[]}>('/api/admin/incidents');
  const cases = useCaseSet();
  // A manual lookup can change the card without changing the selected table row.
  const [selected, setSelected] = useState<{id:string; revision:number}>();
  return <>
    <Card title={t('Recorded regional incidents')} id="regional-incidents">
      <Data source={records}>{data => <Records title="Recorded regional incidents" headers={['Incident ID', 'Status', 'Grouping rationale', 'Members', 'Created', 'Action']}
        rows={data.incidents.map(item => ({id: item.incident_id, cells: [
          item.incident_id, <Badge>{t(item.status)}</Badge>,
          item.rationale === '[PROTECTED_INCIDENT_RATIONALE_WITHHELD]' ? t('Withheld') : safeOperationalNote(item.rationale),
          item.grievance_ids.join(', '), date(item.created_at),
          <Button onClick={() => setSelected(previous => ({id:item.incident_id, revision:(previous?.revision ?? 0) + 1}))}>{t('Open incident')}</Button>,
        ]}))}/>}</Data>
      {selected && <Button onClick={() => setSelected(undefined)}>{t('Show incident candidates')}</Button>}
    </Card>
    <Data source={cases}>{rows => {
      const converted = rows.map(forOfficer);
      return selected ? <IncidentEvidenceCard key={selected.revision} adminKey={ctx.token} initialIncident={selected.id} cases={converted}
        onChanged={ctx.onChanged} onExpired={ctx.onExpired} onSelectCase={ctx.onSelectCase} departmentName={ctx.departmentName}/> :
        <RootCauseRadar {...ctx} cases={converted}/>;
    }}</Data>
  </>;
}

export function Escalations() {
  const {t} = useAdminCopy();
  const {date} = useFormat();
  const ctx = useOperationContext();
  const alerts = useAdminData<{alerts: Escalation[]}>('/api/admin/sla-alerts');
  const cases = useCaseSet();
  const byId = new Map(cases.result?.data?.map(item => [item.grievance_id, item]));
  return <>
    <Card title={t('Recorded SLA escalations')} id="regional-escalations">
      <p>{t('The server returns up to 200 escalation records. Risk reasons appear in the deadline monitor when available.')}</p>
      <Data source={alerts}>{data => <Records title="Recorded SLA escalations" headers={['Grievance ID', 'Category ID', 'Department', 'SLA deadline', 'Status', 'Recorded event', 'Created']}
        rows={data.alerts.map(item => ({id: item.notification_id, cells: [
          <Button onClick={() => ctx.onSelectCase(item.grievance_id)}>{item.grievance_id}</Button>, item.category_id,
          ctx.departmentName(byId.get(item.grievance_id)?.department_id), date(item.due_at), <Badge>{t(item.state)}</Badge>,
          item.event_key, date(item.created_at),
        ]}))}/>}</Data>
    </Card>
    <SlaRescue {...ctx} cases={cases.result?.data?.map(forOfficer) ?? []}/>
  </>;
}

export function Notifications() {
  const {token, expire, refresh, openCase} = useAdmin();
  return <NotificationsPanel token={token} onExpired={expire} onChanged={refresh} onSelectCase={openCase} canOpen={() => true}/>;
}
