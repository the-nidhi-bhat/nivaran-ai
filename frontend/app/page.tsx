'use client';

import Link from 'next/link';
import {FilePenLine, FolderSearch, HandHelping, ShieldCheck} from 'lucide-react';
import EasyModeHome from '@/components/citizen/EasyModeHome';
import {useCitizenPortalCopy} from '@/components/citizen/portal-copy';
import {capabilities, localized, portals, steps, words} from './home-copy';
import '@/components/design-system/v4.css';
import './public.css';

const shortcuts = [
  {label:'Report Grievance',href:'/citizen',icon:FilePenLine},
  {label:'Track Your Grievance',href:'/track',icon:FolderSearch},
  {label:'Verify Resolution',href:'/track#verification',icon:ShieldCheck},
  {label:'Help and Support',href:'/help',icon:HandHelping},
];
const features: Record<number,string> = {0:'Multilingual AI Complaint Assistant',4:'SLA Rescue',5:'ProofLock',6:'Setu Offline',7:'Saathi Assisted Filing'};

export default function Home() {
  const {t,locale,easyMode} = useCitizenPortalCopy();
  const local = (value:Parameters<typeof localized>[1])=>localized(locale,value);
  return <main id="main-content" className="v4 public-page" lang={locale}>
    <section className="public-hero">
      <div className="public-wrap">
        <p>{t('HackFusion prototype · VOX4RA')}</p>
        <h1>{t('Report. Resolve. Verify.')}</h1>
        <p className="public-intro">{t('A citizen-first grievance platform connecting people, public authorities and responsible AI to deliver accountable resolutions.')}</p>
        <div className="public-actions">
          <Link className="v4-button v4-button--primary" href="/citizen">{t('Get Started')}</Link>
          <Link className="v4-button v4-button--secondary" href="/how-it-works">{t('Learn How It Works')}</Link>
        </div>
      </div>
    </section>
    <section className="public-wrap public-section portal-picker">
      <h2>{local(['Sign in to your portal','अपने पोर्टल में साइन इन करें','आपल्या पोर्टलवर साइन इन करा'])}</h2>
      <div className="public-grid">{portals.map(([key,title,task]) =>
        <Link className="v4-card" key={key} href={'/login?portal='+key}>
          <strong>{local(title)} →</strong><span>{local(task)}</span>
        </Link>)}</div>
    </section>
    <section className="public-wrap public-section" aria-label={local(words.services)}>
      <h2>{local(words.services)}</h2>
      {easyMode ? <EasyModeHome locale={locale}/> : <div className="public-grid">
        {shortcuts.map(({label,href,icon:Icon})=><Link href={href} key={label} className="v4-card public-shortcut"><Icon aria-hidden="true"/><strong>{t(label)}</strong></Link>)}
      </div>}
    </section>
    <section className="public-band"><div className="public-wrap public-section">
      <h2>{local(words.how)}</h2>
      <ol className="public-steps">{steps.map(([label,detail])=><li key={label[0]}><strong>{local(label)}</strong><p>{local(detail)}</p></li>)}</ol>
    </div></section>
    <section className="public-wrap public-section" aria-label={local(words.capabilities)}>
      <h2>{local(words.capabilities)}</h2>
      <div className="public-grid">
        {capabilities.map(([label,detail],index)=><article className="v4-card" key={label[0]}>
          <h3>{features[index]?t(features[index]):local(label)}</h3><p>{local(detail)}</p>
        </article>)}
        <article className="v4-card"><h3>{t('Voice reporting')}</h3><p>{t('Record with consent and review the transcript when local transcription is available. Typing is always an option.')}</p></article>
      </div>
    </section>
    <section className="public-band"><div className="public-wrap public-section"><h2>{local(words.privacy)}</h2>
      <p>{local(words.privacyText)}</p><p>{t('Prototype · no government affiliation')}</p>
      <Link href="/help#privacy">{t('Help and Support')}</Link>
    </div></section>
  </main>;
}
