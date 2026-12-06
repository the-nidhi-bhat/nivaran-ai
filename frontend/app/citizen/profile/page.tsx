'use client';

import {useEffect,useState} from 'react';
import {API} from '@/lib/api';
import {getSessionToken} from '@/lib/auth';
import {copy,type Locale} from '@/lib/i18n';
import {useLocale} from '@/lib/locale-context';
import styles from '../dashboard/dashboard.module.css';

type UserProfile={username:string;profile?:{display_name?:string|null;preferred_language?:Locale|null}};
export default function CitizenProfile(){
  const {locale,setLocale}=useLocale();
  const t=copy(locale);
  const [profile,setProfile]=useState<UserProfile|null>(null);
  const [displayName,setDisplayName]=useState('');
  const [preferred,setPreferred]=useState<Locale>(locale);
  const [message,setMessage]=useState('');
  const [error,setError]=useState('');
  const [saving,setSaving]=useState(false);
  useEffect(()=>{setPreferred(locale);},[locale]);
  useEffect(()=>{
    let active=true;
    async function load(){
      const token=getSessionToken();
      if(!token){setError(t.profile_sign_in);return;}
      try{
        const res=await fetch(`${API}/api/auth/me`,{headers:{Authorization:`Bearer ${token}`},cache:'no-store'});
        const body=await res.json().catch(()=>({}));
        if(!res.ok)throw new Error(t.profile_load_error);
        if(active){
          const user=body.user as UserProfile;
          setProfile(user);
          setDisplayName(user.profile?.display_name||user.username||'');
        }
      }catch{if(active)setError(t.profile_load_error);}
    }
    void load();
    return ()=>{active=false;};
  },[locale]);
  async function save(event:React.FormEvent<HTMLFormElement>){
    event.preventDefault();
    setError('');setMessage('');
    const token=getSessionToken();
    if(!token){setError(t.profile_sign_in);return;}
    setSaving(true);
    try{
      const res=await fetch(`${API}/api/auth/me`,{method:'PATCH',headers:{Authorization:`Bearer ${token}`,'Content-Type':'application/json'},body:JSON.stringify({display_name:displayName.trim()||null,preferred_language:preferred}),cache:'no-store'});
      const body=await res.json().catch(()=>({}));
      if(!res.ok)throw new Error(t.profile_save_error);
      setProfile(body.user as UserProfile);
      setLocale(preferred);
      setMessage(t.profile_saved);
    }catch{setError(t.profile_save_error);}
    finally{setSaving(false);}
  }
  return <main className={styles.page} lang={locale}>
    <header className={styles.head}><div><p className={styles.kicker}>{t.dashboard_kicker}</p><h1>{t.profile_title}</h1></div></header>
    {error&&<p role="alert" className={styles.error}>{error}</p>}{message&&<p role="status" className={styles.loading}>{message}</p>}
    {profile&&<form className={styles.card} onSubmit={save}>
      <label className={styles.profileField}>{t.profile_display_name}<input value={displayName} onChange={e=>setDisplayName(e.target.value)} maxLength={100}/></label>
      <label className={styles.profileField}>{t.profile_language}<select value={preferred} onChange={e=>{const value=e.target.value;if(value==='en'||value==='hi'||value==='mr')setPreferred(value);}}><option value="en">English</option><option value="hi">हिन्दी</option><option value="mr">मराठी</option></select></label>
      <button type="submit" className={styles.primary} disabled={saving}>{saving?t.profile_saving:t.profile_save}</button>
    </form>}
  </main>;
}
