'use client';
import {type Locale,copy} from '@/lib/i18n';
export default function SaathiConsent({label,assisted,onChange,locale='en'}:{label:string;assisted:boolean;onChange:(on:boolean)=>void;locale?:Locale}){const t=copy(locale);return <><label className="checkline"><input type="checkbox" checked={assisted} onChange={e=>onChange(e.target.checked)}/><span>{label}</span></label>{assisted&&<div className="notice">{t.saathi_notice}</div>}</>}
