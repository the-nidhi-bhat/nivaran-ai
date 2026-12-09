'use client';

import {useCallback, useState} from 'react';
import {Alert, Badge, Button, Card, Field} from '@/components/design-system/Primitives';
import {CaseStatus} from '@/components/officer/CommandQueue';
import {operationalCode, safeOperationalNote} from '@/components/officer/PolicyDecisionCertificate';
import type {IntelligenceReport} from '@/components/officer/intelligence-api';
import type {AuditEvent} from '@/lib/api';
import {auditPath, corrective, disputes, locked, readAuditSet, readCase, reviews, type AuditPage, type AuditSummary, type Queue} from './api';
import {CaseLink, Data, Pager, Records, useAuditData, useAuditLoad, useAuditor} from './shared';
import {useAuditCopy} from './copy';

const limit = 20;
export const describe = (event: string, t: (text: string) => string) => {
  const label = t(event);
  return label === event ? operationalCode(event) : label;
};

export function useAllEvents(id?: string) {
  const {token} = useAuditor();
  const load = useCallback((signal: AbortSignal) => readAuditSet(token, id, signal), [token, id]);
  return useAuditLoad(load);
}

export function AuditorDashboard({summary, onAudit}: {summary: AuditSummary; onAudit: () => void}) {
  const {t, count} = useAuditCopy();
  const events = useAllEvents();
  const overdue = useAuditData<Queue>('/api/officer/queue?overdue=true&limit=1');
  const all = events.result?.data;
  const sum = (predicate: (event: AuditEvent) => boolean) => all?.filter(predicate).length;
  const metrics: [string, number | undefined][] = [
    ['Accessible grievances', summary.case_count], ['Recorded accountability events', summary.audit_event_count],
    ['Recorded policy decisions', sum(event => event.actor === 'POLICY_ENGINE')],
    ['Human review decisions', sum(event => reviews.has(event.action))],
    ['Completion assertions', sum(event => event.action === 'WORK_COMPLETED')],
    ['Dispute and partial response events', sum(event => disputes.has(event.action))],
    ['Corrective action events', sum(event => corrective.has(event.action))],
    ['Overdue grievances', overdue.result?.data?.pagination.total],
    ['Citizen-verified resolutions', undefined], ['Recorded incidents', undefined],
  ];
  return <>
    <div className="admin-metrics">{metrics.map(([label, amount]) => <div className="admin-metric" key={label}>
      <span>{t(label)}</span><strong className={amount === undefined ? 'admin-unknown' : undefined}>{amount === undefined ? t('Unavailable') : count(amount)}</strong>
    </div>)}</div>
    {events.result?.error ? <Alert error>{t('The service could not complete the request. Try again.')} <Button onClick={events.retry}>{t('Retry')}</Button></Alert> : null}
    <div className="admin-grid">
      <Card title={t('Authorized grievance status')} id="audit-status-distribution">
        <ul className="admin-chart">{Object.entries(summary.status_counts).map(([status, value]) => <li key={status}>
          <CaseStatus status={status}/><meter aria-label={t(status)} min={0} max={Math.max(1, summary.case_count)} value={value}/><strong>{count(value)}</strong>
        </li>)}</ul>
        {summary.case_count === 0 && <p>{t('No records found.')}</p>}
      </Card>
      <Card title={t('Accountability checks')} id="audit-checks">
        <p>{t('Integrity and citizen verification are checked per case. Incident inventory is unavailable to auditors.')}</p>
        <Button variant="primary" onClick={onAudit}>{t('Audit Explorer')}</Button>
      </Card>
    </div>
  </>;
}

