'use client';

import {useCallback, useEffect, useRef, useState} from 'react';
import {Alert, Badge, Button, Card, EmptyState, Field} from '@/components/design-system/Primitives';
import {useResource} from '@/components/account/use-resource';
import {ApiError, type AuditEvent} from '@/lib/api';
import {CaseStatus} from '@/components/officer/CommandQueue';
import type {Dashboard as OperationalSummary} from '@/components/officer/command-api';
import type {IntelligenceReport} from '@/components/officer/intelligence-api';
import {readCaseSet, readWorkOrders, type Catalogue, type Directory, type Grievance, type Health} from './api';
import {Data, Records, useAdmin, useAdminData, useFormat} from './shared';
import {useAdminCopy} from './copy';

export function useCaseSet(query = '') {
  const {token, expire, revision} = useAdmin();
  const [retry, setRetry] = useState(0);
  const load = useCallback((signal: AbortSignal) => readCaseSet(token, query, signal), [token, query, revision, retry]);
  const [previous, setPrevious] = useState<{query: string; data: Grievance[]}>();
  const response = useResource(load, query ? 250 : 0);
  useEffect(() => {if (response?.data) setPrevious({query, data: response.data});}, [query, response?.data]);
  const result = response ?? (previous?.query === query ? {data: previous.data} : undefined);
  const expired = result?.error instanceof ApiError && result.error.status === 401;
  useEffect(() => {if (expired) expire();}, [expired, expire]);
  return {result, retry: () => setRetry(n => n + 1)};
}

export function useRegionalOrders() {
  const {token, expire, revision} = useAdmin();
  const [retry, setRetry] = useState(0);
  const load = useCallback((signal: AbortSignal) => readWorkOrders(token, signal), [token, revision, retry]);
  const result = useResource(load);
  const expired = result?.error instanceof ApiError && result.error.status === 401;
  useEffect(() => {if (expired) expire();}, [expired, expire]);
  return {result, retry: () => setRetry(n => n + 1)};
}

function Metrics({values}: {values: Array<[string, number | undefined]>}) {
  const {t} = useAdminCopy();
  const {count} = useFormat();
  return <div className="admin-metrics">{values.map(([name, value]) => <div className="admin-metric" key={name}>
    <span>{t(name)}</span><strong className={value === undefined ? 'admin-unknown' : undefined}>{count(value)}</strong>
  </div>)}</div>;
}

function Chart({title, id, values}: {title: string; id: string; values: Array<[string, number]>}) {
  const {t} = useAdminCopy();
  const {count} = useFormat();
  const max = Math.max(1, ...values.map(([, value]) => value));
  return <Card title={t(title)} id={id}>
    {values.length ? <ul className="admin-chart">{values.map(([label, value]) => <li key={label}>
      <span>{t(label)}</span><meter aria-label={t(label)} min={0} max={max} value={value}/><strong className={value === undefined ? 'admin-unknown' : undefined}>{count(value)}</strong>
    </li>)}</ul> : <EmptyState>{t('No records found.')}</EmptyState>}
  </Card>;
}

