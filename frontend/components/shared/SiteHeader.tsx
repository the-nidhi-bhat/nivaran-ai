'use client';
import Link from 'next/link';
import {usePathname} from 'next/navigation';
import {useState} from 'react';
import {ShieldCheck, Menu, HandHelping} from 'lucide-react';
import {useLocale} from '@/lib/locale-context';
import LanguageSwitcher from '@/components/citizen/LanguageSwitcher';

const labels = {
 en: ['Home','Report','Track','How it works','Help','About','Sign in','Sign up','Easy Mode','Menu','Skip to content','Demonstration','Privacy','Accessibility'],
 hi: ['मुखपृष्ठ','शिकायत करें','स्थिति देखें','प्रक्रिया','मदद','परिचय','साइन इन','पंजीकरण','आसान मोड','मेन्यू','मुख्य सामग्री पर जाएं','प्रदर्शन','गोपनीयता','सुलभता'],
 mr: ['मुख्य पान','तक्रार करा','स्थिती पाहा','कार्यपद्धती','मदत','परिचय','साइन इन','नोंदणी','सोपे पर्याय','मेनू','मुख्य मजकुराकडे जा','प्रात्यक्षिक','गोपनीयता','सुलभता'],
};
const paths = ['/','/citizen','/track','/how-it-works','/help','/about','/login','/register'];
export default function SiteHeader() {
 const {locale,setLocale,easyMode,setEasyMode} = useLocale();
 const [expanded,setExpanded] = useState(false);
 const pathname = usePathname();
 const t = labels[locale];
 return <header className="service-header">
   <a className="skip-content" href="#service-content">{t[10]}</a>
   <div className="service-bar">
     <Link href="/" aria-label={'NIVARAN AI · '+t[0]} className="service-brand"><ShieldCheck aria-hidden="true"/> NIVARAN <small>AI</small></Link>
     <span className="service-demo">{t[11]}</span>
     <div className="service-tools"><LanguageSwitcher value={locale} onChange={setLocale}/><button aria-pressed={easyMode} onClick={()=>setEasyMode(!easyMode)}><HandHelping size={18}/>{t[8]}</button>
     <button className="service-menu" aria-expanded={expanded} aria-controls="public-navigation" onClick={()=>setExpanded(!expanded)}><Menu size={18}/>{t[9]}</button></div>
   </div>
   <nav id="public-navigation" className={'service-links'+(expanded?' expanded':'')} aria-label={t[9]}>
     {paths.map((path,i)=><Link key={path} href={path} onClick={()=>setExpanded(false)} aria-current={pathname===path?'page':undefined}>{t[i]}</Link>)}
   </nav>
 </header>;
}
export function SiteFooter() {
 const {locale} = useLocale();
 const t=labels[locale];
 return <footer className="service-footer"><strong>NIVARAN AI · HackFusion 4.0</strong><span>{t[11]} · SGGSIE&T Nanded</span><Link href="/help#accessibility">{t[13]}</Link><Link href="/help#privacy">{t[12]}</Link><Link href="/about">{t[5]}</Link></footer>;
}