export function EventTable({events, name, links = true}: {events: AuditEvent[]; name: string; links?: boolean}) {
  const {t, date} = useAuditCopy();
  return <Records name={name} headers={['Timestamp', 'Grievance ID', 'Actor role', 'Recorded event', 'Technical details']}
    rows={events.map(event => ({id: event.event_id, cells: [
      date(event.created_at), links ? <CaseLink id={event.grievance_id}/> : event.grievance_id, t(event.actor), describe(event.action, t),
      <details><summary>{t('Event details')}</summary>
        <dl className="command-facts operation-facts">
          <dt>{t('Decision identifier')}</dt><dd>{event.event_id}</dd>
          <dt>{t('Action')}</dt><dd>{event.action}</dd>
          <dt>{t('Policy code')}</dt><dd>{event.rule_code || '—'}</dd>
          <dt>{t('Reason')}</dt><dd>{event.reason === '[REDACTED_PROTECTED_AUDIT_REASON]' ? t('Withheld') : safeOperationalNote(event.reason ?? '') || '—'}</dd>
        </dl>
      </details>,
    ]}))}/>
}

export function AuditExplorer({human = false}: {human?: boolean}) {
  const {t} = useAuditCopy();
  const [query, setQuery] = useState({id: '', action: ''});
  const [text, setText] = useState('');
  const [oldest, setOldest] = useState(false);
  const [page, setPage] = useState(1);
  const server = useAuditData<AuditPage>(human || text.trim() || oldest ? null : auditPath({...query, page, limit}));
  const {token} = useAuditor();
  const load = useCallback((signal: AbortSignal) => readAuditSet(token, query.id || undefined, signal), [token, query.id]);
  const local = useAuditLoad(human || text.trim() || oldest ? load : null);
  return <Card title={t(human ? 'Recorded human review decisions' : 'Authorized audit events')} id="auditor-audit-events">
    <form method="post" className="admin-filters" onSubmit={event => {
      event.preventDefault();
      const form = new FormData(event.currentTarget);
      setQuery({id: String(form.get('id')).trim(), action: String(form.get('action') ?? '').trim().toUpperCase()});
      setText(String(form.get('text') ?? '').trim());
      setOldest(form.get('sort') === 'oldest');
      setPage(1);
    }}>
      <Field label={t('Grievance ID')}><input name="id" maxLength={32}/></Field>
      {!human && <Field label={t('Exact action code')}><input name="action" maxLength={64}/></Field>}
      <Field label={t('Search event ID, actor or rule')}><input name="text" type="search" maxLength={80}/></Field>
      <Field label={t('Sort')}><select name="sort"><option value="newest">{t('Newest first')}</option>
        <option value="oldest">{t('Oldest first')}</option></select></Field>
      <Button variant="primary" type="submit">{t('Apply filters')}</Button>
    </form>
    <p className="admin-meta">{t(human || text || oldest ? 'Search and sorting apply to the complete authorized result set.' : 'Grievance and exact action filters use server pagination. Policy versions and work orders are shown in the case ledger.')}</p>
    {human || text || oldest ? <Data source={local}>{all => {
      const needle = text.toLowerCase();
      const filtered = all.filter(event =>
        (!human || reviews.has(event.action)) && (!query.action || event.action === query.action) &&
        [event.event_id, event.actor, event.action, event.rule_code ?? ''].some(value => value.toLowerCase().includes(needle)));
      if (oldest) filtered.reverse();
      const current = Math.min(page, Math.max(1, Math.ceil(filtered.length / limit)));
      return <><EventTable name={human ? 'Human Review Decisions' : 'Audit Explorer'} events={filtered.slice((current - 1) * limit, current * limit)}/>
        <Pager pagination={{page: current, limit, total: filtered.length}} onPage={setPage}/></>;
    }}</Data> : <Data source={server}>{data => <>
      <EventTable name="Audit Explorer" events={data.events}/><Pager pagination={data.pagination} onPage={setPage}/>
    </>}</Data>}
  </Card>;
}

