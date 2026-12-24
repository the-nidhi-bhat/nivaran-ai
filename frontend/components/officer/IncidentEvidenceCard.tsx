'use client';

import {useCallback, useState} from 'react';
import {Alert, Badge, Button, Card, EmptyState, Field} from '@/components/design-system/Primitives';
import {addIncidentMember, createIncidentGroup, splitIncidentMember, type OfficerCase} from '@/lib/api';
import {caseCategory, caseDate, CaseStatus, protectedCase} from './CommandQueue';
import {officerPost, officerRequest} from './command-api';
import {IntelligenceState, useIntelligenceAction} from './IntelligenceState';
import type {IncidentRecord, RadarCandidate} from './intelligence-api';
import {useOfficerCopy} from './officer-copy';
import {safeOperationalNote} from './PolicyDecisionCertificate';
import {useCommandData} from './use-command-data';

/** Read-only presentation for an authorized incident response or a review candidate. */
export function IncidentEvidenceSummary({record, candidate, cases = [], departmentName, onSelectCase, controls}: {
  record?: IncidentRecord; candidate?: RadarCandidate; cases?: OfficerCase[];
  departmentName?: (id?: string | null) => string; onSelectCase?: (id: string) => void;
  controls?: (id: string) => React.ReactNode;
}) {
  const {t, locale} = useOfficerCopy();
  const id = candidate?.candidate_id ?? record?.incident_id;
  const members = candidate?.grievance_ids ?? record?.members.map(item => item.grievance_id) ?? [];
  if (!id) return null;
  const safeMembers = record?.members.filter(item => !item.sensitive && !item.identity_hiding) ?? [];
  const authorized = cases.filter(item => members.includes(item.grievance_id) && !protectedCase(item));
  const locations = [...new Set([...safeMembers.map(item => item.broad_location), ...authorized.map(item => item.broad_location)].filter(Boolean))];
  const departments = [...new Set(authorized.flatMap(item => item.department_id ? [item.department_id] : []))];
  const dates = authorized.map(item => item.created_at).sort();
  const number = new Intl.NumberFormat(locale, {maximumFractionDigits: 4});
  const hasRestrictedMember = record?.members.some(item => item.sensitive || item.identity_hiding);
  return <Card title={id} id={`incident-${id}`}>
    <div className="operation-flags">
      <Badge tone={candidate ? 'amber' : 'blue'}>{t(candidate ? 'Suggested group · human review required' : 'Recorded incident')}</Badge>
      <Badge>{t(candidate?.status ?? record?.status ?? '')}</Badge><span>{number.format(candidate?.count ?? members.length)} {t('cases')}</span>
    </div>
    <dl className="command-facts operation-facts">
      {candidate && <><dt>{t('Category')}</dt><dd>{candidate.category_id}</dd></>}
      {locations.length > 0 && <><dt>{t('Incident locality')}</dt><dd>{locations.join(' · ')}</dd></>}
      {departments.length > 0 && <><dt>{t('Department')}</dt><dd>{departments.map(item => departmentName?.(item) ?? item).join(' · ')}</dd></>}
      {dates.length > 0 && <><dt>{t('Member submission period')}</dt><dd>{caseDate(dates[0], locale, true)} – {caseDate(dates.at(-1), locale, true)}</dd></>}
      {record && <><dt>{t('Created')}</dt><dd>{caseDate(record.created_at, locale, true)}</dd></>}
      {candidate && <>
        <dt>{t('Semantic cosine')}</dt><dd>{number.format(candidate.evidence.semantic_mean_cosine)}</dd>
        <dt>{t('Candidate ranking score')}</dt><dd>{number.format(candidate.evidence.candidate_score)}</dd>
        <dt>{t('Supporting comparisons')}</dt><dd>{number.format(candidate.evidence.semantic_pair_count)} · {candidate.evidence.semantic_thresholds.map(score => number.format(score)).join(', ')}</dd>
        <dt>{t('Time span (hours)')}</dt><dd>{number.format(candidate.evidence.temporal_span_hours)} / {number.format(candidate.evidence.temporal_window_hours)}</dd>
        <dt>{t('Geographic evidence')}</dt><dd>{candidate.evidence.geographic_matches.map(t).join(' · ')}</dd>
        <dt>{t('Urgency')}</dt><dd>{candidate.severity}{candidate.urgency_reasons.length ? ` · ${candidate.urgency_reasons.map(t).join(', ')}` : ''}</dd>
      </>}
    </dl>
    <p>{hasRestrictedMember ? t('Withheld') : safeOperationalNote(candidate?.reason ?? record?.rationale ?? '')}</p>
    {candidate && <p>{candidate.signals.map(t).join(' · ')}</p>}
    <h3>{t('Incident members')}</h3>
    {!members.length ? <EmptyState>{t('No grievances linked to this incident.')}</EmptyState> :
      <ul className="operation-records">{members.map(gid => {
        const item = record?.members.find(member => member.grievance_id === gid);
        const known = authorized.find(member => member.grievance_id === gid);
        return <li key={gid}>
          <div className="operation-flags">
            {onSelectCase && known ? <Button onClick={() => onSelectCase(gid)}>{gid}</Button> : <strong>{gid}</strong>}
            {(item?.status || known?.status) && <CaseStatus status={item?.status ?? known!.status}/>}
            {known && <span>{caseCategory(known, locale)}</span>}
            {controls?.(gid)}
          </div>
          {item && !item.sensitive && !item.identity_hiding && item.description_redacted && <p>{item.description_redacted}</p>}
        </li>;
      })}</ul>}
  </Card>;
}

