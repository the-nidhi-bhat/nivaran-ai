'use client';
import {useEffect,useState} from 'react';
export default function OfflineNotice({onChange}:{onChange?:(online:boolean)=>void}){
  const [online,setOnline]=useState(true);
  useEffect(()=>{const update=()=>{setOnline(navigator.onLine);onChange?.(navigator.onLine);};update();window.addEventListener('online',update);window.addEventListener('offline',update);return()=>{window.removeEventListener('online',update);window.removeEventListener('offline',update);};},[onChange]);
  return <p role="status" className={`connection ${online?'connected':'disconnected'}`}>{online?'● Online — server availability is checked when submitting':'○ Offline — local draft only. Not submitted to any department.'}</p>;
}