export function QueueExplorer({summary}: {summary: AuditSummary}) {
  const {t, date} = useAuditCopy();
  const {token} = useAuditor();
  const [filter, setFilter] = useState({search: '', status: '', category_id: ''});
  const [page, setPage] = useState(1);
  const params = new URLSearchParams({page: String(page), limit: String(limit)});
  if (filter.status) params.set('status', filter.status);
  if (filter.category_id) params.set('category_id', filter.category_id);
  const source = useAuditData<Queue>(filter.search ? null : '/api/officer/queue?' + params);
  const loadCase = useCallback((signal: AbortSignal) => readCase(token, filter.search, signal), [token, filter.search]);
  const match = useAuditLoad(filter.search ? loadCase : null);

  function rows(cases: Queue['cases']) {
    return <Records name="Authorized grievance register" headers={['Grievance ID', 'Category ID', 'Reported locality', 'Department', 'Status', 'SLA deadline']}
      rows={cases.map(row => ({id: row.grievance_id, cells: [<CaseLink id={row.grievance_id}/>, row.category_id,
        locked(row) ? <Badge tone="amber">{t('Withheld')}</Badge> : safeOperationalNote(row.broad_location), row.department_id ?? '—',
        <CaseStatus status={row.status}/>, date(row.due_at)]}))}/>;
  }
  return <Card title={t('Authorized grievance register')} id="auditor-register">
    <form method="post" className="admin-filters" onSubmit={event => {
      event.preventDefault();
      const form = new FormData(event.currentTarget);
      setFilter({search: String(form.get('search')).trim().toUpperCase(), status: String(form.get('status')), category_id: String(form.get('category')).trim()});
      setPage(1);
    }}>
      <Field label={t('Grievance ID')}><input type="search" name="search" pattern="[Nn][Ii][Vv]-[0-9A-Fa-f]{10}" maxLength={14}/></Field>
      <Field label={t('Status')}><select name="status"><option value="">{t('All')}</option>{Object.keys(summary.status_counts)
        .map(status => <option value={status} key={status}>{t(status)}</option>)}</select></Field>
      <Field label={t('Category ID')}><input name="category" maxLength={32}/></Field>
      <Button variant="primary" type="submit">{t('Apply filters')}</Button>
    </form>
    {filter.search ? <Data source={match}>{data => rows(data &&
      (!filter.status || data.row.status === filter.status) && (!filter.category_id || data.row.category_id === filter.category_id) ? [data.row] : [])}</Data> :
      <Data source={source}>{data => <>{rows(data.cases)}<Pager pagination={data.pagination} onPage={setPage}/></>}</Data>}
  </Card>;
}

export function Health() {
  const {t} = useAuditCopy();
  const health = useAuditData<{status: string; database_integrity: string; schema_version: number; regional_authorization_ready: boolean; external_delivery: string}>('/api/admin/health');
  const geography = useAuditData<unknown>('/geography/regions?limit=1');
  const analysis = useAuditData<IntelligenceReport>('/api/officer/insights');
  return <Card title={t('Sanitized health checks')} id="auditor-health">
    <Data source={health}>{value => <Records name="System Health" headers={['Check', 'Result']} rows={[
      {id: 'backend', cells: [t('Backend availability'), t(value.status)]},
      {id: 'db', cells: [t('Database integrity'), t(value.database_integrity)]},
      {id: 'schema', cells: [t('Schema version'), value.schema_version]},
      {id: 'authorization', cells: [t('Regional authorization schema'), t(value.regional_authorization_ready ? 'Ready' : 'Unavailable')]},
      {id: 'geo', cells: [t('Geographic reference service'), t(geography.result?.data ? 'Ready' : geography.result?.error ? 'Unavailable' : 'Loading results…')]},
      {id: 'insights', cells: [t('Analysis mode'), analysis.result?.data?.analysis_mode ?? t('Unavailable')]},
      {id: 'delivery', cells: [t('External delivery'), t(value.external_delivery)]},
    ]}/>}</Data>
    <p>{t('Audit integrity is checked per case. Private retrieval diagnostics are unavailable.')}</p>
  </Card>;
}
