'use client';

import {Alert, Button, Skeleton} from '@/components/design-system/Primitives';
import {ApiError} from '@/lib/api';
import {useRef, useState} from 'react';
import {useOfficerCopy} from './officer-copy';
import type {LoadResult} from './intelligence-api';

export function IntelligenceState({result, retry}: {result?: LoadResult<unknown>; retry: () => void}) {
  const {t} = useOfficerCopy();
  if (!result) return <Skeleton label={t('Loading insights…')}/>;
  if (!result.error) return null;
  return <Alert error>{t(result.error instanceof ApiError && [403, 404].includes(result.error.status)
    ? 'This record is unavailable in your authorized scope.' : 'Could not load operational data.')}
    <Button onClick={retry}>{t('Retry')}</Button>
  </Alert>;
}

export function useIntelligenceAction(onExpired?: () => void) {
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{label: string; error: boolean}>();
  const lock = useRef(false);
  async function run<T>(action: () => Promise<T>, confirmed: (response: T) => void) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setFeedback(undefined);
    try {
      const result = await action();
      confirmed(result);
      setFeedback({label: 'Action acknowledged by server.', error: false});
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      if (status === 401) onExpired?.();
      setFeedback({label: status === 403 ? 'This action is outside your authorization.'
        : status === 409 ? 'The case changed or a policy requirement blocked the action. Refresh and review its current state.'
        : status === 422 ? 'The server rejected the selected data or reason.'
        : 'Action outcome unavailable. Refresh the case before retrying.', error: true});
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  return {busy, feedback, run};
}
