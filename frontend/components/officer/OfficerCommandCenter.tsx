'use client';

import {portalFetch} from '@/lib/api';
import Link from 'next/link';
import {useCallback, useEffect, useRef, useState} from 'react';
import {
  Accessibility, AlarmClock, ArrowRight, Bell, BrainCircuit, BriefcaseBusiness, CheckCircle2, ChevronDown, ChevronRight,
  ClipboardList, FileCheck2, FileSearch, Gavel, Globe2, House, ListChecks, LogOut, MapPin, Menu, Network,
  RefreshCw, Settings, ShieldAlert, ScrollText, TriangleAlert, UserRound, Wrench,
} from 'lucide-react';
import LanguageSwitcher from '@/components/citizen/LanguageSwitcher';
import {Alert, Badge, Button, Card, Dialog, EmptyState, ResponsiveNav, Skeleton} from '@/components/design-system/Primitives';
import {serviceLabel} from '../shared/service-labels';
import {API, ApiError, request, type Department, type Insights, type OfficerCase} from '@/lib/api';
import {clearSession, getSessionToken} from '@/lib/auth';
import {useLocale} from '@/lib/locale-context';
import CommandQueue, {caseCategory, caseDate, CaseStatus, protectedCase, type QueueView} from './CommandQueue';
import {allQueuePages, officerRequest, type Dashboard, type OfficerUser, type Scope, type Workbench} from './command-api';
import OfficerTools from './OfficerTools';
import OperationalWorkspace, {operationalSections} from './OperationalWorkspace';
import {useOfficerCopy} from './officer-copy';
import {useCommandData} from './use-command-data';

const sections = [
  ['overview', 'Dashboard', House], ['queue', 'Grievance Queue', ListChecks],
  ['case-detail', 'Case Workbench', FileSearch], ['policy-certificate', 'Policy Decision Certificate', FileCheck2], ['human-review', 'Human review', ShieldAlert],
  ['work-orders', 'Work Orders', BriefcaseBusiness], ['prooflock', 'ProofLock 2.0', FileCheck2],
  ['memory', 'Case memory', BrainCircuit], ['radar', 'RootCause Radar', Network], ['incident-evidence', 'Incident Evidence Card', FileSearch],
  ['sla', 'SLA Rescue', AlarmClock], ['trust-trail', 'Trust Trail', ScrollText],
  ['notifications', 'Notifications', Bell], ['profile', 'Profile and Settings', Settings],
] as const;

const headerGroups = [
  {label: 'Grievances', links: ['queue', 'case-detail', 'human-review', 'policy-certificate']},
  {label: 'Work Orders', links: ['work-orders', 'prooflock']},
  {label: 'Intelligence', links: ['memory', 'radar', 'incident-evidence', 'sla']},
  {label: 'Reports', links: ['trust-trail']},
];

const geographyLevels = [
  ['locality_code', 'localities'], ['subdistrict_code', 'subdistricts'],
  ['district_code', 'districts'], ['region_code', 'regions'],
] as const;

async function jurisdictionLabel(scope: Scope, signal: AbortSignal) {
  const places = await Promise.all(geographyLevels.map(async ([key, path]) => {
    const code = scope[key];
    if (!code) return null;
    // Synthetic operational scope is separate from the national reference codes.
    if (key === 'district_code' && code === 'NANDED-DEMO') {
      return {code, names:{name_en:'Nanded (demo)', name_local:'नांदेड (डेमो)'}};
    }
    const names = await request<{name_en: string; name_local?: string}>(`/geography/${path}/${encodeURIComponent(code)}`, {signal}).catch(() => null);
    return {code, names};
  }));
  return places.flatMap(place => place ? [place] : []);
}