export function Dashboard({onNavigate}: {onNavigate: (section: 'grievances' | 'escalations' | 'incidents' | 'audit') => void}) {
  const {summary} = useAdmin();
  const {t} = useAdminCopy();
  const operational = useAdminData<OperationalSummary>('/api/officer/dashboard');
  const insights = useAdminData<IntelligenceReport>('/api/officer/insights');
  const departments = useAdminData<Directory>('/api/admin/departments');
  const activity = useAdminData<AuditEvent[]>('/api/officer/audit');
  const orders = useRegionalOrders();
  const states = summary.status_counts;
  return <>
    <Metrics values={[
      ['Total grievances', summary.case_count], ['Pending drafts', states.DRAFT ?? 0], ['Assigned grievances', states.ASSIGNED ?? 0],
      ['In progress', states.IN_PROGRESS], ['Overdue grievances', operational.result?.data?.overdue_count],
      ['Human review', states.HUMAN_REVIEW ?? 0], ['Awaiting citizen verification', states.AWAITING_CITIZEN ?? 0],
      ['Closed grievances', states.CLOSED ?? 0], ['Citizen-verified resolutions', undefined],
      ['Disputed grievances', summary.resolution_quality.disputed], ['Active work orders', orders.result?.data?.filter(order => order.state !== 'COMPLETED').length],
      ['Departments in directory', departments.result?.data?.departments.length],
      ['Active direct staff', summary.direct_staff_count], ['Open incidents', summary.open_incident_count],
    ]}/>
    <div className="admin-grid">
      <Card title={t('Priority actions')} id="admin-priorities">
        <div className="admin-nav-actions">
          <Button variant="primary" onClick={() => onNavigate('grievances')}>{t('Review grievances')}</Button>
          <Button onClick={() => onNavigate('escalations')}>{t('Review deadline risks')}</Button>
          <Button onClick={() => onNavigate('incidents')}>{t('Review incidents')}</Button>
        </div>
        <Data source={insights}>{data => <p>{t('Risk alerts returned')} · {data.sla_alerts.length}</p>}</Data>
      </Card>
      <Chart id="admin-status-chart" title="Grievance status" values={Object.entries(states)}/>
    </div>
    <Card title={t('Recent activity')} id="admin-recent">
      <Data source={activity}>{events => <AuditRecords events={events.slice(0, 6)}/>}</Data>
      <Button onClick={() => onNavigate('audit')}>{t('Audit Logs')}</Button>
    </Card>
  </>;
}

function MonthlyTrend({values}: {values: Array<[string, number]>}) {
  const {t} = useAdminCopy();
  const {count} = useFormat();
  const chart = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = chart.current;
    const context = canvas?.getContext('2d');
    if (!canvas || !context || !values.length) return;
    const min = 15;
    const baseline = canvas.height - min;
    const max = Math.max(1, ...values.map(([, value]) => value));
    const x = (index: number) => values.length > 1 ? min + index * (canvas.width - 2 * min) / (values.length - 1) : canvas.width / 2;
    const y = (value: number) => baseline - value * (baseline - min) / max;
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.beginPath();
    context.moveTo(min, baseline);
    context.lineTo(canvas.width - min, baseline);
    context.strokeStyle = '#d1d7df';
    context.lineWidth = 2;
    context.stroke();
    context.beginPath();
    values.forEach(([, value], index) => {
      if (index) context.lineTo(x(index), y(value));
      else context.moveTo(x(index), y(value));
    });
    context.strokeStyle = '#123d65';
    context.lineWidth = 4;
    context.stroke();
    context.fillStyle = '#082b4c';
    values.forEach(([, value], index) => {
      context.beginPath();
      context.arc(x(index), y(value), 5, 0, 2 * Math.PI);
      context.fill();
    });
  }, [values]);
  return <Card title={t('Submissions by month (UTC)')} id="analytics-volume">
    {values.length ? <>
      <canvas className="admin-trend" ref={chart} width={640} height={150} aria-hidden="true"/>
      <ul className="admin-records">{values.map(([month, value]) => <li key={month}>{month} · {count(value)}</li>)}</ul>
    </> : <EmptyState>{t('No records found.')}</EmptyState>}
  </Card>;
}

function distribution(rows: Grievance[], key: (row: Grievance) => string) {
  const values = new Map<string, number>();
  for (const row of rows) {
    const group = key(row);
    values.set(group, (values.get(group) ?? 0) + 1);
  }
  return [...values];
}

