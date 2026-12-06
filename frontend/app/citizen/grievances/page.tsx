'use client';

import Link from 'next/link';
import {useCallback, useEffect, useMemo, useState} from 'react';
import CitizenShell from '@/components/citizen/CitizenShell';
import {useCitizenPortalCopy} from '@/components/citizen/portal-copy';
import {useResource} from '@/components/account/use-resource';
import {Alert, Badge, Button, Card, EmptyState, Field, Skeleton} from '@/components/design-system/Primitives';
import {ApiError, request, type Category} from '@/lib/api';
import {categoryName} from '@/lib/category-name';
import {stages, langIndex} from '@/lib/citizen-copy';
import {citizenRead, citizenStatuses, type CitizenCase, type GrievancePage} from '@/lib/citizen-portal';
import type {Account} from '@/lib/account';

const PAGE_SIZE = 10;
const readCategories = (signal: AbortSignal) => request<Category[]>('/api/categories', {signal});

function pendingKey(status: string) {
  if (status === 'DRAFT') return 'Continue draft';
  if (status === 'AWAITING_CITIZEN') return 'Verify Resolution';
  if (status === 'REOPENED' || status === 'PARTIALLY_RESOLVED') return 'Track grievance';
  if (status === 'CLOSED') return 'Track grievance';
  return 'Track grievance';
}

function Grievances({token, user, expire}: {token: string; user: Account; expire: () => void}) {
  const {t, locale, date, number} = useCitizenPortalCopy();
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState('');
  const [retry, setRetry] = useState(0);

  const load = useCallback((signal: AbortSignal) => citizenRead<GrievancePage>(
    token,
    `/api/citizen/grievances?limit=${PAGE_SIZE}&page=${page}${status ? `&status=${encodeURIComponent(status)}` : ''}`,
    signal,
  ), [token, page, status, retry]);
  const categories = useResource(useCallback((signal: AbortSignal) => readCategories(signal), []));
  const result = useResource(load);
  const unauthorized = result?.error instanceof ApiError && result.error.status === 401;
  useEffect(() => {if (unauthorized) expire();}, [unauthorized, expire]);

  const statusLabel = (key: string) => stages[key]?.[langIndex[locale]] ?? key;
  const categoryNameFor = (id: string) => {
    const item = categories?.data?.find(row => row.category_id === id);
    return item ? categoryName(item, locale) : id;
  };

  const cases = result?.data?.cases ?? [];
  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return cases;
    return cases.filter(item => [
      item.grievance_id, item.status, item.category_id, item.broad_location, item.description, categoryNameFor(item.category_id),
    ].filter(Boolean).join(' ').toLowerCase().includes(needle));
  }, [cases, query, categories?.data, locale]);

  function changeStatus(value: string) {
    setStatus(value);
    setPage(1);
  }

  return <>
    <header className="citizen-heading">
      <h1>{t('My Grievances')}</h1>
      <p>{t('Grievances reported from this citizen account. Ownership is enforced by the server.')}</p>
    </header>

    <Card title={t('Search and filters')} id="grievance-filters">
      <div className="citizen-form">
        <Field label={t('Search this page')}>
          <input value={query} onChange={event => setQuery(event.target.value)}
            placeholder={t('Grievance ID, category or location')} maxLength={120}/>
        </Field>
        <p>{t('Search covers the currently loaded page. The backend does not expose server-side grievance search.')}</p>
        <Field label={t('Status')}>
          <select value={status} onChange={event => changeStatus(event.target.value)}>
            <option value="">{t('All statuses')}</option>
            {citizenStatuses.map(value => <option key={value} value={value}>{statusLabel(value)}</option>)}
          </select>
        </Field>
      </div>
    </Card>

    <Card title={t('Grievance history')} id="grievance-history">
      {!result ? <Skeleton label={t('Loading results.')}/> : result.error ?
        <Alert error>{t(result.error instanceof ApiError && result.error.status === 403 ? 'You do not have access to this portal.' : 'The service could not complete the request. Try again.')}
          <Button onClick={() => setRetry(value => value + 1)}>{t('Retry')}</Button></Alert> :
        !filtered.length ? <EmptyState>{cases.length ? t('No records match this search.') : t('No records found.')}</EmptyState> :
        <ul className="citizen-list">
          {filtered.map(item => (
            <li key={item.grievance_id}>
              <strong>{item.grievance_id}</strong>
              <Badge tone={item.status === 'CLOSED' ? 'green' : item.status === 'AWAITING_CITIZEN' || item.status === 'PARTIALLY_RESOLVED' ? 'amber' : 'neutral'}>
                {statusLabel(item.status)}
              </Badge>
              <span>{categoryNameFor(item.category_id)}</span>
              <span>{t('Submitted')} {date(item.confirmed_at || item.created_at)}</span>
              {item.status !== 'DRAFT' && <span>{t('Pending action')}: {t(pendingKey(item.status))}</span>}
              <Link className="v4-button v4-button--secondary"
                href={item.status === 'DRAFT' ? `/citizen?draft=${item.grievance_id}` : `/track?case=${item.grievance_id}`}>
                {t(item.status === 'DRAFT' ? 'Continue draft' : 'Track grievance')}
              </Link>
            </li>
          ))}
        </ul>}
      {result?.data && result.data.pagination.pages > 1 &&
        <div className="citizen-actions">
          <Button disabled={page <= 1} onClick={() => setPage(value => Math.max(1, value - 1))}>{t('Previous')}</Button>
          <span role="status">{t('Page')} {number.format(result.data.pagination.page)} / {number.format(result.data.pagination.pages)}</span>
          <Button disabled={page >= result.data.pagination.pages} onClick={() => setPage(value => value + 1)}>{t('Next')}</Button>
        </div>}
      {result?.data && <p>{t('Total recorded grievances')}: {number.format(result.data.pagination.total)} ({t('Account')} #{number.format(user.user_id)})</p>}
    </Card>
  </>;
}

export default function CitizenGrievancesPage() {
  return <CitizenShell>{member => <Grievances {...member}/>}</CitizenShell>;
}
