import en from '@/messages/en.json';import hi from '@/messages/hi.json';import mr from '@/messages/mr.json';
export type Locale='en'|'hi'|'mr';
const messages={en,hi,mr};
export function copy(locale:Locale){return messages[locale];}

export const localeStorageKey='nivaran.locale';

export function getInitialLocale():Locale{
  if(typeof window==='undefined') return 'en';
  const saved=window.localStorage.getItem(localeStorageKey);
  return saved==='hi'||saved==='mr'||saved==='en'?saved:'en';
}

export function setLocale(locale:Locale){
  if(typeof window==='undefined') return;
  window.localStorage.setItem(localeStorageKey,locale);
  document.documentElement.lang=locale;
  window.dispatchEvent(new CustomEvent<Locale>('nivaran:locale-change',{detail:locale}));
}

export function subscribeLocale(listener:(locale:Locale)=>void){
  if(typeof window==='undefined') return ()=>{};
  const handleChange=(event:Event)=>listener((event as CustomEvent<Locale>).detail);
  window.addEventListener('nivaran:locale-change',handleChange);
  return ()=>window.removeEventListener('nivaran:locale-change',handleChange);
}
