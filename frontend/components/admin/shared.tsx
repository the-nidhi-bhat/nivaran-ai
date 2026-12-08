'use client';

import {createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode} from 'react';
import {Alert, Button, EmptyState, Field, Skeleton, Table} from '@/components/design-system/Primitives';
import {useAccountCopy} from '@/components/account/copy';
import {useResource} from '@/components/account/use-resource';
import {ApiError} from '@/lib/api';
import type {Account} from '@/lib/account';
import {adminGet, adminWrite, type RegionalSummary} from './api';
import {useAdminCopy} from './copy';

export type AdminState = {
  token: string; user: Account; expire: () => void; refresh: () => void; revision: number;
  summary: RegionalSummary; openCase: (id: string) => void;
};
export const AdminContext = createContext<AdminState | null>(null);
export function useAdmin() {
  return useContext(AdminContext)!;
}

export function useAdminData<T>(path: string | null) {
  const {token, expire, revision} = useAdmin();
  const [retry, setRetry] = useState(0);
  const autoRetry = useRef(0);
  useEffect(() => {autoRetry.current = 0;}, [token, path, revision]);
  const load = useCallback((signal: AbortSignal) => adminGet<T>(token, path!, signal), [token, path, revision, retry]);
  const [previous, setPrevious] = useState<{path: string; data: T}>();
  const response = useResource(path ? load : null);
  useEffect(() => {if (path && response?.data) setPrevious({path, data: response.data});}, [path, response?.data]);
  const result = response ?? (previous && previous.path === path ? {data: previous.data} : undefined);
  useEffect(() => {
    if (!result?.error) return;
    const status = result.error instanceof ApiError ? result.error.status : 0;
    if (status !== 0 && status !== 429 && status !== 503) return;
    if (autoRetry.current >= 2) return;
    autoRetry.current += 1;
    const timer = window.setTimeout(() => setRetry(value => value + 1), 300);
    return () => window.clearTimeout(timer);
  }, [result?.error, path]);
  const expired = result?.error instanceof ApiError && result.error.status === 401;
  useEffect(() => {if (expired) expire();}, [expired, expire]);
  return {result, retry: () => setRetry(n => n + 1)};
}

export function useAdminWrite() {
  const {token, expire} = useAdmin();
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{error: boolean; text: string}>();
  const pending = useRef(false);
  async function write(path: string, method: 'POST' | 'PATCH' | 'DELETE', body: object | undefined, onSaved: () => void) {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setFeedback(undefined);
    try {
      await adminWrite(token, path, method, body);
      setFeedback({error: false, text: 'Change recorded.'});
      onSaved();
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) expire();
      const status = error instanceof ApiError ? error.status : 0;
      setFeedback({error: true, text: ({
        403: 'This action exceeds your authorization.', 404: 'The record is unavailable.',
        409: 'The current record state does not allow this action.',
        422: 'Check the entered fields and try again.', 503: 'A required service is unavailable.',
      } as Record<number, string>)[status] ?? 'The service could not complete the request. Try again.'});
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }
  return {busy, feedback, write};
}

export function Data<T>({source, children}: {source: ReturnType<typeof useAdminData<T>>; children: (data: T) => ReactNode}) {
  const {t} = useAdminCopy();
  if (!source.result) return <Skeleton label={t('Loading results…')}/>;
  if (source.result.data === undefined) return <Alert error>{t('The service could not complete the request. Try again.')} <Button onClick={source.retry}>{t('Retry')}</Button></Alert>;
  return children(source.result.data);
}

export function Feedback({value}: {value?: {error: boolean; text: string}}) {
  const {t} = useAdminCopy();
  return value ? <Alert error={value.error}>{t(value.text)}</Alert> : null;
}

export function Reason({max = 500}: {max?: number}) {
  const {t} = useAdminCopy();
  return <Field label={t('Reason')}><textarea name="reason" required minLength={10} maxLength={max}/></Field>;
}

export function Records({title, headers, rows}: {title: string; headers: string[]; rows: {id: string | number; cells: ReactNode[]}[]}) {
  const {t} = useAdminCopy();
  if (!rows.length) return <EmptyState>{t('No records found.')}</EmptyState>;
  return <Table label={t(title)}><thead><tr>{headers.map(header => <th scope="col" key={header}>{t(header)}</th>)}</tr></thead>
    <tbody>{rows.map(row => <tr key={row.id}>{row.cells.map((cell, index) => <td key={headers[index]}>{cell}</td>)}</tr>)}</tbody>
  </Table>;
}

export function useFormat() {
  const {locale} = useAccountCopy();
  const {t} = useAdminCopy();
  const number = new Intl.NumberFormat(locale);
  const time = new Intl.DateTimeFormat(locale, {dateStyle: 'medium', timeStyle: 'short'});
  return {
    count: (value?: number) => value === undefined ? t('Unavailable') : number.format(value),
    date: (value?: string | null) => value && Number.isFinite(Date.parse(value)) ? time.format(Date.parse(value)) : '—',
  };
}
