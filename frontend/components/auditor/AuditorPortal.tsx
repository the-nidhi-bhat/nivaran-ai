'use client';

import Link from 'next/link';
import {Building2, LogOut, Menu, ShieldCheck} from 'lucide-react';
import {useRef, useState} from 'react';
import AccountGate from '@/components/account/AccountGate';
import {useAccountAction} from '@/components/account/AuthFrame';
import LanguageSwitcher from '@/components/citizen/LanguageSwitcher';
import {Alert, Badge, Button, ResponsiveNav} from '@/components/design-system/Primitives';
import {scopeKeys, scopeText} from '@/components/admin/api';
import {signOut, type Account} from '@/lib/account';
import {encoded, type AuditSummary} from './api';
import {CaseWorkspace, type CaseView} from './Cases';
import {useAuditCopy} from './copy';
import {AuditExplorer, AuditorDashboard, Health, QueueExplorer} from './Explorer';
import {Incidents, SlaAudit} from './Operations';
import {AuditorContext, Data, useAuditData} from './shared';

const sections = {
  dashboard: 'Auditor Dashboard', explorer: 'Audit Explorer', oversight: 'Grievance Oversight',
  trust: 'Trust Trail', certificate: 'Policy Decision Certificates', proof: 'ProofLock Verification',
  review: 'Human Review Decisions', incidents: 'Incident Evidence', sla: 'SLA and Escalation Audit',
  evidence: 'Evidence Integrity', health: 'System Health',
} as const;
type Section = keyof typeof sections;
const caseViews: readonly Section[] = ['oversight', 'trust', 'certificate', 'proof', 'evidence'];

const layers = {region_code: 'regions', district_code: 'districts', subdistrict_code: 'subdistricts', locality_code: 'localities'} as const;
function Jurisdiction({value}: {value: AuditSummary['jurisdiction']}) {
  const {locale, t} = useAuditCopy();
  const key = [...scopeKeys].reverse().find(field => value?.[field]);
  const code = key ? value?.[key] : undefined;
  const data = useAuditData<{name_en?: string; name_local?: string}>(key && code ? '/geography/' + layers[key] + '/' + encoded(code) : null);
  const row = data.result?.data;
  const name = locale === 'en' ? row?.name_en : row?.name_local || row?.name_en;
  return <>{name && name + ' · '}{scopeText(value) || t('Unavailable')}</>;
}

function Workspace({token, user, expire}: {token: string; user: Account; expire: () => void}) {
  const {t} = useAuditCopy();
  const [section, setSection] = useState<Section>('dashboard');
  const [selected, setSelected] = useState('');
  const [open, setOpen] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const logout = useAccountAction();
  function go(next: Section) {
    setOpen(false);
    setSection(next);
    requestAnimationFrame(() => heading.current?.focus());
  }
  function selectCase(id: string) {
    setSelected(id);
    go('oversight');
  }
  return <AuditorContext.Provider value={{token, expire, open: selectCase}}>
    <div className="admin-top">
      <div className="admin-brand"><ShieldCheck size={23} aria-hidden="true"/><Link href="/">NIVARAN AI</Link><span>{t('Auditor Portal')}</span></div>
      <div className="admin-tools">
        <strong>{user.profile.display_name || user.username}</strong><Badge>{t('Read-only access')}</Badge>
        <Button disabled={logout.busy} onClick={() => void logout.run(async () => {
          await signOut(token);
          window.location.replace('/login');
        })}><LogOut size={16} aria-hidden="true"/>{t('Sign out')}</Button>
      </div>
    </div>
    {logout.error && <Alert error>{t(logout.error)}</Alert>}
    <div className="admin-layout">
      <aside className="admin-sidebar">
        <ResponsiveNav id="auditor-navigation" label={t('Auditor navigation')} open={open} onToggle={() => setOpen(value => !value)}
          toggleContent={<><Menu size={18} aria-hidden="true"/>{t('Menu')}</>}>
          {Object.entries(sections).map(([id, label]) => <button type="button" key={id}
            aria-current={section === id ? 'page' : undefined} onClick={() => go(id as Section)}>{t(label)}</button>)}
          <Link href="/account/security">{t('Account and Security')}</Link>
        </ResponsiveNav>
      </aside>
      <main id="auditor-main" tabIndex={-1} className="admin-content">
        <PortalContent section={section} selected={selected} heading={heading} go={go} choose={setSelected}/>
      </main>
    </div>
  </AuditorContext.Provider>;
}

function PortalContent({section, selected, heading, go, choose}: {
  section: Section; selected: string; heading: React.RefObject<HTMLHeadingElement | null>;
  go: (next: Section) => void; choose: (id: string) => void;
}) {
  const {t} = useAuditCopy();
  const summary = useAuditData<AuditSummary>('/api/auditor/dashboard');
  return <>
    <div className={`admin-heading${section === 'dashboard' ? ' admin-hero' : ''}`}>
      <div><span className="admin-region"><Building2 size={17} aria-hidden="true"/>
        {summary.result?.data ? <Jurisdiction value={summary.result.data.jurisdiction}/> : t('Authorized jurisdiction')}
      </span><h1 ref={heading} tabIndex={-1}>{t(section === 'dashboard' ? 'Auditor workspace' : sections[section])}</h1></div>
    </div>
    <Data source={summary}>{data => !data.read_only ? <Alert error>{t('The record is unavailable.')}</Alert> : <>
      {section === 'dashboard' && <AuditorDashboard summary={data} onAudit={() => go('explorer')}/>}
      {section === 'explorer' && <AuditExplorer key="audit"/>}
      {section === 'review' && <AuditExplorer key="human" human/>}
      {section === 'incidents' && <Incidents/>}
      {section === 'sla' && <SlaAudit/>}
      {section === 'health' && <Health/>}
      {section === 'oversight' && (selected ? <div><Button onClick={() => choose('')}>{t('Authorized grievance register')}</Button></div> : <QueueExplorer summary={data}/>)}
      {caseViews.includes(section) && (section !== 'oversight' || selected) && <CaseWorkspace
        id={selected} view={section as CaseView} jurisdiction={data.jurisdiction} choose={choose} onView={go}/>}
    </>}</Data>
  </>;
}

export default function AuditorPortal() {
  const {t, locale, setLocale, easyMode, setEasyMode} = useAuditCopy();
  return <div lang={locale} className="v4 admin-shell auditor-shell">
    <a href="#auditor-main" className="skip-content">{t('Skip to content')}</a>
    <div className="admin-utility">
      <Button aria-pressed={easyMode} onClick={() => setEasyMode(!easyMode)}>{t('Accessibility')}</Button>
      <LanguageSwitcher value={locale} onChange={setLocale}/>
    </div>
    <AccountGate role="auditor">{(token, user, expire) => <Workspace token={token} user={user} expire={expire}/>}</AccountGate>
  </div>;
}
