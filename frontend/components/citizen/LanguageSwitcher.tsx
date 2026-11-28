'use client';
import {useEffect} from 'react';
import {type Locale,copy} from '@/lib/i18n';

const storageKey='nivaran.locale';

export default function LanguageSwitcher({value,onChange}:{value:Locale;onChange:(value:Locale)=>void}){
  const t=copy(value);
  useEffect(()=>{
    const saved=window.localStorage.getItem(storageKey);
    if(saved==='en'||saved==='hi'||saved==='mr'){
      document.documentElement.lang=saved;
      if(saved!==value) onChange(saved);
    }else{
      document.documentElement.lang=value;
    }
  },[onChange,value]);
  function changeLocale(locale:Locale){
    window.localStorage.setItem(storageKey,locale);
    document.documentElement.lang=locale;
    onChange(locale);
  }
  return <label className="language-select">{t.language}<select aria-label={t.choose_language} value={value} onChange={e=>changeLocale(e.target.value as Locale)}><option value="en">English</option><option value="hi">हिन्दी</option><option value="mr">मराठी</option></select></label>;
}