export function Analytics() {
  const {summary} = useAdmin();
  const {t} = useAdminCopy();
  const source = useCaseSet();
  const catalogue = useAdminData<Catalogue>('/api/admin/categories');
  const departments = useAdminData<Directory>('/api/admin/departments');
  const operational = useAdminData<OperationalSummary>('/api/officer/dashboard');
  const categories = new Map(catalogue.result?.data?.category_master.map(item => [item.category_id, item.category]));
  const names = new Map(departments.result?.data?.departments.map(item => [item.department_id, item.department_name]));
  return <>
    <Metrics values={[
      ['Total grievances', summary.case_count], ['Overdue grievances', operational.result?.data?.overdue_count],
      ['Disputed grievances', summary.resolution_quality.disputed], ['Partially resolved', summary.resolution_quality.partial],
      ['Open incidents', summary.open_incident_count],
    ]}/>
    <Data source={source}>{rows => <div className="admin-grid">
      <Chart id="analytics-status" title="Grievance status" values={Object.entries(summary.status_counts)}/>
      <Chart id="analytics-categories" title="Category distribution" values={distribution(rows, row => row.category_id).map(([id, value]) => [`${id} · ${categories.get(id) ?? id}`, value])}/>
      <Chart id="analytics-departments" title="Open grievances by department" values={distribution(rows.filter(row => !['CLOSED', 'DRAFT'].includes(row.status)), row => row.department_id ?? '').map(([id, value]) => [id ? `${id} · ${names.get(id) ?? id}` : t('Unassigned'), value])}/>
      <MonthlyTrend values={distribution(rows.filter(row => Number.isFinite(Date.parse(row.created_at))), row => new Date(row.created_at).toISOString().slice(0, 7)).sort(([a], [b]) => a.localeCompare(b))}/>
    </div>}</Data>
    <Alert>{t('Historical SLA compliance, verified resolution and corrective-work totals, and incident trends are unavailable.')}</Alert>
  </>;
}

function AuditRecords({events}: {events: AuditEvent[]}) {
  const {openCase} = useAdmin();
  const {date} = useFormat();
  const {t} = useAdminCopy();
  return <Records title="Audit Logs" headers={['Timestamp', 'Recorded event', 'Actor', 'Policy reference', 'Grievance ID']} rows={events.map(event => ({
    id: event.event_id, cells: [date(event.created_at), t(event.action), t(event.actor.startsWith('USER:') ? 'Staff account' : event.actor),
      event.rule_code ?? '—', <Button onClick={() => openCase(event.grievance_id)}>{event.grievance_id}</Button>],
  }))}/>;
}

export function AuditLog() {
  const source = useAdminData<AuditEvent[]>('/api/officer/audit');
  const {t} = useAdminCopy();
  const [filter, setFilter] = useState('');
  return <Card title={t('Recorded case events')} id="regional-audit">
    <p>{t('The server returns up to 200 authorized case events. Open a case for its recorded decision ledger.')}</p>
    <Field label={t('Search events')}><input value={filter} maxLength={80} onChange={event => setFilter(event.target.value)}/></Field>
    <Data source={source}>{events => <AuditRecords events={events.filter(event =>
      [event.action, event.grievance_id, event.rule_code ?? ''].some(field => field.toLowerCase().includes(filter.trim().toLowerCase())))}/>}</Data>
  </Card>;
}

export function SystemHealth() {
  const source = useAdminData<Health>('/api/admin/health');
  const geography = useAdminData<unknown>('/geography/regions?limit=1');
  const {t} = useAdminCopy();
  return <Card title={t('Sanitized health checks')} id="admin-health">
    <Data source={source}>{data => <Records title="System Health" headers={['Check', 'Result']} rows={[
      {id: 'db', cells: [t('Database integrity'), <Badge tone={data.database_integrity === 'ok' ? 'green' : 'red'}>{t(data.database_integrity)}</Badge>]},
      {id: 'schema', cells: [t('Schema version'), data.schema_version]},
      {id: 'auth', cells: [t('Regional authorization schema'), t(data.regional_authorization_ready ? 'Ready' : 'Unavailable')]},
      {id: 'categories', cells: [t('Categories'), data.category_count]},
      {id: 'delivery', cells: [t('External delivery'), t(data.external_delivery)]},
      {id: 'geo', cells: [t('Geographic reference service'), geography.result?.data ? t('Ready') : geography.result?.error ? t('Unavailable') : t('Loading results…')]},
    ]}/>}</Data>
  </Card>;
}
