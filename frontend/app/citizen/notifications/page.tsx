'use client';

import Link from 'next/link';
import {useEffect,useState} from 'react';
import {API} from '@/lib/api';
import {getSessionToken} from '@/lib/auth';
import {copy,statusLabel} from '@/lib/i18n';
import {useLocale} from '@/lib/locale-context';
import styles from '../dashboard/dashboard.module.css';

type Notification={notification_id:string;grievance_id:string;channel:string;state:string;created_at:string};
export default function CitizenNotifications(){
  const {locale}=useLocale();
  const t=copy(locale);
  const [items,setItems]=useState<Notification[]>([]);
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(true);
  useEffect(()=>{
    let active=true;
    async function load(){
      const token=getSessionToken();
      if(!token){setError(t.dashboard_signin);setLoading(false);return;}
      try{
        const res=await fetch(`${API}/api/notifications?channel=citizen_portal`,{headers:{Authorization:`Bearer ${token}`},cache:'no-store'});
        const body=await res.json().catch(()=>({}));
        if(!res.ok){
          if(active)setError(res.status===401?t.dashboard_signin:t.notifications_error);
          return;
        }
        if(active)setItems(Array.isArray(body.notifications)?body.notifications:[]);
      }catch{if(active)setError(t.notifications_error);}
      finally{if(active)setLoading(false);}
    }
    void load();
    return ()=>{active=false;};
  },[locale]);
  return <main className={styles.page} lang={locale}>
    <header className={styles.head}><div><p className={styles.kicker}>{t.dashboard_kicker}</p><h1>{t.notifications}</h1></div></header>
    {error&&<p role="alert" className={styles.error}>{error}</p>}
    {loading&&<p role="status" className={styles.loading}>{t.notifications_loading}</p>}
    <section className={styles.card} aria-label={t.notifications}>
      {!loading&&items.length===0&&!error?<p className={styles.empty}>{t.notifications_empty}</p>:<div className={styles.cases}>{items.map(n=><Link key={n.notification_id} className={styles.caseRow} href={`/track?ref=${encodeURIComponent(n.grievance_id)}`}><div><strong>{n.grievance_id}</strong><span className={styles.status}>{statusLabel(locale,n.state)}</span></div><small>{new Date(n.created_at).toLocaleString(locale)}</small></Link>)}</div>}
    </section>
  </main>;
}
