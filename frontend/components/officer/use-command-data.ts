'use client';

import {useEffect, useState} from 'react';
import {ApiError} from '@/lib/api';

type Result<T> = {data?: T; error?: unknown};

export function useCommandData<T>(load: (() => Promise<T>) | ((signal: AbortSignal) => Promise<T>) | null, onExpired?: () => void) {
  const [result, setResult] = useState<{load: typeof load; value: Result<T>}>();
  useEffect(() => {
    if (!load) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(60000)]);
    load(signal).then(data => {
      if (!controller.signal.aborted) setResult({load, value: {data}});
    }).catch(error => {
      if (controller.signal.aborted) return;
      if (error instanceof ApiError && error.status === 401) onExpired?.();
      setResult({load, value: {error}});
    });
    return () => controller.abort();
  }, [load, onExpired]);
  return result && result.load === load ? result.value : undefined;
}
