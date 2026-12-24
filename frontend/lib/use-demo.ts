'use client';
import {useEffect,useState} from 'react';
import {API} from './api';
export function useDemo(){
  const [enabled,setEnabled]=useState(false);
  useEffect(()=>{
    const local=(host:string)=>['localhost','127.0.0.1','[::1]'].includes(host);
    if(!local(location.hostname)||!local(new URL(API,location.href).hostname))return;
    const controller=new AbortController();
    fetch(API+'/health',{cache:'no-store',signal:controller.signal})
      .then(r=>r.ok?r.json():null)
      .then(data=>setEnabled(data?.mock_only===true && data?.dataset_scope==='SYNTHETIC_NANDED_DISTRICT'))
      .catch(()=>{});
    return ()=>controller.abort();
  },[]);
  return enabled;
}
export function citizenReturn(fallback:string){
 const next=new URLSearchParams(location.search).get('next');
 return next && ['/citizen','/citizen/grievances','/citizen/notifications','/citizen/profile','/citizen/setu','/citizen/dashboard'].includes(next)?next:fallback;
}
