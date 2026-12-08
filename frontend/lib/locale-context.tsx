'use client';
import {createContext, useContext, useEffect, useState, type ReactNode} from 'react';
import type {Locale} from './i18n';

type Preferences = {locale: Locale; easyMode: boolean; setLocale: (value: Locale) => void; setEasyMode: (value: boolean) => void};
const Context = createContext<Preferences | null>(null);
export const supportedLocales = ['en', 'hi', 'mr'] as const;
// Registry entries become selectable only after a reviewed language pack is available.
export const scheduledLocales = ['as','bn','brx','doi','gu','hi','kn','ks','kok','mai','ml','mni','mr','ne','or','pa','sa','sat','sd','ta','te','ur'] as const;

export function LocaleProvider({children}: {children: ReactNode}) {
  const [locale, setLocale] = useState<Locale>('en');
  const [easyMode, setEasyMode] = useState(false);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    try {
      const saved = localStorage.getItem('nivaran-language');
      if (saved === 'hi' || saved === 'mr') setLocale(saved);
      setEasyMode(localStorage.getItem('nivaran-easy') === 'true');
    } catch { /* Preferences still work in memory. */ }
    setReady(true);
  }, []);
  useEffect(() => {
    if (!ready) return;
    document.documentElement.lang = locale;
    document.documentElement.dataset.easy = String(easyMode);
    try {
      localStorage.setItem('nivaran-language', locale);
      localStorage.setItem('nivaran-easy', String(easyMode));
    } catch { /* Storage can be unavailable on a shared browser. */ }
  }, [ready, locale, easyMode]);
  return <Context.Provider value={{locale, setLocale, easyMode, setEasyMode}}>{children}</Context.Provider>;
}
export function useLocale() {
  const preferences = useContext(Context);
  if (!preferences) throw new Error('LocaleProvider is required');
  return preferences;
}
