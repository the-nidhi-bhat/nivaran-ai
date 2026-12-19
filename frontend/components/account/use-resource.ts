'use client';
import {useEffect, useState} from 'react';

type Result<T> = {data: T; error?: never} | {data?: never; error: unknown};
export function useResource<T>(load: ((signal: AbortSignal) => Promise<T>) | null, delay = 0, timeoutMs = 30000) {
  const [result, setResult] = useState<{load: typeof load; value: Result<T>}>();
  useEffect(() => {
    if (!load) return;
    let active = true;
    const controller = new AbortController();
    let deadline: number | undefined;
    const timer = window.setTimeout(() => {
      deadline = window.setTimeout(() => controller.abort(), timeoutMs);
      void load(controller.signal).then(data => {
        if (active) setResult({load, value: {data}});
      }).catch(error => {
        if (active) setResult({load, value: {error}});
      }).finally(() => window.clearTimeout(deadline));
    }, delay);
    return () => {
      active = false;
      clearTimeout(timer);
      window.clearTimeout(deadline);
      controller.abort();
    };
  }, [load, delay, timeoutMs]);
  return result?.load === load ? result.value : undefined;
}
