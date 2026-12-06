'use client';
import {useEffect, useState} from 'react';

type Result<T> = {data: T; error?: never} | {data?: never; error: unknown};
export function useResource<T>(load: ((signal: AbortSignal) => Promise<T>) | null, delay = 0) {
  const [result, setResult] = useState<{load: typeof load; value: Result<T>}>();
  useEffect(() => {
    if (!load) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(20000)]);
      void load(signal).then(data => {
        if (!controller.signal.aborted) setResult({load, value: {data}});
      }).catch(error => {
        if (!controller.signal.aborted) setResult({load, value: {error}});
      });
    }, delay);
    return () => {clearTimeout(timer); controller.abort();};
  }, [load, delay]);
  return result?.load === load ? result.value : undefined;
}
