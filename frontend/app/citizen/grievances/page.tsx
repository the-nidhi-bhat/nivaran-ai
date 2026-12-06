'use client';

import Link from 'next/link';
import {useEffect,useState} from 'react';
import {API} from '@/lib/api';
import {getSessionToken} from '@/lib/auth';
import {copy,statusLabel} from '@/lib/i18n';
import {useLocale} from '@/lib/locale-context';
import styles from '../dashboard/dashboard.module.css';

type CaseRow={grievance_id:string;description:string;category_id:string;broad_location:string;status:string;created_at:string;due_at?:string|null};
const statuses=['DRAFT','ASSIGNED','HUMAN_REVIEW','REOPENED','AWAITING_CITIZEN','PARTIALLY_RESOLVED','CLOSED'];

export default function MyGrievances(){
  const {locale}=useLocale();
  const t=copy(locale);
  const [cases,setCases]=useState<CaseRow[]>([]);
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(true);
  const [status,setStatus]=useState('');
  useEffect(()=>{
    let active=true;
    async function load(){
      setLoading(true);setError('');
      const token=getSessionToken();
      if(!token){setError(t.dashboard_signin);setLoading(false);return;}
      try{
        const query=status?`?status=${encodeURIComponent(status)}&limit=100`:'?limit=100';
        const res=await fetch(`${API}/api/citizen/grievances${query}`,{headers:{Authorization:`Bearer ${token}`},cache:'no-store'});
        const body=await res.json().catch(()=>({}));
        if(!res.ok){
          if(active)setError(res.status===401?t.dashboard_signin:t.grievances_error);
          return;
        }
        if(active)setCases(Array.isArray(body.cases)?body.cases:[]);
      }catch{if(active)setError(t.grievances_error);}
      finally{if(active)setLoading(false);}
    }
    void load();
    return ()=>{active=false;};
  },[status,locale]);
  return <main className={styles.page} lang={locale}>
    <header className={styles.head}><div><p className={styles.kicker}>{t.dashboard_kicker}</p><h1>{t.grievances}</h1></div><Link className={styles.primary} href="/citizen">{t.dashboard_report}</Link></header>
    <label className={styles.filter}><span>{t.grievances_status}</span><select value={status} onChange={e=>setStatus(e.target.value)}><option value="">{t.grievances_all_statuses}</option>{statuses.map(value=><option key={value} value={value}>{statusLabel(locale,value)}</option>)}</select></label>
    {error&&<p role="alert" className={styles.error}>{error}</p>}
    {loading&&<p role="status" className={styles.loading}>{t.grievances_loading}</p>}
    {!loading&&!error&&cases.length===0&&<p className={styles.empty}>{t.grievances_empty}</p>}
    {!loading&&cases.length>0&&<div className={styles.card}><div className={styles.cases}>{cases.map(row=><Link key={row.grievance_id} className={styles.caseRow} href={`/track?ref=${encodeURIComponent(row.grievance_id)}`}><div><strong>{row.grievance_id}</strong><span className={styles.status}>{statusLabel(locale,row.status)}</span></div><p>{row.description}</p><small>{row.broad_location} · {new Date(row.created_at).toLocaleDateString(locale)}</small></Link>)}</div></div>}
  </main>;
}
