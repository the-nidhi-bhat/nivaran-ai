'use client';

import Link from 'next/link';
import {Bell, Building2, LogOut, Menu, ShieldCheck} from 'lucide-react';
import {useCallback, useEffect, useRef, useState} from 'react';
import AccountGate from '@/components/account/AccountGate';
import {useAccountAction} from '@/components/account/AuthFrame';
import {useResource} from '@/components/account/use-resource';
import LanguageSwitcher from '@/components/citizen/LanguageSwitcher';
import {Alert, Button, ResponsiveNav, Skeleton} from '@/components/design-system/Primitives';
import {signOut, type Account} from '@/lib/account';
import {ApiError} from '@/lib/api';
import type {Dashboard as OperationalSummary} from '@/components/officer/command-api';
import {adminGet, scopeText, scopeKeys, type RegionalSummary} from './api';
import {AdminContext, Feedback, useAdminData} from './shared';
import {useAdminCopy} from './copy';
import {Analytics, Dashboard, SystemHealth, AuditLog} from './Overview';
import {CaseOversight, Grievances} from './Grievances';
import {Categories, Departments, Jurisdictions, PolicyManagement, StaffManagement} from './Governance';
import {Escalations, Incidents, Notifications} from './Operations';

const labels = {
  dashboard: 'Dashboard', grievances: 'Grievance Management', oversight: 'Case Oversight',
  staff: 'User and Officer Management', provisioning: 'Staff Provisioning', departments: 'Departments',
  geography: 'Geographic Jurisdictions', categories: 'Categories', policy: 'Policy Management',
  sla: 'SLA Configuration', incidents: 'Incidents', escalations: 'Escalations', analytics: 'Analytics',
  audit: 'Audit Logs', health: 'System Health', security: 'Account and Security',
} as const;
type Section = keyof typeof labels;
const links = {provisioning: '/account/staff', security: '/account/security'} as const;

const layer = {region_code: 'regions', district_code: 'districts', subdistrict_code: 'subdistricts', locality_code: 'localities'} as const;

function JurisdictionLabel({summary}: {summary: RegionalSummary}) {
  const {t, locale} = useAdminCopy();
  const key = [...scopeKeys].reverse().find(field => summary.jurisdiction?.[field]);
  const code = key ? summary.jurisdiction?.[key] : undefined;
  const reference = useAdminData<{name_en?: string; name_local?: string}>(key && code && code !== 'NANDED-DEMO' ? '/geography/' + layer[key] + '/' + encodeURIComponent(code) : null);
  const row = reference.result?.data;
  const name = locale === 'en' ? row?.name_en : row?.name_local || row?.name_en;
  return <>{name && name + ' · '}{scopeText(summary.jurisdiction) || t('Jurisdiction')}</>;
}

function NotificationButton({open}: {open: () => void}) {
  const {t} = useAdminCopy();
  const {result} = useAdminData<OperationalSummary>('/api/officer/dashboard');
  return <Button onClick={open}><Bell size={16} aria-hidden="true"/>{t('Notifications')}{result?.data && ` (${result.data.pending_notification_count})`}</Button>;
}