export default function IncidentEvidenceCard({adminKey, grievanceId, cases = [], onSelectCase, initialIncident, onExpired, onChanged, departmentName}: {
  adminKey: string; grievanceId?: string | null; cases?: OfficerCase[]; onSelectCase?: (id: string) => void;
  initialIncident?: string; onExpired?: () => void; onChanged?: () => void; departmentName?: (id?: string | null) => string;
}) {
  const {t, locale} = useOfficerCopy();
  const [lookup, setLookup] = useState(initialIncident ?? '');
  const [id, setId] = useState(initialIncident ?? '');
  const [rationale, setRationale] = useState('');
  const [newId, setNewId] = useState('');
  const [member, setMember] = useState('');
  const [status, setStatus] = useState('DISMISSED');
  const [reason, setReason] = useState('');
  const [revision, setRevision] = useState(0);
  const {busy, feedback, run} = useIntelligenceAction(onExpired);
  const load = useCallback((signal: AbortSignal) =>
    officerRequest<IncidentRecord>(`/api/incident-groups/${encodeURIComponent(id)}`, adminKey, signal), [id, adminKey, revision]);
  const result = useCommandData(id ? load : null, onExpired);
  const record = result?.data;
  const candidates = cases.filter(item => !protectedCase(item) && item.status !== 'DRAFT' &&
    !record?.members.some(existing => existing.grievance_id === item.grievance_id));
  const memberId = candidates.some(item => item.grievance_id === member) ? member :
    candidates.some(item => item.grievance_id === grievanceId) ? grievanceId ?? '' : '';
  const refresh = () => {setRevision(value => value + 1); onChanged?.();};
  const open = (value: string) => {setId(value); setLookup(value); setRevision(count => count + 1);};
  const editable = record?.status === 'OPEN' && !record.members.some(item => item.sensitive || item.identity_hiding);
  const canResolve = Boolean(record?.members.length && record.members.every(item => item.status === 'CLOSED'));
  return <div id="incident-evidence" className="operational-workspace">
    <Card title={t('Incident Evidence Card')} id="incident-evidence-heading">
      <form method="post" className="operation-form" onSubmit={event => {event.preventDefault(); if (lookup.trim()) open(lookup.trim());}}>
        <Field label={t('Incident ID')}><input value={lookup} maxLength={64} onChange={event => setLookup(event.target.value)} required/></Field>
        <Button type="submit" disabled={busy || !lookup.trim()}>{t('Open incident')}</Button>
      </form>
      <details>
        <summary>{t('Create incident')}</summary>
        <form method="post" className="operation-form" onSubmit={event => {
          event.preventDefault();
          if (!rationale.trim()) return;
          const incidentId = newId.trim() || `INC-${crypto.randomUUID()}`;
          setNewId(incidentId);
          void run(() => createIncidentGroup(incidentId, rationale.trim(), adminKey), saved => {
            open(saved.incident_id); setRationale(''); setNewId(''); onChanged?.();
          });
        }}>
          <Field label={t('New incident ID')}><input maxLength={64} value={newId} onChange={event => setNewId(event.target.value)}/></Field>
          <Field label={t('Grouping rationale')}><textarea value={rationale} maxLength={1000} onChange={event => setRationale(event.target.value)} required/></Field>
          <Button type="submit" disabled={busy || !rationale.trim()}>{t('Create incident')}</Button>
        </form>
      </details>
      {feedback && <Alert error={feedback.error}>{t(feedback.label)}</Alert>}
    </Card>
    {id && !record && <IntelligenceState result={result} retry={() => open(id)}/>}
    {record && <>
      <IncidentEvidenceSummary record={record} cases={cases} departmentName={departmentName} onSelectCase={onSelectCase}
        controls={editable ? gid => <Button disabled={busy}
          aria-label={`${t('Split member')} · ${gid}`} onClick={() => void run(() => splitIncidentMember(id, gid, adminKey), refresh)}>
          {t('Split member')}
        </Button> : undefined}/>
      {editable && <Card title={t('Incident coordination')} id="incident-actions">
        <form method="post" className="operation-form" onSubmit={event => {
          event.preventDefault();
          if (memberId) void run(() => addIncidentMember(id, memberId, adminKey), () => {setMember(''); refresh();});
        }}>
          <Field label={t('Select grievance')}><select value={memberId} onChange={event => setMember(event.target.value)} required>
            <option value="">{t('Select grievance')}</option>
            {candidates.map(item => <option key={item.grievance_id} value={item.grievance_id}>{item.grievance_id} · {caseCategory(item, locale)}</option>)}
          </select></Field>
          <Button type="submit" disabled={busy || !memberId}>{t('Link grievance')}</Button>
        </form>
        <form method="post" className="operation-form" onSubmit={event => {
          event.preventDefault();
          if (reason.trim().length < 10 || (status === 'RESOLVED' && !canResolve)) return;
          void run(() => officerPost(`/api/incident-groups/${encodeURIComponent(id)}/status`, adminKey, {
            status, reason: reason.trim(),
          }), () => {setReason(''); refresh();});
        }}>
          <Field label={t('Incident status')}><select value={status} onChange={event => setStatus(event.target.value)}>
            <option value="DISMISSED">{t('Dismiss incident')}</option>
            <option value="RESOLVED" disabled={!canResolve}>{t('Resolve incident coordination')}</option>
          </select></Field>
          <Field label={t('Reason')}><textarea value={reason} minLength={10} maxLength={500} required onChange={event => setReason(event.target.value)}/></Field>
          <Button type="submit" disabled={busy || reason.trim().length < 10 || (status === 'RESOLVED' && !canResolve)}>{t('Update incident status')}</Button>
        </form>
        {!canResolve && <p>{t('All member grievances must already be closed before incident coordination can be resolved.')}</p>}
      </Card>}
    </>}
  </div>;
}
