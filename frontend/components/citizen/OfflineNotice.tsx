'use client';
import {useEffect,useState} from 'react';
import {type Locale,copy} from '@/lib/i18n';
export default function OfflineNotice({onChange,locale='en'}:{onChange?:(online:boolean)=>void;locale?:Locale}){
  const [online,setOnline]=useState(true);
  const t=copy(locale);
  useEffect(()=>{const update=()=>{setOnline(navigator.onLine);onChange?.(navigator.onLine);};update();window.addEventListener('online',update);window.addEventListener('offline',update);return()=>{window.removeEventListener('online',update);window.removeEventListener('offline',update);};},[onChange]);
  return <p role="status" aria-label={t.connection_status} className={`connection ${online?'connected':'disconnected'}`}>{online?t.network_online:t.network_offline}</p>;
}
