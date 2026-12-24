'use client';

import {useCallback, useEffect, useState} from 'react';
import {ArrowDownUp, ChevronLeft, ChevronRight, Filter, Search, ShieldAlert} from 'lucide-react';
import {Alert, Badge, Button, Card, EmptyState, Field, Skeleton, Table} from '@/components/design-system/Primitives';
import categories from '@/data/categories.json';
import {categoryName} from '@/lib/category-name';
import type {OfficerCase, SlaAlert} from '@/lib/api';
import {allQueuePages, queuePage, statuses} from './command-api';
import {useOfficerCopy} from './officer-copy';
import {useCommandData} from './use-command-data';

const pageSize = 10;
export const queueViews = ['All grievances', 'Assigned to Me', 'Pending Actions', 'SLA Alerts', 'Disputed'] as const;
export type QueueView = typeof queueViews[number] | 'Disputes and corrective actions';
const statusNames: Record<string, string> = {
  DRAFT: 'Draft',
  HUMAN_REVIEW: 'Human review',
  ASSIGNED: 'Assigned',
  AWAITING_CITIZEN: 'Awaiting citizen',
  PARTIALLY_RESOLVED: 'Partially resolved',
  REOPENED: 'Reopened',
  CLOSED: 'Closed',
};
const tones = {ASSIGNED: 'blue', AWAITING_CITIZEN: 'blue', HUMAN_REVIEW: 'amber', PARTIALLY_RESOLVED: 'amber', REOPENED: 'red', CLOSED: 'green'} as const;
export const protectedCase = (item: OfficerCase) => Boolean(item.sensitive || item.identity_hiding || item.protected_disclosure_review);
export const caseCategory = (item: OfficerCase, locale: ReturnType<typeof useOfficerCopy>['locale']) => {
  const category = categories.find(entry => entry.category_id === item.category_id);
  return category ? categoryName(category, locale) : item.category_id;
};
export function CaseStatus({status}: {status: string}) {
  const {t} = useOfficerCopy();
  return <Badge tone={tones[status as keyof typeof tones]}>{t(statusNames[status] ?? status)}</Badge>;
}
export function caseDate(value: string | null | undefined, locale: string, withTime = false) {
  if (!value) return '—';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return '—';
  return new Intl.DateTimeFormat(locale, {dateStyle: 'medium', timeZone: 'Asia/Kolkata', ...(withTime ? {timeStyle: 'short'} : {})}).format(parsed);
}

