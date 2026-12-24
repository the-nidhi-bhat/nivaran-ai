'use client';

import {serviceLabel} from '../shared/service-labels';
import {EmptyState, Field} from '@/components/design-system/Primitives';
import type {Department, OfficerCase} from '@/lib/api';
import CaseMemory from './CaseMemory';
import {caseCategory, protectedCase} from './CommandQueue';
import type {OfficerUser, Workbench} from './command-api';
import IncidentEvidenceCard from './IncidentEvidenceCard';
import {RootCauseRadar, SlaRescue} from './InsightsPanel';
import {IntelligenceState} from './IntelligenceState';
import type {LoadResult} from './intelligence-api';
import NotificationsPanel from './NotificationsPanel';
import {useOfficerCopy} from './officer-copy';
import TrustTrail from './TrustTrail';

export default function OfficerTools({token, section, selected, workbench, user, list, departments, onSection, onSelect, onExpired, onCaseChanged}: {
  token: string; section: string; selected?: OfficerCase; workbench?: Workbench; user: OfficerUser;
  list?: LoadResult<{cases: OfficerCase[]}>; departments?: Department[];
  onSelect: (record?: OfficerCase) => void; onSection: (section: string) => void; onExpired: () => void; onCaseChanged: () => void;
}) {
  const {t, locale} = useOfficerCopy();
  const cases = list?.data?.cases ?? [];
  const departmentName = (id?: string | null) => serviceLabel(departments?.find(item => item.department_id === id)?.department_name ?? id ?? '—',locale);
  function openCase(id: string, next = 'case-detail') {
    const record = cases.find(item => item.grievance_id === id);
    if (!record) return;
    onSelect(record);
    onSection(next);
  }
  const context = {token, cases, onExpired, onChanged: onCaseChanged, departmentName, onSelectCase: openCase};
  if (section === 'radar') return <RootCauseRadar {...context} grievanceId={selected?.grievance_id}/>;
  if (section === 'sla') return <SlaRescue {...context} user={user}/>;
  if (section === 'incident-evidence') return <IncidentEvidenceCard adminKey={token} cases={cases} grievanceId={selected?.grievance_id}
    onSelectCase={openCase} onExpired={onExpired} onChanged={onCaseChanged} departmentName={departmentName}/>;
  if (section === 'notifications') return <NotificationsPanel token={token} grievanceId={selected?.grievance_id}
    canOpen={id => cases.some(item => item.grievance_id === id)} onSelectCase={openCase} onExpired={onExpired} onChanged={onCaseChanged}/>;
  if (section !== 'memory' && section !== 'trust-trail') return <EmptyState>{t('No operational records are available.')}</EmptyState>;
  return <div className="operational-workspace">
    {!list?.data ? <IntelligenceState result={list} retry={onCaseChanged}/> :
      <Field label={t('Select grievance')}><select value={selected?.grievance_id ?? ''} onChange={event => {
        onSelect(cases.find(item => item.grievance_id === event.target.value));
      }}>
        <option value="">{t(section === 'trust-trail' ? 'All authorized audit records' : 'Select grievance')}</option>
        {cases.map(item => <option key={item.grievance_id} value={item.grievance_id}>
          {item.grievance_id} · {caseCategory(item, locale)}{protectedCase(item) ? ` · ${t('Protected')}` : ''}
        </option>)}
      </select></Field>}
    {section === 'memory' ? <CaseMemory token={token} record={selected} onExpired={onExpired}/> :
      <TrustTrail token={token} selected={selected} workbench={workbench} onExpired={onExpired} openCertificate={() => onSection('policy-certificate')}/>}
  </div>;
}
