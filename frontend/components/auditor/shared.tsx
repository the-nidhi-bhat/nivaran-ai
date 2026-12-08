'use client';

import {createContext, useCallback, useContext, useEffect, useState, type ReactNode} from 'react';
import {Alert, Button, EmptyState, Skeleton, Table} from '@/components/design-system/Primitives';
import {useResource} from '@/components/account/use-resource';
import {ApiError} from '@/lib/api';
import {read, type Pagination} from './api';
import {useAuditCopy} from './copy';

export const AuditorContext = createContext<{token: string; expire: () => void; open: (id: string) => void} | null>(null);
export const useAuditor = () => useContext(AuditorContext)!;

export function useAuditLoad<T>(load: ((signal: AbortSignal) => Promise<T>) | null) {
  const {expire} = useAuditor();
  const [attempt, setAttempt] = useState(0);
  const task = useCallback((signal: AbortSignal) => load!(signal), [load, attempt]);
  const result = useResource(load ? task : null);
  const unauthorized = result?.error instanceof ApiError && result.error.status === 401;
  useEffect(() => {if (unauthorized) expire();}, [unauthorized, expire]);
  return {result, retry: () => setAttempt(n => n + 1)};
}

export function useAuditData<T>(path: string | null) {
  const {token} = useAuditor();
  const load = useCallback((signal: AbortSignal) => read<T>(token, path!, signal), [token, path]);
  return useAuditLoad(path ? load : null);
}

export function Data<T>({source, children}: {source: ReturnType<typeof useAuditLoad<T>>; children: (value: T) => ReactNode}) {
  const {t} = useAuditCopy();
  if (!source.result) return <Skeleton label={t('Loading results…')}/>;
  if (source.result.data === undefined) {
    const status = source.result.error instanceof ApiError ? source.result.error.status : undefined;
    return <Alert error>{t(status === 403 || status === 404 ? 'The record is unavailable.' : 'The service could not complete the request. Try again.')} <Button onClick={source.retry}>{t('Retry')}</Button></Alert>;
  }
  return children(source.result.data);
}

export function Records({name, headers, rows}: {name: string; headers: string[]; rows: {id: string; cells: ReactNode[]}[]}) {
  const {t} = useAuditCopy();
  return rows.length ? <Table label={t(name)}>
    <thead><tr>{headers.map(label => <th scope="col" key={label}>{t(label)}</th>)}</tr></thead>
    <tbody>{rows.map(({id, cells}) => <tr key={id}>{cells.map((cell, i) => <td key={headers[i]}>{cell}</td>)}</tr>)}</tbody>
  </Table> : <EmptyState>{t('No records found.')}</EmptyState>;
}

export function CaseLink({id}: {id: string}) {
  const {open} = useAuditor();
  return <Button onClick={() => open(id)}>{id}</Button>;
}

export function Pager({pagination, onPage}: {pagination: Pagination; onPage: (page: number) => void}) {
  const {t, count} = useAuditCopy();
  const {total, page, limit} = pagination;
  return <div className="admin-actions">
    <Button disabled={page <= 1} onClick={() => onPage(page - 1)}>{t('Previous')}</Button>
    <span role="status">{t('Page')} {count(page)} / {count(Math.max(1, Math.ceil(total / limit)))} · {count(total)} {t('records')}</span>
    <Button disabled={page * limit >= total} onClick={() => onPage(page + 1)}>{t('Next')}</Button>
  </div>;
}
