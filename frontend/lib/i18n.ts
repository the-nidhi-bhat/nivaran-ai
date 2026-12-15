import en from '@/messages/en.json';import hi from '@/messages/hi.json';import mr from '@/messages/mr.json';
export type Locale='en'|'hi'|'mr';
const messages={en,hi,mr};
export function copy(locale:Locale){return messages[locale];}

export const localeStorageKey='nivaran.locale';

export function getInitialLocale():Locale{
  if(typeof window==='undefined') return 'en';
  let saved:string|null;
  try { saved=window.localStorage.getItem(localeStorageKey); } catch { return 'en'; }
  return saved==='hi'||saved==='mr'||saved==='en'?saved:'en';
}

export function setLocale(locale:Locale){
  if(typeof window==='undefined') return;
  try { window.localStorage.setItem(localeStorageKey,locale); } catch { /* In-memory selection remains usable. */ }
  document.documentElement.lang=locale;
  window.dispatchEvent(new CustomEvent<Locale>('nivaran:locale-change',{detail:locale}));
}

export function subscribeLocale(listener:(locale:Locale)=>void){
  if(typeof window==='undefined') return ()=>{};
  const handleChange=(event:Event)=>listener((event as CustomEvent<Locale>).detail);
  window.addEventListener('nivaran:locale-change',handleChange);
  return ()=>window.removeEventListener('nivaran:locale-change',handleChange);
}
