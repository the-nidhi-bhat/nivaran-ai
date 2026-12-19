'use client';
import {useCitizenPortalCopy} from '@/components/citizen/portal-copy';
import Link from 'next/link';import {FilePenLine,SearchCheck,ShieldCheck,HandHelping} from 'lucide-react';
import {type Locale,copy} from '@/lib/i18n';
export default function EasyModeHome({locale}:{locale:Locale}){const t=copy(locale);const {t:translate}=useCitizenPortalCopy();return <div className="easy-grid">
  <Link href="/citizen" className="easy-tile" aria-label={t.easy_report_label}><FilePenLine aria-hidden="true" size={34}/><strong>{t.report}</strong><span>{t.easy_speak_or_type}</span></Link>
  <Link href="/track" className="easy-tile" aria-label={t.easy_track_label}><SearchCheck aria-hidden="true" size={34}/><strong>{t.track}</strong><span>{t.easy_track_detail}</span></Link>
  <Link href="/track#verification" className="easy-tile"><ShieldCheck aria-hidden="true" size={34}/><strong>{translate('Verify Resolution')}</strong></Link>
  <Link href="/help" className="easy-tile" aria-label={t.easy_help_label}><HandHelping aria-hidden="true" size={34}/><strong>{t.help}</strong><span>{t.easy_assisted_detail}</span></Link>
</div>}
