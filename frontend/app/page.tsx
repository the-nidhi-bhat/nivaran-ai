'use client';

import {useState} from 'react';
import Link from 'next/link';
import {Activity, BookOpen, CheckCheck, ChevronRight, CircleUserRound, ClipboardCheck, FilePenLine, Fingerprint, FolderSearch, GitBranch, HandHelping, Landmark, ListChecks, MapPin, MessageSquareText, ScanLine, ShieldCheck, Timer, WifiOff, Workflow} from 'lucide-react';
import EasyModeHome from '@/components/citizen/EasyModeHome';
import OfflineNotice from '@/components/citizen/OfflineNotice';
import {useLocale} from '@/lib/locale-context';
import {capabilities, localized, nodes, scenarios, services, steps, words} from './home-copy';
import styles from './home.module.css';

const nodeIcons = [CircleUserRound, ScanLine, ShieldCheck, Landmark, ClipboardCheck, CheckCheck];
const serviceIcons = [FilePenLine, FolderSearch, HandHelping];
const serviceRoutes = ['/citizen', '/track', '/help'];
const featureIcons = [MessageSquareText, ShieldCheck, BookOpen, GitBranch, Timer, Fingerprint, WifiOff, HandHelping, ListChecks];

function SurveyLines() {
  return <svg className={styles.survey} viewBox="0 0 520 420" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <defs><pattern id="survey-grid" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0v24" fill="none" stroke="#a1d1ab" strokeOpacity=".16" /></pattern></defs>
    <rect width="520" height="420" fill="url(#survey-grid)" />
    <g fill="none" stroke="#acceb2" strokeOpacity=".2">
      {[0, 1, 2, 3, 4, 5, 6].map(i => <path key={i} transform={`translate(${i*9},${i*8})`} d="M-104 257C-17 185 20 247 56 159S133 101 181 67 185-12 246-43M242 448c9-83 89-42 112-107s-26-102 60-128 65-84 150-65" />)}
    </g>
  </svg>;
}

export default function Home() {
  const {locale, easyMode} = useLocale();
  const t = (text: Parameters<typeof localized>[1]) => localized(locale, text);
  const [activeNode, setActiveNode] = useState(2);
  const [scenario, setScenario] = useState(0);
  const [online, setOnline] = useState(true);
  const selected = scenarios[scenario];
  const offline = <><div hidden><OfflineNotice onChange={setOnline} /></div><div role="status">{!online && <p className={styles.offline}>{t(words.offline)}</p>}</div></>;

  if (easyMode) return <main id="main-content" className={styles.home} lang={locale}>
    <section className={`${styles.wrap} ${styles.easy}`}><h1>{t(words.easy)}</h1><p>{t(words.demo)}</p>{offline}<EasyModeHome locale={locale} /><Link className={styles.textLink} href="/setu">{t(capabilities[6][0])}</Link></section>
  </main>;

  return <main id="main-content" className={styles.home} lang={locale}>
    <div className={styles.wrap}>{offline}</div>
    <section className={styles.hero}>
      <div className={`${styles.wrap} ${styles.heroGrid}`}>
        <div className={styles.heroText}>
          <p className={styles.kicker}><span aria-hidden="true" />{t(words.thesis)}</p>
          <h1>{t(words.title)} <em>{t(words.emphasis)}</em></h1>
          <p className={styles.intro}>{t(words.intro)}</p>
          <div className={styles.buttons}><Link className={styles.primary} href="/citizen"><FilePenLine />{t(words.report)}</Link><Link className={styles.secondary} href="/track">{t(words.track)}</Link></div>
          <Link className={styles.textLink} href="#how"><Workflow />{t(words.explore)}</Link>
        </div>
        <figure className={styles.map}>
          <SurveyLines />
          <figcaption><span><GitBranch />{t(words.map)}</span><small>{t(words.example)}</small></figcaption>
          <div className={styles.board}>
            <svg viewBox="0 0 300 180" preserveAspectRatio="none" aria-hidden="true"><path d="M50 45H250V135H50" /></svg>
            {nodes.map(([label], i) => {
              const Icon = nodeIcons[i];
              return <button key={i} className={styles.node} style={{gridColumn:[1,2,3,3,2,1][i],gridRow:i<3?1:2}} aria-pressed={activeNode===i} onClick={()=>setActiveNode(i)}><span><Icon /></span><b>{t(label)}</b></button>;
            })}
          </div>
          <div className={styles.mapNote} aria-live="polite"><p key={activeNode}><b>{t(nodes[activeNode][0])}</b>{t(nodes[activeNode][1])}</p></div>
        </figure>
      </div>
    </section>
    <aside className={styles.notice}><div className={styles.wrap}><ShieldCheck /><div><strong>{t(words.trust)}</strong><p>{t(words.demo)}</p></div></div></aside>
    <section className={`${styles.wrap} ${styles.section}`}>
      <h2>{t(words.services)}</h2>
      <div className={styles.serviceGrid}>{services.map(([label, desc], i) => {
        const Icon = serviceIcons[i];
        return <Link key={i} href={serviceRoutes[i]} className={styles.service}><Icon /><h3>{t(label)}</h3><p>{t(desc)}</p><ChevronRight className={styles.chevron} /></Link>;
      })}</div>
    </section>
    <section id="how" className={`${styles.wrap} ${styles.section}`}>
      <h2>{t(words.how)}</h2><ol className={styles.steps}>{steps.map(([name,detail],i) => <li key={i}><details open={i===0}><summary><span>{i+1}</span>{t(name)}</summary><p>{t(detail)}</p></details></li>)}</ol>
      <Link className={styles.textLink} href="/how-it-works">{t(words.explore)}</Link>
    </section>
    <section className={styles.journey}><div className={`${styles.wrap} ${styles.journeyGrid}`}>
      <div><GitBranch /><h2>{t(words.scenario)}</h2><p>{t(words.simulation)}</p><div className={styles.choices}>{scenarios.map((choice,i)=><button key={i} aria-pressed={scenario===i} onClick={()=>setScenario(i)}>{t(choice.name)}</button>)}</div></div>
      <div className={styles.case} aria-live="polite"><div key={scenario}><MapPin /><h3>{t(selected.title)}</h3><ol>{selected.path.map((stage,i)=><li key={i}>{t(stage)}</li>)}</ol><p>{t(selected.reason)}</p></div></div>
    </div></section>
    <section className={`${styles.wrap} ${styles.section}`}>
      <h2>{t(words.capabilities)}</h2><div className={styles.features}>{capabilities.map(([name,desc,preview],i)=>{
        const Icon = featureIcons[i];
        return <details key={i}><summary><Icon /><span>{t(name)}</span></summary><p>{t(desc)}</p><div className={styles.preview}><small>{t(words.preview)}</small><strong>{t(preview)}</strong></div></details>;
      })}</div>
    </section>
    <section className={`${styles.wrap} ${styles.info}`}><div><HandHelping /><h2>{t(words.inclusion)}</h2><p>{t(words.inclusionText)}</p><Link className={styles.textLink} href="/setu">{t(capabilities[6][0])}</Link></div><div><ShieldCheck /><h2>{t(words.privacy)}</h2><p>{t(words.privacyText)}</p></div></section>
    <section className={styles.closing}><div className={styles.wrap}><Activity /><h2>{t(words.closing)}</h2><div className={styles.buttons}><Link className={styles.primary} href="/citizen">{t(words.report)}</Link><Link className={styles.secondary} href="/track">{t(words.track)}</Link></div></div></section>
  </main>;
}
