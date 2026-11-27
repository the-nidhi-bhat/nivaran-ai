'use client';
import {type Locale} from '@/lib/i18n';
export default function LanguageSwitcher({value,onChange}:{value:Locale;onChange:(value:Locale)=>void}){
  return <label className="language-select">Language <select aria-label="Choose language" value={value} onChange={e=>onChange(e.target.value as Locale)}><option value="en">English</option><option value="hi">हिन्दी</option><option value="mr">मराठी</option></select></label>;
}