export default function OfficerCommandCenter() {
  const {locale, t} = useOfficerCopy();
  const {setLocale, easyMode, setEasyMode} = useLocale();
  const [token, setToken] = useState<string>();
  const [revision, setRevision] = useState(0);
  const [dataRevision, setDataRevision] = useState(0);
  const [section, setSection] = useState('overview');
  const [menuOpen, setMenuOpen] = useState(false);
  const [signOutOpen, setSignOutOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [logoutError, setLogoutError] = useState(false);
  const [selected, setSelected] = useState<OfficerCase>();
  const [queueFilter, setQueueFilter] = useState<{view: QueueView; status: string}>({view: 'All grievances', status: ''});
  const [dashboardFilter, setDashboardFilter] = useState<{view: QueueView; status: string}>({view: 'Assigned to Me', status: ''});
  const preview = useRef<HTMLDivElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    try {setToken(getSessionToken());} catch {setToken('');}
    function readSection() {
      const hash = window.location.hash.slice(1);
      if (!hash || sections.some(([id]) => id === hash)) setSection(hash || 'overview');
    }
    readSection();
    window.addEventListener('hashchange', readSection);
    window.addEventListener('popstate', readSection);
    function onRestore(event: PageTransitionEvent) {
      if (event.persisted) {
        setSelected(undefined);
        setRevision(value => value + 1);
        try {setToken(getSessionToken());} catch {setToken('');}
      }
    }
    window.addEventListener('pageshow', onRestore);
    return () => {
      window.removeEventListener('hashchange', readSection);
      window.removeEventListener('popstate', readSection);
      window.removeEventListener('pageshow', onRestore);
    };
  }, []);

  const expire = useCallback(() => {
    try {clearSession();} finally {setToken(''); setSelected(undefined);}
  }, []);
  const refreshOperationalData = useCallback(() => setDataRevision(value => value + 1), []);
  const refresh = () => {setSelected(undefined); setRevision(value => value + 1);};

  const loadUser = useCallback((signal: AbortSignal) => officerRequest<{user: OfficerUser}>('/api/auth/me', token!, signal), [token, revision]);
  const account = useCommandData(token ? loadUser : null, expire);
  const user = account?.data?.user;
  const canAccess = Boolean(token && !signingOut && user?.is_active && (user.role === 'officer' || user.role === 'regional_admin'));
  const loadDashboard = useCallback((signal: AbortSignal) => officerRequest<Dashboard>('/api/officer/dashboard', token!, signal), [token, revision, dataRevision]);
  const loadInsights = useCallback((signal: AbortSignal) => officerRequest<Insights>('/api/officer/insights', token!, signal), [token, revision, dataRevision]);
  const loadOrders = useCallback((signal: AbortSignal) => allQueuePages(token!, new URLSearchParams(), signal), [token, revision, dataRevision]);
  const loadDepartments = useCallback((signal: AbortSignal) => request<Department[]>('/api/departments', {signal}), [revision]);
  const summary = useCommandData(canAccess ? loadDashboard : null, expire);
  const insights = useCommandData(canAccess ? loadInsights : null, expire);
  const orders = useCommandData(canAccess ? loadOrders : null, expire);
  const departments = useCommandData(canAccess ? loadDepartments : null);
  const scope = summary?.data?.scope;
  const loadScope = useCallback((signal: AbortSignal) => jurisdictionLabel(scope!, signal), [scope]);
  const places = useCommandData(scope ? loadScope : null)?.data;
  const alerts = insights?.data?.sla_alerts;
  const selectedId = selected?.grievance_id;
  const loadCase = useCallback((signal: AbortSignal) => officerRequest<Workbench>(
    `/api/officer/grievances/${encodeURIComponent(selectedId!)}/workbench`, token!, signal,
  ), [selectedId, token, revision, dataRevision]);
  const [previewRetry, setPreviewRetry] = useState(0);
  const retryCase = useCallback((signal: AbortSignal) => loadCase(signal), [loadCase, previewRetry]);
  const detail = useCommandData(canAccess && selectedId ? retryCase : null, expire);

  useEffect(() => {
    const dismiss = (event: Event) => {
      const target = event.target;
      document.querySelectorAll<HTMLDetailsElement>('.command-top-nav details[open], details.command-accessibility[open]').forEach(menu => {
        if (target instanceof Node && !menu.contains(target)) menu.open = false;
      });
    };
    document.addEventListener('pointerdown', dismiss);
    document.addEventListener('focusin', dismiss);
    return () => {
      document.removeEventListener('pointerdown', dismiss);
      document.removeEventListener('focusin', dismiss);
    };
  }, []);

  function navigate(id: string) {
    if (window.location.hash !== `#${id}`) window.history.pushState(null, '', `#${id}`);
    setSection(id);
    setMenuOpen(false);
    requestAnimationFrame(() => heading.current?.focus());
  }

  function openQueue(nextView: QueueView = 'All grievances', nextStatus = '') {
    setQueueFilter({view: nextView, status: nextStatus});
    navigate('queue');
  }

  function selectCase(record: OfficerCase) {
    setSelected(record);
    requestAnimationFrame(() => preview.current?.focus());
  }

  async function logout() {
    setSigningOut(true);
    setLogoutError(false);
    try {
      const response = await portalFetch(API + '/api/auth/logout', {method: 'POST', headers: {Authorization: `Bearer ${token}`}, cache: 'no-store', signal: AbortSignal.timeout(15000)});
      if (!response.ok && response.status !== 401) throw new ApiError('Logout failed', response.status);
      expire();
      window.location.replace('/login');
    } catch {
      setLogoutError(true);
    } finally {
      setSigningOut(false);
    }
  }

  const counts = summary?.data?.status_counts;
  const count = (key: keyof Dashboard['status_counts']) => counts ? counts[key] ?? 0 : undefined;
  const authorizedQueue = orders?.data;
  const pendingOrders = authorizedQueue?.work_orders.filter(order => order.state !== 'COMPLETED');
  const assignedCases = new Set(authorizedQueue?.cases.filter(record => record.status === 'ASSIGNED').map(record => record.grievance_id));
  const inProgress = pendingOrders && new Set(pendingOrders.filter(order =>
    order.is_assigned && assignedCases.has(order.grievance_id),
  ).map(order => order.grievance_id)).size;
  const metrics = [
    {label: 'Assigned grievances', value: count('ASSIGNED'), Icon: ClipboardList, action: () => openQueue('All grievances', 'ASSIGNED'), tone: 'blue'},
    {label: 'In progress', value: inProgress, Icon: Wrench, action: () => navigate('work-orders'), tone: 'blue'},
    {label: 'SLA at Risk', value: alerts?.length, Icon: TriangleAlert, action: () => openQueue('SLA Alerts'), tone: 'red'},
    {label: 'Pending citizen verification', value: count('AWAITING_CITIZEN'), Icon: UserRound, action: () => openQueue('All grievances', 'AWAITING_CITIZEN'), tone: 'amber'},
    {label: 'Citizen-verified resolutions', value: count('CLOSED'), Icon: CheckCircle2, action: () => openQueue('All grievances', 'CLOSED'), tone: 'green'},
  ];
  const followUpCount = counts ? (counts.REOPENED ?? 0) + (counts.PARTIALLY_RESOLVED ?? 0) : undefined;
  const priorities = [
    {...metrics[2], label: 'SLA Alerts'},
    metrics[3],
    {label: 'Human review', value: count('HUMAN_REVIEW'), Icon: ShieldAlert, action: () => navigate('human-review')},
    {label: 'Pending work orders', value: pendingOrders?.length, Icon: BriefcaseBusiness, action: () => navigate('work-orders')},
    {label: 'Disputes and corrective actions', value: followUpCount, Icon: Gavel, action: () => openQueue('Disputes and corrective actions')},
    {label: 'Notifications', value: summary?.data?.pending_notification_count, Icon: Bell, action: () => navigate('notifications')},
  ];
  const next = [priorities[0],priorities[2],priorities[4],priorities[3]].find(item => (item.value ?? 0) > 0);
  const number = new Intl.NumberFormat(locale);
  const displayCount = (value?: number) => value === undefined ? '—' : number.format(value);
  const identity = user?.profile.display_name || user?.username;
  const assignedDepartment = departments?.data?.find(item => item.department_id === user?.department_assignment)?.department_name ?? user?.department_assignment;
  const department = assignedDepartment ? serviceLabel(assignedDepartment,locale) : undefined;
  const jurisdiction = places?.map(place => (locale !== 'en' ? place.names?.name_local : undefined) || place.names?.name_en || place.code).join(' · ');
  const title = sections.find(([id]) => id === section)?.[1] ?? 'Dashboard';

  const isDashboard = section === 'overview';
  const filter = isDashboard ? dashboardFilter : queueFilter;
  const setFilter = isDashboard ? setDashboardFilter : setQueueFilter;
  const navigationLink = (id: string, label: string, menu = false) =>
    <a key={id} href={`#${id}`} aria-current={section === id ? 'page' : undefined} onClick={event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (menu) event.currentTarget.closest('details')?.removeAttribute('open');
      if (id === 'queue') openQueue();
      else navigate(id);
    }}>{t(label)}</a>;

  return <div className="v4 officer-command" lang={locale}>
    <a className="skip-content" href="#officer-content">{t('Skip to content')}</a>
    <header>
      <div className="command-utility">
        <div>
          <details className="command-accessibility" onKeyDown={event=>{
            if(event.key==='Escape'){
              event.currentTarget.open=false;
              event.currentTarget.querySelector('summary')?.focus();
            }
          }}>
            <summary><Accessibility size={17} aria-hidden="true"/><span>{t('Accessibility')}</span></summary>
            <div>
              <Link href="/help#accessibility">{t('Accessibility')}</Link>
              <button type="button" aria-pressed={easyMode} onClick={() => setEasyMode(!easyMode)}>{t('Easy Mode')}</button>
            </div>
          </details>
          <div className="command-language"><Globe2 size={16} aria-hidden="true"/><LanguageSwitcher value={locale} onChange={setLocale}/></div>
        </div>
        {canAccess && <div>
          <button className="command-notification" type="button" onClick={() => navigate('notifications')}>
            <Bell size={17} aria-hidden="true"/><span>{t('Notifications')}</span>
            {summary?.data && <b>{displayCount(summary.data.pending_notification_count)}</b>}
          </button>
          <button className="command-mobile-account" type="button" aria-label={t('Account profile')} onClick={() => navigate('profile')}><UserRound size={18} aria-hidden="true"/></button>
          <span className="command-portal">{t('Officer Portal')}</span>
        </div>}
      </div>
      <div className="command-brand">
        <strong>NIVARAN AI</strong>
        <span className="command-brand-title">{t('Officer Command Center')}</span>
        {canAccess && <>
          <nav className="command-top-nav" aria-label={t('Officer shortcuts')}>
            {navigationLink('overview', 'Dashboard')}
            {headerGroups.map(group => <details key={group.label} data-active={group.links.includes(section)}
              onKeyDown={event => {
                if (event.key !== 'Escape') return;
                event.currentTarget.open = false;
                event.currentTarget.querySelector('summary')?.focus();
              }}>
              <summary>{t(group.label)} <ChevronDown size={14} aria-hidden="true"/></summary>
              <div>{group.links.map(id => navigationLink(id, sections.find(item => item[0] === id)![1], true))}</div>
            </details>)}
          </nav>
          <button className="command-account" type="button" aria-label={`${t('Account profile')} · ${identity}`} onClick={() => navigate('profile')}><UserRound size={20} aria-hidden="true"/><span>{identity}</span></button>
        </>}
      </div>
    </header>
    {!canAccess ? <main className="command-gate" id="officer-content" tabIndex={-1}>
      <Card title={t('Officer Command Center')} id="command-access">
        {signingOut || token === undefined || (token && !account) ? <Skeleton label={t('Verifying staff session…')}/> :
          !token ? <><p>{t('Sign in to load this workspace.')}</p><Link className="v4-button v4-button--primary" href="/login?portal=officer">{t('Sign in')}</Link></> :
          account?.error && !(account.error instanceof ApiError && account.error.status === 403)
            ? <Alert error>{t('The session could not be verified.')}<Button onClick={refresh}>{t('Retry')}</Button></Alert>
            : <Alert error>{t('This workspace requires an authorized staff account.')} <Link href="/login?portal=officer">{t('Sign in')}</Link></Alert>}
      </Card>
    </main> : <div className="command-shell">
      <aside className="command-sidebar">
        <ResponsiveNav id="account-navigation" label={t('Officer sections')} open={menuOpen} onToggle={() => setMenuOpen(!menuOpen)}
          toggleContent={<><Menu size={18} aria-hidden="true"/>{t('Workspace sections')}</>}>
          <ul>{sections.map(([id, label, Icon]) => <li key={id}>
            <a href={`#${id}`} aria-current={section === id ? 'page' : undefined} onClick={event => {
              if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
              event.preventDefault();
              navigate(id);
            }}><Icon size={17} aria-hidden="true"/>{t(label)}</a>
          </li>)}
          <li><button type="button" onClick={() => {setSignOutOpen(true); setLogoutError(false);}}><LogOut size={17} aria-hidden="true"/>{t('Logout')}</button></li></ul>
        </ResponsiveNav>
      </aside>
      <main id="officer-content" className="command-main" tabIndex={-1}>
        <div className="command-banner">
          <div><h1>{t('Officer Command Center')}</h1><p>{t('Grievance management and accountable resolution')}</p></div>
          <a href="https://commons.wikimedia.org/wiki/File:Vidhana_Soudha_(Bengaluru)_-_Panoramic_view.jpg">© iMahesh · CC BY-SA 4.0</a>
        </div>
        <div className="command-workspace">
          <div className="command-primary">
            <div className="command-welcome">
              <span className="command-avatar"><UserRound size={26} aria-hidden="true"/></span>
              <div>
                <p>{t('Welcome')}, <strong>{identity}</strong></p>
                <div><span>{department || t(user?.role === 'regional_admin' ? 'Regional administrator' : 'Officer')}</span>
                  {jurisdiction && <span>{jurisdiction}</span>}</div>
              </div>
              <div className="command-welcome-controls">
                <small>{t('Synthetic district demonstration')}</small>
                <Button onClick={refresh}><RefreshCw size={14} aria-hidden="true"/>{t('Refresh workspace')}</Button>
              </div>
            </div>
            <h2 className={isDashboard || section === 'queue' ? 'command-visually-hidden' : 'command-section-title'} id="command-section-title" ref={heading} tabIndex={-1}>{t(title)}</h2>
            {section === 'overview' && <>
              {(!summary || !orders || !insights) && <Skeleton label={t('Loading dashboard…')}/>}
              {(Boolean(summary?.error) || Boolean(orders?.error) || Boolean(insights?.error)) && <Alert error>{t('Some dashboard data could not be loaded.')}<Button onClick={refresh}>{t('Retry')}</Button></Alert>}
              {next && <Button className="command-next" variant="primary" onClick={next.action}>
                {{en:'Review next',hi:'अब जांचें',mr:'पुढे तपासा'}[locale]} · {t(next.label)} ({displayCount(next.value)}) →
              </Button>}
              <div className="command-metrics">{metrics.map(({label, value, Icon, action, tone}) => <button type="button" key={label}
                onClick={action} className="command-metric" data-tone={tone}>
                <Icon size={19} aria-hidden="true"/><span>{t(label)}</span><strong>{displayCount(value)}</strong>
              </button>)}</div>
            </>}
            {(section === 'overview' || section === 'queue') && <CommandQueue key={`${section}-${revision}-${dataRevision}`} token={token!} userId={user!.user_id}
              compact={isDashboard} view={filter.view} status={filter.status} alerts={alerts}
              onView={view => setFilter({view, status: ''})}
              onStatus={status => setFilter({...filter, status})} onSelect={selectCase} onOpen={record => {setSelected(record); navigate('case-detail');}} onExpired={expire} selectedId={selectedId}/>}
            {section === 'profile' && <Card title={t('Account profile')} id="officer-profile">
              <dl className="command-facts">
                <dt>{t('Account')}</dt><dd>{identity} ({user?.username})</dd>
                <dt>{t('Department')}</dt><dd>{department || '—'}</dd>
                <dt>{t('Jurisdiction')}</dt><dd>{jurisdiction || '—'}</dd>
              </dl>
              <LanguageSwitcher value={locale} onChange={setLocale}/>
              <Button className="command-easy" aria-pressed={easyMode} onClick={() => setEasyMode(!easyMode)}>{t('Easy Mode')}</Button>
            </Card>}
            {operationalSections.includes(section) && <OperationalWorkspace key={revision} section={section} token={token!} user={user!}
              list={orders} selected={selected} detail={detail} departments={departments?.data} jurisdiction={jurisdiction} revision={dataRevision}
              onSelect={setSelected} onSection={navigate} onExpired={expire} onChanged={refreshOperationalData}
              onRetry={() => setPreviewRetry(value => value + 1)} onListRetry={refreshOperationalData}/>}
            {!['overview', 'queue', 'profile', ...operationalSections].includes(section) && <OfficerTools key={revision} token={token!} section={section} selected={selected} workbench={detail?.data} user={user!} list={orders} departments={departments?.data} onSelect={setSelected} onSection={navigate} onExpired={expire} onCaseChanged={refreshOperationalData}/>}
          </div>
          <aside className="command-rail" aria-label={t('Case support')}>
            <Card id="priority-actions">
              <h2 id="priority-actions"><ClipboardList size={21} aria-hidden="true"/>{t('Priority Actions')}</h2>
              <ul className="command-priorities">{priorities.map(({label, value, Icon, action}) => <li key={label}>
                <button type="button" onClick={action}><Icon size={18} aria-hidden="true"/><span><strong>{displayCount(value)}</strong> {t(label)}</span><ChevronRight size={14} aria-hidden="true"/></button>
              </li>)}</ul>
            </Card>
            <div className="command-preview-panel" ref={preview} tabIndex={-1}>
              <Card title={t('Case at a Glance')} id="selected-case">
                {!selected ? <EmptyState>{t('Select a grievance to view its details.')}</EmptyState> :
                  !detail ? <Skeleton label={t('Loading case details…')}/> :
                  detail.error ? <Alert error>{t('Case details could not be loaded.')}<Button onClick={() => setPreviewRetry(value => value + 1)}>{t('Retry')}</Button></Alert> :
                  <div className="command-preview">
                    <div className="command-preview-id"><strong>{selected.grievance_id}</strong><CaseStatus status={detail.data?.status ?? selected.status}/></div>
                    <p>{caseCategory(selected, locale)}</p>
                    <div className="command-preview-locality"><MapPin size={16} aria-hidden="true"/>{protectedCase(selected) ? t('Withheld') : selected.broad_location || '—'}</div>
                    <dl className="command-facts">
                      <dt>{t('SLA deadline')}</dt><dd className={alerts?.some(alert => alert.grievance_id === selectedId) ? 'command-risk' : undefined}>{caseDate(selected.due_at, locale, true)}</dd>
                    </dl>
                    {protectedCase(selected) && <Badge tone="amber">{t('Protected')}</Badge>}
                    {detail.data?.review_status.open_dispute && <Badge tone="red">{t('Open dispute')}</Badge>}
                    {!protectedCase(selected) && <>
                      <h3>{t('Completion evidence')}</h3>
                      {detail.data?.completion_evidence.length ? <ul className="command-evidence">{detail.data.completion_evidence.map(item =>
                        <li key={item.evidence_id}><strong>{item.evidence_type}</strong> · {caseDate(item.created_at, locale)}<br/>{item.caption}</li>
                      )}</ul> : <EmptyState>{t('No completion evidence recorded.')}</EmptyState>}
                    </>}
                    <Button variant="primary" onClick={() => navigate('case-detail')}>{t('Open Case Workbench')}<ArrowRight size={15} aria-hidden="true"/></Button>
                  </div>}
              </Card>
            </div>
          </aside>
        </div>
      </main>
      <Dialog open={signOutOpen} title={t('Logout')} titleId="officer-logout" onClose={() => setSignOutOpen(false)}>
        <p>{t('End your officer session?')}</p>
        {logoutError && <Alert error>{t('Logout could not be completed. Try again.')}</Alert>}
        <div className="command-dialog-actions">
          <Button onClick={() => setSignOutOpen(false)} disabled={signingOut}>{t('Cancel')}</Button>
          <Button variant="primary" onClick={() => void logout()} disabled={signingOut}>{t(signingOut ? 'Loading…' : 'Logout')}</Button>
        </div>
      </Dialog>
    </div>}
  </div>;
}