function Workspace({token, user, expire}: {token: string; user: Account; expire: () => void}) {
  const {t} = useAdminCopy();
  const [section, setSection] = useState<Section>('dashboard');
  const [caseId, setCaseId] = useState('');
  const [expanded, setExpanded] = useState(false);
  const [notifications, setNotifications] = useState(false);
  const [revision, setRevision] = useState(0);
  const [retry, setRetry] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);
  const logout = useAccountAction();
  const load = useCallback((signal: AbortSignal) => adminGet<RegionalSummary>(token, '/api/admin/dashboard', signal), [token, retry, revision]);
  const data = useResource(load);
  const [previous, setPrevious] = useState<RegionalSummary>();
  useEffect(() => {if (data?.data) setPrevious(data.data);}, [data?.data]);
  const summary = data?.data ?? previous;
  const expired = data?.error instanceof ApiError && data.error.status === 401;
  useEffect(() => {if (expired) expire();}, [expired, expire]);
  const refresh = () => {setRevision(n => n + 1);};
  const say = (next: Section) => {
    setSection(next);
    setExpanded(false);
    setNotifications(false);
    requestAnimationFrame(() => heading.current?.focus());
  };
  const openCase = (id: string) => {setCaseId(id); say('oversight');};
  return <div className="admin-workspace">
    <div className="admin-top">
      <div className="admin-brand"><ShieldCheck size={23} aria-hidden="true"/><Link href="/">NIVARAN AI</Link><span>{t('Regional administrator')}</span></div>
      <div className="admin-tools">
        <strong>{user.profile.display_name || user.username}</strong>
        {summary && <AdminContext.Provider value={{token, user, expire, refresh, revision, summary, openCase}}>
          <NotificationButton open={() => {setNotifications(value => !value); setExpanded(false); requestAnimationFrame(() => heading.current?.focus());}}/>
        </AdminContext.Provider>}
        <Button disabled={logout.busy} onClick={() => void logout.run(async () => {
          await signOut(token);
          window.location.replace('/login');
        })}><LogOut size={16} aria-hidden="true"/>{t('Sign out')}</Button>
      </div>
    </div>
    <Feedback value={logout.error ? {error: true, text: logout.error} : undefined}/>
    <div className="admin-layout">
      <aside className="admin-sidebar">
        <ResponsiveNav id="admin-navigation" label={t('Regional administrator navigation')} open={expanded} onToggle={() => setExpanded(value => !value)}
          toggleContent={<><Menu size={18} aria-hidden="true"/>{t('Menu')}</>}>
          {Object.entries(labels).map(([id, label]) => id in links
            ? <Link key={id} href={links[id as keyof typeof links]}>{t(label)}</Link>
            : <button type="button" key={id} aria-current={section === id && !notifications ? 'page' : undefined} onClick={() => say(id as Section)}>{t(label)}</button>)}
        </ResponsiveNav>
      </aside>
      <main id="admin-main" className="admin-content">
        <div className={`admin-heading${section === 'dashboard' && !notifications ? ' admin-hero' : ''}`}>
          <div><span className="admin-region"><Building2 size={17} aria-hidden="true"/> {summary ? <AdminContext.Provider value={{token, user, expire, refresh, revision, summary, openCase}}>
              <JurisdictionLabel summary={summary}/>
            </AdminContext.Provider> : t('Jurisdiction')}</span>
            <h1 tabIndex={-1} ref={heading}>{t(notifications ? 'Notifications' : labels[section])}</h1></div>
        </div>
        {!summary && !data ? <Skeleton label={t('Loading results…')}/> : !summary ?
          <Alert error>{t('The service could not complete the request. Try again.')} <Button onClick={() => setRetry(n => n + 1)}>{t('Retry')}</Button></Alert> :
          <AdminContext.Provider value={{token, user, expire, refresh, revision, summary, openCase}}>
            {notifications ? <Notifications/> : <>
              {section === 'dashboard' && <Dashboard onNavigate={say}/>}
              {section === 'grievances' && <Grievances/>}
              {section === 'oversight' && <CaseOversight key={caseId} id={caseId} onBrowse={() => say('grievances')}/>}
              {section === 'staff' && <StaffManagement/>}
              {section === 'departments' && <Departments/>}
              {section === 'geography' && <Jurisdictions/>}
              {section === 'categories' && <Categories/>}
              {section === 'policy' && <PolicyManagement/>}
              {section === 'sla' && <PolicyManagement deadlines/>}
              {section === 'incidents' && <Incidents/>}
              {section === 'escalations' && <Escalations/>}
              {section === 'analytics' && <Analytics/>}
              {section === 'audit' && <AuditLog/>}
              {section === 'health' && <SystemHealth/>}
            </>}
          </AdminContext.Provider>}

      </main>
    </div>
  </div>;
}

export default function RegionalAdmin() {
  const {locale, t, setLocale, easyMode, setEasyMode} = useAdminCopy();
  return <div className="v4 admin-shell" lang={locale}>
    <a href="#admin-main" className="skip-content">{t('Skip to content')}</a>
    <div className="admin-utility">
      <Button onClick={() => setEasyMode(!easyMode)} aria-pressed={easyMode}>{t('Accessibility')}</Button>
      <LanguageSwitcher value={locale} onChange={setLocale}/>
    </div>
    <AccountGate role="regional_admin">{(token, user, expire) => <Workspace token={token} user={user} expire={expire}/>}</AccountGate>
  </div>;
}
