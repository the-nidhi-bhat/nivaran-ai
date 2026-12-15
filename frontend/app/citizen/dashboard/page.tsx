'use client';

import {FilePenLine,ShieldCheck} from 'lucide-react';
import Link from 'next/link';
import {useCallback, useEffect, useState} from 'react';
import {Alert, Badge, Button, Card, EmptyState, Skeleton} from '@/components/design-system/Primitives';
import CitizenShell from '@/components/citizen/CitizenShell';
import {useCitizenPortalCopy} from '@/components/citizen/portal-copy';
import {useResource} from '@/components/account/use-resource';
import {ApiError, type Notification} from '@/lib/api';
import {citizenRead, type CitizenCase, type DashboardData} from '@/lib/citizen-portal';
import {type Account} from '@/lib/account';
import {stages, langIndex} from '@/lib/citizen-copy';

function Dashboard({token,user,expire}:{token:string;user:Account;expire:()=>void}) {
  const {t,locale,date,number} = useCitizenPortalCopy();
  const [retry,setRetry] = useState(0);
  const [page,setPage] = useState(1);
  const load = useCallback((signal:AbortSignal) => citizenRead<DashboardData>(token,'/api/citizen/dashboard',signal),[token,retry]);
  const loadDrafts = useCallback((signal:AbortSignal) => citizenRead<{cases:CitizenCase[];pagination:{pages:number}}>(
    token,`/api/citizen/grievances?status=DRAFT&limit=5&page=${page}`,signal),[token,page,retry]);
  const loadNotices = useCallback((signal:AbortSignal) => citizenRead<{notifications:Notification[]}>(
    token,'/api/notifications?channel=citizen_portal',signal),[token,retry]);
  const result = useResource(load);
  const drafts = useResource(loadDrafts);
  const notices = useResource(loadNotices);
  const unauthorized = [result,drafts,notices].some(source => source?.error instanceof ApiError && source.error.status === 401);
  useEffect(() => {if (unauthorized) expire();},[unauthorized,expire]);
  const status = (key:string) => stages[key]?.[langIndex[locale]] ?? key;
  if (!result) return <Skeleton label={t('Loading results…')}/>;
  if (!result.data || result.data.user_id !== user.user_id) return <Alert error>{t('The service could not complete the request. Try again.')} <Button onClick={() => setRetry(n=>n+1)}>{t('Retry')}</Button></Alert>;
  const data = result.data;
  const counts = data.status_counts;
  const home = [user.profile.district_code,user.profile.subdistrict_code,user.profile.locality_code].filter(Boolean).join(' / ');
  const metrics = [
    ['Open grievances',data.total_grievances - (counts.DRAFT ?? 0) - (counts.CLOSED ?? 0)],
    ['Awaiting citizen verification',counts.AWAITING_CITIZEN ?? 0],
    ['Saved server drafts',counts.DRAFT ?? 0],
  ] as const;
  const showCases = (cases:CitizenCase[]) => cases.length ? <ul className="citizen-list">{cases.map(item => <li key={item.grievance_id}>
    <strong>{item.grievance_id}</strong><Badge>{status(item.status)}</Badge>
    <span>{date(item.confirmed_at || item.created_at)}</span>
    <Link className="v4-button v4-button--secondary" href={item.status==='DRAFT'?`/citizen?draft=${item.grievance_id}`:`/track?case=${item.grievance_id}`}>
      {t(item.status==='DRAFT'?'Continue draft':'Track grievance')}
    </Link>
  </li>)}</ul> : <EmptyState>{t('No records found.')}</EmptyState>;
  return <>
    <header className="citizen-heading"><h1>{t('Citizen dashboard')}</h1><p>{t('Welcome')} · {user.profile.display_name || user.username}</p></header>
    <section className="action-desk" id="pending">
      <h2>{t('Pending actions')}</h2>
      <p>{counts.AWAITING_CITIZEN
        ? [ 'Review completed work before confirming resolution.', 'समाधान की पुष्टि से पहले पूरा काम जाँचें।', 'निराकरणाची पुष्टी करण्यापूर्वी झालेले काम तपासा.' ][langIndex[locale]]
        : counts.DRAFT ? t('Continue draft')
        : ['No work is waiting for your confirmation.', 'अभी किसी काम की पुष्टि बाकी नहीं है।', 'सध्या कोणत्याही कामाची पुष्टी बाकी नाही.'][langIndex[locale]]}</p>
      <div className="citizen-actions">
        <Link href="/citizen" className="v4-button v4-button--primary"><FilePenLine aria-hidden="true" size={18}/>{t('Report New Grievance')}</Link>
        {counts.AWAITING_CITIZEN ? <Link className="v4-button" href="/track#verification"><ShieldCheck aria-hidden="true" size={18}/>{t('Verify Resolution')}</Link> :
          <Link className="v4-button" href="/citizen/setu">{t('Setu Offline')}</Link>}
        {!!counts.DRAFT && <Link href="#drafts">{t('My Drafts')}</Link>}
      </div>
      {!!data.total_grievances && <dl className="case-totals">{metrics.map(([label,value]) =>
        <div key={label}><dt>{t(label)}</dt><dd>{number.format(value)}</dd></div>)}</dl>}
    </section>
    <Card title={t('Recent activity')} id="recent">{showCases(data.recent_grievances)}</Card>
    <Card title={t('My Drafts')} id="drafts">
      {!drafts ? <Skeleton label={t('Loading results…')}/> : !drafts.data ? <Alert error>{t('Unavailable')} <Button onClick={()=>setRetry(v=>v+1)}>{t('Retry')}</Button></Alert> :
        <>{showCases(drafts.data.cases)}{drafts.data.pagination.pages>1 && <div className="citizen-actions">
          <Button disabled={page<=1} onClick={()=>setPage(v=>v-1)}>{t('Previous')}</Button>
          <Button disabled={page>=drafts.data.pagination.pages} onClick={()=>setPage(v=>v+1)}>{t('Next')}</Button>
        </div>}</>}
    </Card>
    <Card title={t('Notifications')} id="notifications">
      {!notices ? <Skeleton label={t('Loading results…')}/> : !notices.data ? <Alert error>{t('Unavailable')} <Button onClick={()=>setRetry(v=>v+1)}>{t('Retry')}</Button></Alert> :
        !notices.data.notifications.length ? <EmptyState>{t('No records found.')}</EmptyState> : <ul className="citizen-list">
          {notices.data.notifications.slice(0,5).map(item=><li key={item.notification_id}>
            <Link href={`/track?case=${encodeURIComponent(item.grievance_id)}`}>{item.grievance_id}</Link>
            <span>{t('Updated case records')}</span><span>{date(item.created_at)}</span>
          </li>)}
        </ul>}
    </Card>
    <Card title={t('Registered residential location')} id="residence"><p>{home || t('No residential location saved.')}</p><p>{t('Account ID')} · {number.format(user.user_id)}</p>
    </Card>
  </>;
}

export default function CitizenDashboard() {
  return <CitizenShell>{member => <Dashboard {...member}/>}</CitizenShell>;
}
