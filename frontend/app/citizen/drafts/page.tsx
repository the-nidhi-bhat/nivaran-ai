'use client';

import Link from 'next/link';
import {useEffect,useState} from 'react';
import {API} from '@/lib/api';
import {getSessionToken} from '@/lib/auth';
import {categoryName} from '@/lib/category-name';
import {deleteDraft,listDrafts,type OfflineDraft} from '@/lib/offline';
import master from '@/data/categories.json';
import {copy} from '@/lib/i18n';
import {useLocale} from '@/lib/locale-context';
import styles from '../dashboard/dashboard.module.css';

export default function MyDrafts(){
  const {locale}=useLocale();
  const t=copy(locale);
  const [drafts,setDrafts]=useState<OfflineDraft[]>([]);
  const [error,setError]=useState('');
  const [syncError,setSyncError]=useState('');
  const [syncing,setSyncing]=useState<string|null>(null);
  const [synced,setSynced]=useState<Record<string,string>>({});
  async function reload(){
    try{setDrafts(await listDrafts());setError('');}
    catch{setError(t.drafts_storage_error);}
  }
  useEffect(()=>{void reload();},[locale]);
  async function remove(id:string){
    if(!window.confirm(t.drafts_delete_confirm))return;
    try{await deleteDraft(id);await reload();}
    catch{setError(t.drafts_delete_error);}
  }
  async function syncDraft(draft:OfflineDraft){
    const token=getSessionToken();
    if(!token){setSyncError(t.dashboard_signin);return;}
    setSyncing(draft.id);setSyncError('');
    const headers={Authorization:`Bearer ${token}`};
    try{
      const existing=await fetch(`${API}/api/setu/drafts/${encodeURIComponent(draft.id)}`,{headers,cache:'no-store'});
      if(existing.ok){
        const body=await existing.json();
        if(body.status!=='DRAFT')throw new Error(t.drafts_server_not_editable);
        setSynced(current=>({...current,[draft.id]:draft.id}));
        return;
      }
      if(existing.status===401)throw new Error(t.dashboard_signin);
      if(existing.status!==404)throw new Error(t.drafts_sync_error);
      const operation={
        operation_id:draft.id,
        draft_id:draft.id,
        action:'create',
        expected_version:0,
        fields:{description:draft.description,category_id:draft.category_id,broad_location:draft.broad_location},
      };
      const response=await fetch(`${API}/api/setu/sync`,{
        method:'POST',
        headers:{...headers,'Content-Type':'application/json'},
        body:JSON.stringify({operations:[operation]}),
        cache:'no-store',
      });
      const body=await response.json().catch(()=>({}));
      const result=body.operations?.[0];
      if(!response.ok){
        throw new Error(response.status===401?t.dashboard_signin:t.drafts_sync_error);
      }
      if(result?.state!=='accepted'||typeof result.grievance_id!=='string'){
        throw new Error(t.drafts_sync_error);
      }
      setSynced(current=>({...current,[draft.id]:draft.id}));
    }catch(caught){
      setSyncError(caught instanceof Error?caught.message:t.drafts_sync_error);
    }finally{setSyncing(null);}
  }
  return <main className={styles.page} lang={locale}>
    <header className={styles.head}><div><p className={styles.kicker}>{t.drafts_kicker}</p><h1>{t.drafts}</h1></div><Link className={styles.primary} href="/citizen">{t.dashboard_report}</Link></header>
    <p className={styles.note}>{t.drafts_local_warning}</p>
    {error&&<p role="alert" className={styles.error}>{error}</p>}
    {syncError&&<p role="alert" className={styles.error}>{syncError}</p>}
    <section className={styles.card} aria-label={t.drafts}>
      {drafts.length===0?<p className={styles.empty}>{t.drafts_empty}</p>:<div className={styles.cases}>{drafts.map(d=>{
        const category=master.find(item=>item.category_id===d.category_id);
        return <article key={d.id} className={styles.caseRow}>
          <div><strong>{category?categoryName(category,locale):t.drafts_saved_locally}</strong><span className={styles.status}>{t.drafts_saved_locally}</span></div>
          <p>{d.description}</p>
          <small>{d.broad_location} · {new Date(d.created_at).toLocaleString(locale)}</small>
          <div className={styles.draftActions}>
            {synced[d.id]?<Link className={styles.primary} href={`/citizen?setuDraftId=${encodeURIComponent(synced[d.id])}`}>{t.drafts_review_server}</Link>:<button type="button" disabled={syncing===d.id} onClick={()=>void syncDraft(d)}>{syncing===d.id?t.drafts_syncing:t.drafts_sync}</button>}
            {!synced[d.id]&&<Link className={styles.primary} href="/citizen">{t.drafts_continue}</Link>}
            <button type="button" onClick={()=>remove(d.id)}>{t.drafts_delete}</button>
          </div>
          {synced[d.id]&&<p role="status">{t.drafts_server_not_submitted}</p>}
        </article>;
      })}</div>}
    </section>
  </main>;
}
