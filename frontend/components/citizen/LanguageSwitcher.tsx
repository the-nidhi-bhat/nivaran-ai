'use client';
import {type Locale,copy,setLocale} from '@/lib/i18n';
export default function LanguageSwitcher({value,onChange}:{value:Locale;onChange:(value:Locale)=>void}){
  const t=copy(value);
  function changeLocale(locale:Locale){
    setLocale(locale);
    onChange(locale);
  }
  return <label className="language-select">{t.language} <select aria-label={t.choose_language} value={value} onChange={e=>changeLocale(e.target.value as Locale)}>
    <option lang="en" value="en">English</option>
    <option lang="hi" value="hi">हिन्दी</option>
    <option lang="mr" value="mr">मराठी</option>
  </select></label>;
}
