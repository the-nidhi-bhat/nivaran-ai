'use client';

import Link from 'next/link';
import {useCallback,useEffect,useState} from 'react';
import {AlertCircle,Bell,CheckCircle2,Clock3,FileText,PlusCircle,RefreshCw,WifiOff} from 'lucide-react';
import {API} from '@/lib/api';
import {getSessionToken} from '@/lib/auth';
import {copy,statusLabel} from '@/lib/i18n';
import {useLocale} from '@/lib/locale-context';
import {listDrafts,type OfflineDraft} from '@/lib/offline';
import styles from './dashboard.module.css';

type Profile={user:{username:string;email:string;profile?:{display_name?:string|null;district_code?:string|null;subdistrict_code?:string|null;locality_code?:string|null}}};
type CaseRow={grievance_id:string;description:string;category_id:string;broad_location:string;status:string;created_at:string;due_at?:string|null;department_id?:string|null};
type Dashboard={total_grievances:number;status_counts:Record<string,number>;citizen_notifications:number;recent_grievances:CaseRow[]};
type Notification={notification_id:string;grievance_id:string;state:string;created_at:string};

export default function CitizenDashboard(){
  const {locale}=useLocale();
  const t=copy(locale);
  const [profile,setProfile]=useState<Profile|null>(null);
  const [dashboard,setDashboard]=useState<Dashboard|null>(null);
  const [notifications,setNotifications]=useState<Notification[]>([]);
  const [drafts,setDrafts]=useState<OfflineDraft[]>([]);
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(true);

  const load=useCallback(async()=>{
    setLoading(true);setError('');
    const token=getSessionToken();
    if(!token){setError(t.dashboard_signin);setLoading(false);return;}
    const headers={Authorization:`Bearer ${token}`};
    try{
      const [profileRes,dashboardRes,notificationRes]=await Promise.all([
        fetch(`${API}/api/auth/me`,{headers,cache:'no-store'}),
        fetch(`${API}/api/citizen/dashboard`,{headers,cache:'no-store'}),
        fetch(`${API}/api/notifications?channel=citizen_portal`,{headers,cache:'no-store'}),
      ]);
      for(const res of [profileRes,dashboardRes,notificationRes]){
        if(!res.ok){
          throw new Error(res.status===401?t.dashboard_signin:t.dashboard_load_error);
        }
      }
      setProfile(await profileRes.json());
      setDashboard(await dashboardRes.json());
      setNotifications((await notificationRes.json()).notifications||[]);
      setDrafts(await listDrafts());
    }catch(caught){
      setError(caught instanceof Error&&caught.message===t.dashboard_signin?t.dashboard_signin:t.dashboard_load_error);
    }finally{setLoading(false);}
  },[t]);
  useEffect(()=>{void load();},[load]);

  const count=(status:string)=>dashboard?.status_counts?.[status]||0;
  const resolved=count('CLOSED');
  const open=Math.max((dashboard?.total_grievances??0)-resolved,0);
  const pending=count('AWAITING_CITIZEN');
  const disputed=count('REOPENED');
  const partial=count('PARTIALLY_RESOLVED');
  const hasRegisteredLocation=Boolean(profile?.user.profile?.locality_code||profile?.user.profile?.subdistrict_code||profile?.user.profile?.district_code);
  const displayName=profile?.user.profile?.display_name||profile?.user.username;

  return <main className={styles.page}>
    <header className={styles.head}><div><p className={styles.kicker}>{t.dashboard_kicker}</p><h1>{t.dashboard_title}{displayName?`, ${displayName}`:''}</h1><p>{t.dashboard_subtitle}</p></div><Link className={styles.primary} href="/citizen"><PlusCircle size={18} aria-hidden="true"/>{t.dashboard_report}</Link></header>
    {error&&<p role="alert" className={styles.error}><AlertCircle size={18}/>{error}<button type="button" onClick={load}><RefreshCw size={16}/>{t.retry}</button></p>}
    {loading&&<p role="status" className={styles.loading}>{t.dashboard_loading}</p>}
    {dashboard&&<><section className={styles.metrics} aria-label={t.dashboard_summary}>
      <article><span><FileText size={19}/>{t.dashboard_total}</span><strong>{dashboard.total_grievances}</strong></article>
      <article><span><Clock3 size={19}/>{t.dashboard_open}</span><strong>{open}</strong></article>
      <article><span><CheckCircle2 size={19}/>{t.dashboard_resolved}</span><strong>{resolved}</strong></article>
      <article><span><Bell size={19}/>{t.dashboard_pending}</span><strong>{pending}</strong></article>
      <article><span><AlertCircle size={19}/>{t.dashboard_disputed}</span><strong>{disputed}</strong></article>
      <article><span><WifiOff size={19}/>{t.dashboard_drafts}</span><strong>{drafts.length}</strong></article>
    </section>
    <section className={styles.grid}>
      <article className={styles.card}>
        <div className={styles.cardHead}><h2>{t.dashboard_recent}</h2><Link href="/citizen/grievances">{t.dashboard_view_all}</Link></div>
        {dashboard.recent_grievances.length===0?<p className={styles.empty}>{t.dashboard_empty}</p>:<div className={styles.cases}>{dashboard.recent_grievances.map(caseRow=><Link key={caseRow.grievance_id} href={`/track?ref=${encodeURIComponent(caseRow.grievance_id)}`} className={styles.caseRow}><div><strong>{caseRow.grievance_id}</strong><span className={styles.status}>{statusLabel(locale,caseRow.status)}</span></div><p>{caseRow.description}</p><small>{caseRow.broad_location||t.dashboard_location_unavailable} · {caseRow.created_at?new Date(caseRow.created_at).toLocaleDateString(locale):t.dashboard_date_unavailable}</small></Link>)}</div>}
      </article>
      <aside className={styles.side}>
        <article className={styles.card}><h2>{t.dashboard_location}</h2><p>{hasRegisteredLocation?t.dashboard_location_registered:t.dashboard_location_unavailable}</p><small>{t.dashboard_location_help}</small></article>
        <article className={styles.card}><div className={styles.cardHead}><h2>{t.dashboard_notifications}</h2><span className={styles.badge}>{dashboard.citizen_notifications}</span></div>{notifications.length===0?<p className={styles.empty}>{t.dashboard_no_notifications}</p>:<ul className={styles.list}>{notifications.slice(0,5).map(n=><li key={n.notification_id}><strong>{n.grievance_id}</strong><span>{statusLabel(locale,n.state)}</span></li>)}</ul>}</article>
        <article className={styles.card}><h2>{t.dashboard_actions}</h2><p>{t.dashboard_pending}: <strong>{pending}</strong></p><p>{t.dashboard_disputed}: <strong>{disputed}</strong></p><p>{t.dashboard_partial}: <strong>{partial}</strong></p></article>
      </aside>
    </section>
    </>}
  </main>;
}
