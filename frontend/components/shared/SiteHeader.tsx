'use client';
import Link from 'next/link';
import {usePathname} from 'next/navigation';
import {useEffect,useState} from 'react';
import {ShieldCheck, Menu, Check} from 'lucide-react';
import {useLocale} from '@/lib/locale-context';
import LanguageSwitcher from '@/components/citizen/LanguageSwitcher';

const labels = {
 en: ['Home','Report','Track','How it works','Help','About','Sign in','Sign up','Easy Mode','Menu','Skip to content','Demonstration','Privacy','Accessibility'],
 hi: ['मुखपृष्ठ','शिकायत करें','स्थिति देखें','प्रक्रिया','मदद','परिचय','साइन इन','पंजीकरण','आसान मोड','मेन्यू','मुख्य सामग्री पर जाएं','प्रदर्शन','गोपनीयता','सुलभता'],
 mr: ['मुख्य पान','तक्रार करा','स्थिती पाहा','कार्यपद्धती','मदत','परिचय','साइन इन','नोंदणी','सोपे पर्याय','मेनू','मुख्य मजकुराकडे जा','प्रात्यक्षिक','गोपनीयता','सुलभता'],
};
const paths = ['/','/#services','/#process','/#about','/#learn','/#help'];
export default function SiteHeader() {
 const {locale,setLocale,easyMode,setEasyMode} = useLocale();
 const [expanded,setExpanded] = useState(false);
 const pathname = usePathname();
 const [active,setActive]=useState('/');
 useEffect(()=>{
   setExpanded(false);
   if(pathname!=='/')return;
   const sync=()=>{
     const target=document.getElementById(location.hash.slice(1));
     const atEnd=window.scrollY+innerHeight>=document.documentElement.scrollHeight-2;
     const current=paths.slice(1).filter(path=>{
       const section=document.getElementById(path.slice(2));
       return section && section.getBoundingClientRect().top<=parseFloat(getComputedStyle(section).scrollMarginTop)+8;
     }).pop();
     setActive(atEnd && target && target.getBoundingClientRect().top>=0 && target.getBoundingClientRect().top<innerHeight ? '/'+location.hash : atEnd?'/#help':current||'/');
   };
   sync();
   window.addEventListener('scroll',sync,{passive:true});
   window.addEventListener('resize',sync);
   window.addEventListener('hashchange',sync);
   return ()=>{
     window.removeEventListener('scroll',sync);
     window.removeEventListener('resize',sync);
     window.removeEventListener('hashchange',sync);
   };
 },[pathname]);
 const t = labels[locale];
 const navigation=[t[0],{en:'Services',hi:'सेवाएँ',mr:'सेवा'}[locale],t[3],t[5],{en:'Learning',hi:'सीखें',mr:'शिका'}[locale],t[4]];
 return <header className="service-header" onKeyDown={event=>{
   if(event.key==='Escape' && expanded){setExpanded(false);event.currentTarget.querySelector<HTMLButtonElement>('.service-menu')?.focus();}
 }}>
   <a className="skip-content" href="#service-content">{t[10]}</a>
   <div className="service-bar">
     <Link href="/" aria-label={'NIVARAN AI · '+t[0]} className="service-brand"><ShieldCheck aria-hidden="true"/> NIVARAN <small>AI</small></Link>
     <div className="service-access"><Link href="/portals">{t[6]}</Link><Link href="/register">{t[7]}</Link></div>
     <div className="service-tools"><LanguageSwitcher value={locale} onChange={setLocale}/><button aria-pressed={easyMode} onClick={()=>setEasyMode(!easyMode)}><span aria-hidden="true" className="easy-switch"><i>{easyMode&&<Check size={12}/>}</i></span>{t[8]}</button>
     <button className="service-menu" aria-expanded={expanded} aria-controls="public-navigation" onClick={()=>setExpanded(!expanded)}><Menu size={18}/>{t[9]}</button></div>
   </div>
   <nav id="public-navigation" className={'service-links'+(expanded?' expanded':'')} aria-label={t[9]}>
     {paths.map((path,i)=><a key={path} href={path} onClick={event=>{
       if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey||event.button!==0)return;
       setExpanded(false);
       if(pathname!=='/')return;
       event.preventDefault();
       if(location.hash!==path.slice(1))history.pushState(null,'',path);
       setActive(path);
       requestAnimationFrame(()=>{
         if(i)document.getElementById(path.slice(2))?.scrollIntoView();
         else window.scrollTo(0,0);
       });
     }} aria-current={pathname==='/'&&active===path?(i?'location':'page'):undefined}>{navigation[i]}</a>)}
   </nav>
 </header>;
}
export function SiteFooter() {
 const {locale} = useLocale();
 const t=labels[locale];
 return <footer className="service-footer"><strong>NIVARAN AI · HackFusion 4.0</strong><span>{locale==='en'?'Independent prototype · No government affiliation':locale==='hi'?'स्वतंत्र प्रोटोटाइप · सरकार से संबद्ध नहीं':'स्वतंत्र प्रोटोटाइप · शासनाशी संलग्न नाही'}</span><Link href="/help#accessibility">{t[13]}</Link><Link href="/help#privacy">{t[12]}</Link><Link href="/#resources">{{en:'Public services',hi:'जन सेवाएँ',mr:'लोकसेवा'}[locale]}</Link><Link href="/about">{t[5]}</Link><Link href="/help">{t[4]}</Link></footer>;
}
