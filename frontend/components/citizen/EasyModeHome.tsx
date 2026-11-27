'use client';
import Link from 'next/link';import {FilePenLine,SearchCheck,HandHelping} from 'lucide-react';
import {type Locale,copy} from '@/lib/i18n';
export default function EasyModeHome({locale}:{locale:Locale}){const t=copy(locale);return <div className="easy-grid">
  <Link href="/citizen" className="easy-tile"><FilePenLine aria-hidden="true" size={34}/><strong>{t.report}</strong><span>Speak or type</span></Link>
  <Link href="/track" className="easy-tile"><SearchCheck aria-hidden="true" size={34}/><strong>{t.track}</strong><span>See what happened next</span></Link>
  <Link href="/help" className="easy-tile"><HandHelping aria-hidden="true" size={34}/><strong>{t.help}</strong><span>Assisted filing</span></Link>
</div>}
