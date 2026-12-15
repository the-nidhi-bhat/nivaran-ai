'use client';

import {useDemo} from '@/lib/use-demo';
import Link from 'next/link';
import {ArrowRight, UserRound, ClipboardList, Landmark, FileSearch, ArrowLeft} from 'lucide-react';
import {localized, portals} from '../home-copy';
import {useLocale} from '@/lib/locale-context';

const icons = [UserRound,ClipboardList,Landmark,FileSearch];

export default function Portals() {
  const demo=useDemo();
  const {locale} = useLocale();
  const l = (en:string,hi:string,mr:string)=>localized(locale,[en,hi,mr]);
  return <main className="v4 public-page role-page">
    <div className="public-wrap">
      <Link href="/" className="return-link"><ArrowLeft size={16}/>{l('Back to home','मुखपृष्ठ पर जाएँ','मुख्य पानावर जा')}</Link>
      <p className="eyeline">{l('Sign in','साइन इन','साइन इन')}</p>
      <h1>{l('Choose your portal','अपना पोर्टल चुनें','तुमचे पोर्टल निवडा')}</h1>
      <p>{l('For a guided demo, select a role and use the demo account on the next screen.','डेमो के लिए भूमिका चुनें और अगली स्क्रीन पर डेमो खाते का उपयोग करें।','डेमोसाठी भूमिका निवडा आणि पुढील स्क्रीनवर डेमो खाते वापरा.')}</p>
      <div className="portal-picker">{portals.map(([key,title,task],i)=>{
        const Icon=icons[i];
        return <Link key={key} href={'/login?portal='+key}><Icon aria-hidden="true"/>
          <span><strong>{localized(locale,title)}</strong>{localized(locale,task)}{demo&&<small className="demo-label">{l('Explore demo','डेमो देखें','डेमो पाहा')} →</small>}</span><ArrowRight aria-hidden="true"/></Link>
      })}</div>
      <p>{l('New here?','नए हैं?','नवीन आहात?')} <Link href="/register">{l('Create a citizen account','नागरिक खाता बनाएँ','नागरिक खाते तयार करा')}</Link></p>
      <p>{l('Staff accounts require an invitation from an authorized administrator.','कर्मचारी खाते केवल अधिकृत प्रशासक बनाते हैं।','कर्मचारी खाती फक्त अधिकृत प्रशासक तयार करतात.')}</p>
    </div>
  </main>
}
