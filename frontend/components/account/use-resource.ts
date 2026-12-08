'use client';
import {useEffect, useState} from 'react';

type Result<T> = {data: T; error?: never} | {data?: never; error: unknown};
export function useResource<T>(load: ((signal: AbortSignal) => Promise<T>) | null, delay = 0) {
  const [result, setResult] = useState<{load: typeof load; value: Result<T>}>();
  useEffect(() => {
    if (!load) return;
    let active = true;
    const timeoutSignal = AbortSignal.timeout(30000);
    const timer = window.setTimeout(() => {
      void load(timeoutSignal).then(data => {
        if (active) setResult({load, value: {data}});
      }).catch(error => {
        if (active) setResult({load, value: {error}});
      });
    }, delay);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [load, delay]);
  return result?.load === load ? result.value : undefined;
}
