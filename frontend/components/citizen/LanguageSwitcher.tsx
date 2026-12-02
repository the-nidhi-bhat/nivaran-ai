'use client';
import {type Locale} from '@/lib/i18n';

const labels = {
  en: ['Language', 'Choose language'],
  hi: ['भाषा', 'भाषा चुनें'],
  mr: ['भाषा', 'भाषा निवडा'],
} as const;

export default function LanguageSwitcher({value,onChange}:{value:Locale;onChange:(value:Locale)=>void}){
  const [label, name] = labels[value];
  return <label className="language-select">{label} <select aria-label={name} value={value} onChange={e=>onChange(e.target.value as Locale)}>
    <option lang="en" value="en">English</option>
    <option lang="hi" value="hi">हिन्दी</option>
    <option lang="mr" value="mr">मराठी</option>
  </select></label>;
}
