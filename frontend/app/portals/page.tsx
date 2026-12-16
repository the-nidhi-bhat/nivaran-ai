'use client';

import {useEffect,useState} from 'react';
import {setSessionToken} from '@/lib/auth';
import {portals as destinations} from '@/lib/account';
import Link from 'next/link';
import {ArrowRight, UserRound, ClipboardList, Landmark, FileSearch, ArrowLeft} from 'lucide-react';
import {localized, portals} from '../home-copy';
import {useLocale} from '@/lib/locale-context';

const icons = [UserRound,ClipboardList,Landmark,FileSearch];

export default function Portals() {
  const [demo,enable]=useState(false);
  const [busy,setBusy]=useState('');
  const [error,setError]=useState(false);
  const call=(action:string,tab=crypto.randomUUID())=>fetch('/api/local-review',{method:'POST',cache:'no-store',
    headers:{'X-Review-Tab':tab,'X-Nivaran-Review':'1','X-Review-Action':action}});
  useEffect(()=>{
    if(process.env.NODE_ENV==='development' && location.origin==='http://127.0.0.1:3320')
      void call('check').then(r=>enable(r.status===204)).catch(()=>enable(false));
  },[]);
  async function launch(key:typeof portals[number][0]){
    setBusy(key);setError(false);
    try{
      const tab=crypto.randomUUID();
      const res=await call(key,tab);
      if(!res.ok)throw Error();
      const {expires}=await res.json();
      if(!Number.isFinite(expires)||expires<=Date.now())throw Error();
      sessionStorage.setItem('review-tab',tab);
      setSessionToken('local-review',expires);
      location.replace(destinations[key==='admin'?'regional_admin':key]);
    }catch{setBusy('');setError(true)}
  }
  const {locale} = useLocale();
  const l = (en:string,hi:string,mr:string)=>localized(locale,[en,hi,mr]);
  return <main className="v4 public-page role-page">
    <div className="public-wrap">
      <Link href="/" className="return-link"><ArrowLeft size={16}/>{l('Back to home','मुखपृष्ठ पर जाएँ','मुख्य पानावर जा')}</Link>
      <p className="eyeline">{l('Sign in','साइन इन','साइन इन')}</p>
      <h1>{l('Choose your portal','अपना पोर्टल चुनें','तुमचे पोर्टल निवडा')}</h1>
      {demo&&<p className="demo-label">{l('Explore Demo · Use synthetic details only','डेमो देखें · केवल काल्पनिक विवरण दें','डेमो पाहा · केवळ काल्पनिक माहिती वापरा')}</p>}
      {error&&<p role="alert">{l('Demo unavailable. Try again later.','डेमो उपलब्ध नहीं है। बाद में प्रयास करें।','डेमो उपलब्ध नाही. पुन्हा प्रयत्न करा.')}</p>}
      <div className="portal-picker">{portals.map(([key,title,task],i)=>{
        const Icon=icons[i];
        return <article className="role-card" key={key}><Link href={'/login?portal='+key}><Icon aria-hidden="true"/>
          <span><strong>{localized(locale,title)}</strong>{localized(locale,task)}<small className="demo-label">{l('Sign in','साइन इन','साइन इन')} →</small></span><ArrowRight aria-hidden="true"/></Link>
          {demo&&<button type="button" data-demo={key} disabled={!!busy} onClick={()=>launch(key)}>
            {busy===key?l('Opening…','खुल रहा है…','उघडत आहे…'):l('Launch Demo','डेमो शुरू करें','डेमो सुरू करा')} · {localized(locale,title)} <ArrowRight size={16}/>
          </button>}</article>
      })}</div>
      <p>{l('New here?','नए हैं?','नवीन आहात?')} <Link href="/register">{l('Create a citizen account','नागरिक खाता बनाएँ','नागरिक खाते तयार करा')}</Link></p>
      <p>{l('Staff accounts require an invitation from an authorized administrator.','कर्मचारी खाते केवल अधिकृत प्रशासक बनाते हैं।','कर्मचारी खाती फक्त अधिकृत प्रशासक तयार करतात.')}</p>
    </div>
  </main>
}
