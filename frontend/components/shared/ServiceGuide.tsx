'use client';
import Image from 'next/image';
import Link from 'next/link';
import {useEffect,useState} from 'react';
import {useLocale} from '@/lib/locale-context';
import {guides} from '@/lib/service-guides';
import {listDrafts} from '@/lib/offline';

function DraftStatus({language}:{language:number}) {
 const [online,setOnline]=useState<boolean|null>(null);
 const [count,setCount]=useState<number|null>(null);
 const [unavailable,setUnavailable]=useState(false);
 useEffect(()=>{
   let active=true;
   const update=()=>setOnline(navigator.onLine);
   update();
   window.addEventListener('online',update);
   window.addEventListener('offline',update);
   listDrafts().then(drafts=>{if(active)setCount(drafts.length)}).catch(()=>{if(active)setUnavailable(true)});
   return ()=>{active=false;window.removeEventListener('online',update);window.removeEventListener('offline',update)};
 },[]);
 return <div className="info-row" role="status"><strong>{online===null?'…':online?['Device online','डिवाइस ऑनलाइन है','उपकरण ऑनलाइन आहे'][language]:['Device offline','डिवाइस ऑफलाइन है','उपकरण ऑफलाइन आहे'][language]}</strong>
 <span>{unavailable?['Browser storage unavailable','ब्राउज़र संग्रह उपलब्ध नहीं है','ब्राउझर साठवण उपलब्ध नाही'][language]:[ 'Drafts on this device','इस डिवाइस पर मसौदे','या उपकरणावरील मसुदे'][language]+' · '+(count??'…')}</span></div>;
}
export default function ServiceGuide({guide}:{guide:keyof typeof guides}) {
 const {locale}=useLocale();
 const i={en:0,hi:1,mr:2}[locale];
 const content=guides[guide];
 return <main className="info-page v4 public-page" lang={locale}><header className="info-hero"><small>{content.head[i]}</small><h1>{content.title[i]}</h1><p>{content.intro[i]}</p></header>
 {(guide==='about'||guide==='how-it-works')&&<figure className="civic-figure"><Image src="/civic/vidhana.webp" width={1280} height={379} sizes="(max-width: 1100px) 100vw, 1050px" alt="Vidhana Soudha, Bengaluru"/><figcaption><a href="https://commons.wikimedia.org/wiki/File:Vidhana_Soudha_(Bengaluru)_-_Panoramic_view.jpg">Vidhana Soudha · iMahesh</a> · <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a> · WebP</figcaption></figure>}
 {guide==='setu'&&<DraftStatus language={i}/>}
 <div className="info-grid">{content.rows.map(row=><section key={row[0]} id={row[0]} className="info-row"><h2>{row[i+1]}</h2><p>{row[i+4]}</p></section>)}</div>
 {guide==='how-it-works'&&<details><summary>{['Technical details','तकनीकी विवरण','तांत्रिक तपशील'][i]}</summary><p>{['FastAPI checks the private token for tracking, confirmation and feedback. SQLite stores the policy decision, work order and audit events. Case Memory and incident candidates are advisory.','FastAPI स्थिति, पुष्टि और प्रतिक्रिया के लिए निजी कोड जांचता है। SQLite नियम के फैसले, कार्यादेश और घटनाएं सहेजता है। पुराने उदाहरण और संबंधित घटनाएं केवल सुझाव हैं।','FastAPI स्थिती, पुष्टी आणि अभिप्रायासाठी खाजगी कोड तपासते. SQLite नियमाचा निर्णय, कार्यादेश आणि नोंदी साठवते. जुनी उदाहरणे आणि संबंधित घटना केवळ सूचना आहेत.'][i]}</p></details>}
  {guide==='about'&&<section className="info-row"><h2>Team VOX4RA</h2><p>{['NIVARAN is a HackFusion prototype. It has no official government affiliation.','निवारण एक हैकफ़्यूज़न प्रोटोटाइप है। इसकी कोई आधिकारिक सरकारी संबद्धता नहीं है।','निवारण हे हॅकफ्यूजन प्रात्यक्षिक आहे. त्याचा अधिकृत सरकारी संबंध नाही.'][i]}</p></section>}
 <Link className="info-cta" href={guide==='setu'?'/citizen/setu':'/citizen'}>{(guide==='setu'?['Open saved drafts','सहेजे मसौदे खोलें','जतन केलेले मसुदे उघडा']:['Open the report form','शिकायत फ़ॉर्म खोलें','तक्रार फॉर्म उघडा'])[i]}</Link></main>;
}
