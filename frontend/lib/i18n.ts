import en from '@/messages/en.json';import hi from '@/messages/hi.json';import mr from '@/messages/mr.json';
export type Locale='en'|'hi'|'mr';
const messages={en,hi,mr};
export function copy(locale:Locale){return messages[locale];}

const statusMessageKeys:Record<string,keyof typeof en>={
  DRAFT:'status_draft',
  ASSIGNED:'status_assigned',
  HUMAN_REVIEW:'status_human_review',
  REOPENED:'status_reopened',
  AWAITING_CITIZEN:'status_awaiting_citizen',
  PARTIALLY_RESOLVED:'status_partially_resolved',
  CLOSED:'status_closed',
};

export function statusLabel(locale:Locale,status:string){
  const key=statusMessageKeys[status];
  return key?messages[locale][key]:messages[locale].status_update;
}

export const localeStorageKey='nivaran-language';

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
