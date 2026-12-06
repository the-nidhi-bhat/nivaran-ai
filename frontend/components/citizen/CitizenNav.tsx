'use client';

import Link from 'next/link';
import {useEffect,useState} from 'react';
import {usePathname} from 'next/navigation';
import {Bell,FileText,Home,LogIn,LogOut,Map,UserRound,WifiOff,Search} from 'lucide-react';
import {useLocale} from '@/lib/locale-context';
import {copy} from '@/lib/i18n';
import {clearSession,getSessionToken} from '@/lib/auth';
import {API} from '@/lib/api';
import styles from './CitizenNav.module.css';

export default function CitizenNav(){
  const pathname=usePathname();
  const {locale}=useLocale();
  const t=copy(locale);
  const [signedIn,setSignedIn]=useState(false);
  useEffect(()=>{
    const sync=()=>setSignedIn(Boolean(getSessionToken()));
    sync();
    window.addEventListener('storage',sync);
    return ()=>window.removeEventListener('storage',sync);
  },[]);
  const links=[
    ['dashboard','/citizen/dashboard',Home],
    ['report','/citizen',FileText],
    ['grievances','/citizen/grievances',Search],
    ['drafts','/citizen/drafts',WifiOff],
    ['notifications','/citizen/notifications',Bell],
    ['setu','/setu',Map],
    ['profile','/citizen/profile',UserRound],
  ] as const;
  async function logout(){
    const token=getSessionToken();
    if(token){
      try{await fetch(`${API}/api/auth/logout`,{method:'POST',headers:{Authorization:`Bearer ${token}`},cache:'no-store'});}catch{}
    }
    clearSession();
    window.location.assign('/login');
  }
  return <aside className={styles.nav} aria-label={t.citizen_navigation}>
    <nav>
      {links.map(([key,href,Icon])=>{
        const active=pathname===href||(href=== '/citizen/dashboard'&&pathname?.startsWith('/citizen/dashboard'));
        return <Link key={key} href={href} aria-label={t[key]} title={t[key]} aria-current={active?'page':undefined} className={active?styles.active:undefined}><Icon size={19} aria-hidden="true"/><span>{t[key]}</span></Link>;
      })}
    </nav>
    {signedIn
      ? <button type="button" className={styles.logout} aria-label={t.logout} title={t.logout} onClick={logout}><LogOut size={19} aria-hidden="true"/><span>{t.logout}</span></button>
      : <Link href="/login"><LogIn size={19} aria-hidden="true"/><span>{t.citizen_signin}</span></Link>}
  </aside>;
}