export default function CommandQueue({token, userId, view, status, alerts, onView, onStatus, onSelect, onOpen, onExpired, selectedId, compact}: {
  token: string; userId: number; view: QueueView; status: string; alerts?: readonly SlaAlert[];
  onView: (view: QueueView) => void; onStatus: (status: string) => void; onSelect: (record: OfficerCase) => void; onOpen: (record: OfficerCase) => void;
  onExpired: () => void; selectedId?: string; compact?: boolean;
}) {
  const {locale, t} = useOfficerCopy();
  const limit = compact ? 5 : pageSize;
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [input, setInput] = useState('');
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [sort, setSort] = useState('newest');
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  useEffect(() => setPage(1), [status, view]);

  const load = useCallback(async (signal: AbortSignal) => {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (status) params.set('status', status);
    if (category) params.set('category_id', category);
    if (view === 'All grievances' && sort === 'newest') {
      const data = await queuePage(token, params, page, limit, signal);
      return {cases: data.cases, total: data.pagination.total};
    }
    const data = await allQueuePages(token, params, signal);
    const assigned = new Set(data.work_orders.filter(order => order.is_assigned_to_me && order.state !== 'COMPLETED').map(order => order.grievance_id));
    const alertIds = new Set(alerts?.map(alert => alert.grievance_id));
    const cases = data.cases.filter(item => {
      switch (view) {
        case 'Assigned to Me': return assigned.has(item.grievance_id);
        case 'Pending Actions': return ['ASSIGNED', 'HUMAN_REVIEW', 'PARTIALLY_RESOLVED', 'REOPENED'].includes(item.status);
        case 'SLA Alerts': return alertIds.has(item.grievance_id);
        case 'Disputed': return item.status === 'REOPENED';
        case 'Disputes and corrective actions': return ['REOPENED', 'PARTIALLY_RESOLVED'].includes(item.status);
        default: return true;
      }
    });
    if (sort === 'oldest') cases.sort((a, b) => a.created_at.localeCompare(b.created_at));
    if (sort === 'deadline') cases.sort((a, b) => (a.due_at ?? '\uffff').localeCompare(b.due_at ?? '\uffff'));
    return {cases: cases.slice((page - 1) * limit, page * limit), total: cases.length};
  }, [token, userId, view, status, category, search, sort, page, limit, alerts, retry]);
  const result = useCommandData(view === 'SLA Alerts' && !alerts ? null : load, onExpired);
  const lastPage = Math.max(1, Math.ceil((result?.data?.total ?? 0) / limit));
  useEffect(() => {
    if (result?.data && page > lastPage) setPage(lastPage);
  }, [page, lastPage, result]);

  const options = view === 'Disputes and corrective actions' ? [...queueViews, view] : queueViews;
  const title = t(compact ? 'My Grievances' : 'Grievance Queue');
  const pages = [...new Set([1, page - 1, page, page + 1, lastPage])].filter(value => value >= 1 && value <= lastPage).sort((a, b) => a - b);
  const number = new Intl.NumberFormat(locale);
  const columns = ['Grievance ID', 'Category', 'Incident locality', 'Submitted', 'Status', 'SLA deadline', 'Action'];

  return <Card id="command-queue-heading">
    <form method="post" className="command-queue-form" onSubmit={event => {event.preventDefault(); setPage(1); setSearch(input.trim());}}>
      <div className="command-queue-toolbar">
        <h2 id="command-queue-heading">{title}</h2>
        <div className="command-search">
          <input aria-label={t('Search grievances')} placeholder={t('Search by grievance ID or keyword')} type="search" maxLength={120} value={input}
            onChange={event => {
              setInput(event.target.value);
              if (!event.target.value) {setSearch(''); setPage(1);}
            }}/>
          <Button type="submit" aria-label={t('Search')}><Search size={17} aria-hidden="true"/></Button>
        </div>
        <Button aria-label={t('Filters')} aria-controls="command-queue-filters" aria-expanded={filtersOpen} onClick={() => setFiltersOpen(!filtersOpen)}>
          <Filter size={16} aria-hidden="true"/>
        </Button>
      </div>
      <div className="command-filters" id="command-queue-filters" hidden={!filtersOpen}>
        <Field label={t('Category')}><select value={category} onChange={event => {setCategory(event.target.value); setPage(1);}}>
          <option value="">{t('All categories')}</option>
          {categories.map(item => <option key={item.category_id} value={item.category_id}>{categoryName(item, locale)}</option>)}
        </select></Field>
        <Field label={t('Status')}><select value={status} onChange={event => {onStatus(event.target.value); setPage(1);}}>
          <option value="">{t('All statuses')}</option>
          {statuses.map(value => <option key={value} value={value}>{t(statusNames[value])}</option>)}
        </select></Field>
        <Field label={t('Sort by')}><select value={sort} onChange={event => {setSort(event.target.value); setPage(1);}}>
          <option value="newest">{t('Newest submitted')}</option><option value="oldest">{t('Oldest submitted')}</option><option value="deadline">{t('Earliest SLA deadline')}</option>
        </select></Field>
      </div>
    </form>
    <div className="command-tabs" role="group" aria-label={t('Queue views')}>
      {options.map(label => <button type="button" key={label} aria-pressed={view === label}
        onClick={() => {setPage(1); onView(label);}}>{t(label)}</button>)}
    </div>
    {view === 'SLA Alerts' && !alerts
      ? <Alert>{t('SLA alerts are unavailable. Refresh the workspace to try again.')}</Alert>
      : !result ? <Skeleton label={t('Loading grievances…')}/> : result.error
      ? <Alert error>{t('Grievances could not be loaded.')}<Button onClick={() => setRetry(value => value + 1)}>{t('Retry')}</Button></Alert>
      : !result.data?.cases.length ? <EmptyState>{t('No grievances match these filters.')}</EmptyState>
      : <div className="command-queue-results">
        <Table label={title}>
          <thead role="rowgroup"><tr role="row">{columns.map(label => {
            const sortable = label === 'Submitted' || label === 'SLA deadline';
            const direction = label === 'SLA deadline' && sort === 'deadline' ? 'ascending'
              : label === 'Submitted' && sort !== 'deadline' ? (sort === 'newest' ? 'descending' : 'ascending') : undefined;
            return <th key={label} scope="col" role="columnheader" aria-sort={direction}>{sortable
              ? <button className="command-sort" type="button" onClick={() => {
                setSort(label === 'SLA deadline' ? (sort === 'deadline' ? 'newest' : 'deadline') : sort === 'newest' ? 'oldest' : 'newest');
                setPage(1);
              }}>{t(label)}<ArrowDownUp size={12} aria-hidden="true"/></button>
              : t(label)}</th>;
          })}</tr></thead>
          <tbody role="rowgroup">{result.data.cases.map(item => {
            const risk = alerts?.find(alert => alert.grievance_id === item.grievance_id);
            return <tr role="row" key={item.grievance_id} data-selected={item.grievance_id === selectedId}>
              <td role="cell" className="command-case-id"><button type="button" onClick={() => onOpen(item)}>{item.grievance_id}</button>
                {protectedCase(item) && <Badge tone="amber"><ShieldAlert size={13} aria-hidden="true"/>{t('Protected')}</Badge>}</td>
              <td role="cell" className="command-case-category">{caseCategory(item, locale)}</td>
              <td role="cell" className="command-case-location">{protectedCase(item) ? t('Withheld') : item.broad_location || '—'}</td>
              <td role="cell" className="command-case-submitted"><span className="command-mobile-label">{t('Submitted')} </span>{caseDate(item.created_at, locale)}</td>
              <td role="cell" className="command-case-status"><CaseStatus status={item.status}/></td>
              <td role="cell" className={`command-case-deadline${risk ? ' command-risk' : ''}`}>
                <span className="command-mobile-label">{t('SLA deadline')} </span>{caseDate(item.due_at, locale)}
                {risk && <span className="command-sla-label">{t(risk.severity === 'OVERDUE' ? 'Overdue' : 'SLA at Risk')}</span>}
              </td>
              <td role="cell" className="command-case-action"><Button aria-label={`${t('View case')} ${item.grievance_id}`} onClick={() => onSelect(item)}>{t('View')}</Button></td>
            </tr>;
          })}</tbody>
        </Table>
        <div className="command-pagination">
          <span role="status">{t('Showing')} {number.format((page - 1) * limit + 1)}–{number.format(Math.min(page * limit, result.data.total))} {t('of')} {number.format(result.data.total)} {t('grievances')}</span>
          {lastPage > 1 && <div aria-label={t('Pagination')}>
            <Button aria-label={t('Previous')} disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft size={16} aria-hidden="true"/></Button>
            {pages.map((value, index) => <span key={value}>{index > 0 && value - pages[index - 1] > 1 && <span aria-hidden="true">…</span>}
              <Button aria-current={value === page ? 'page' : undefined} aria-label={`${t('Page')} ${number.format(value)}`} onClick={() => setPage(value)}>{number.format(value)}</Button></span>)}
            <Button aria-label={t('Next')} disabled={page >= lastPage} onClick={() => setPage(page + 1)}><ChevronRight size={16} aria-hidden="true"/></Button>
          </div>}
        </div>
      </div>}
  </Card>;
}
