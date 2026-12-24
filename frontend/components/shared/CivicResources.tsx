'use client';
import Image from 'next/image';
import {ExternalLink} from 'lucide-react';
import {useLocale} from '@/lib/locale-context';

const sources = [
 ['pgportal.gov.in','CPGRAMS','Lodge a public grievance or check its status.','लोक शिकायत दर्ज करें या स्थिति देखें।','सार्वजनिक तक्रार नोंदवा किंवा स्थिती तपासा.'],
 ['darpg.gov.in','DARPG','Read how departments handle public grievances.','विभाग शिकायतें कैसे संभालते हैं, जानें।','विभाग तक्रारी कशा हाताळतात ते जाणून घ्या.'],
 ['lgdirectory.gov.in','Local Government Directory','Find the local body for a village or town.','गाँव या शहर का स्थानीय निकाय खोजें।','गाव किंवा शहराची स्थानिक संस्था शोधा.'],
 ['www.india.gov.in','National Portal of India','Browse services by topic and department.','विषय और विभाग से सेवाएँ खोजें।','विषय व विभागानुसार सेवा शोधा.'],
 ['www.maharashtra.gov.in','Government of Maharashtra','Find state departments and announcements.','राज्य के विभाग और घोषणाएँ देखें।','राज्याचे विभाग आणि घोषणा पाहा.'],
 ['www.myscheme.gov.in','myScheme','Check eligibility for government schemes.','सरकारी योजनाओं की पात्रता देखें।','सरकारी योजनांसाठी पात्रता तपासा.'],
 ['www.digilocker.gov.in','DigiLocker','Access digital documents from participating issuers.','पंजीकृत संस्थाओं के डिजिटल दस्तावेज़ देखें।','सहभागी संस्थांची डिजिटल कागदपत्रे पाहा.'],
 ['web.umang.gov.in','UMANG','Find public services available on mobile.','मोबाइल पर उपलब्ध सेवाएँ खोजें।','मोबाइलवर उपलब्ध सेवा शोधा.'],
 ['guidelines.india.gov.in','GIGW','Read accessibility guidelines for government websites.','सरकारी वेबसाइटों के सुगम्यता दिशानिर्देश पढ़ें।','सरकारी संकेतस्थळांची सुलभता मार्गदर्शक तत्त्वे वाचा.']
];
export function CivicPhoto({name}:{name:string}){
 const {locale}=useLocale();
 return <div className="field-photo"><Image src={'/civic/'+name+'.webp'} alt="" width={960} height={480} sizes="(max-width:800px) 96vw, 560px"/>
 <a href="/civic/credits.txt" target="_blank" rel="noopener noreferrer">{{en:'Photo credits',hi:'चित्र श्रेय',mr:'छायाचित्र श्रेय'}[locale]} ↗</a></div>
}
export function CivicResources(){
 const {locale}=useLocale();
 const i={en:0,hi:1,mr:2}[locale];
 return <section className="public-wrap directory" id="resources">
 <h2>{['Public service directory','जन सेवा निर्देशिका','लोकसेवा निर्देशिका'][i]}</h2>
 <p>{['External sites open in a new tab. NIVARAN is independent and shares no case details with them.','बाहरी साइटें नए टैब में खुलती हैं। निवारण स्वतंत्र है और शिकायत साझा नहीं करता।','बाह्य संकेतस्थळे नवीन टॅबमध्ये उघडतात. निवारण स्वतंत्र आहे आणि तक्रार पाठवत नाही.'][i]}</p>
 <div>{[['city','Complaints & local bodies','शिकायतें और स्थानीय निकाय','तक्रारी व स्थानिक संस्था'],['state','Services & schemes','सेवाएँ और योजनाएँ','सेवा व योजना'],['north','Digital access','डिजिटल पहुँच','डिजिटल सुविधा']].map(([photo,...titles],n)=>
 <article key={photo}><CivicPhoto name={photo}/><h3>{titles[i]}</h3>
 {sources.slice(3*n,3*n+3).map(([domain,title,...desc])=><a key={domain} href={'https://'+domain+'/'} target="_blank" rel="noopener noreferrer"><strong>{title} <ExternalLink size={15} aria-hidden="true"/></strong><span>{desc[i]}</span></a>)}</article>)}</div></section>
}
