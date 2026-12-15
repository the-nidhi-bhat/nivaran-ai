'use client';

import Link from 'next/link';
import {CivicPhoto,CivicResources} from '@/components/shared/CivicResources';
import Image from 'next/image';
import {ArrowRight,ArrowUpRight,FilePenLine,FolderSearch,ShieldCheck,HandHelping,MapPin,Languages,WifiOff} from 'lucide-react';
import EasyModeHome from '@/components/citizen/EasyModeHome';
import {useCitizenPortalCopy} from '@/components/citizen/portal-copy';
import {capabilities,localized,steps,words} from './home-copy';

const shortcuts = [
  {label:'Report Grievance',href:'/citizen',icon:FilePenLine},
  {label:'Track Your Grievance',href:'/track',icon:FolderSearch},
  {label:'Verify Resolution',href:'/track#verification',icon:ShieldCheck},
  {label:'Help and Support',href:'/help',icon:HandHelping},
];
export default function Home() {
  const {t,locale,easyMode} = useCitizenPortalCopy();
  const local = (value:Parameters<typeof localized>[1])=>localized(locale,value);
  const l = (en:string,hi:string,mr:string)=>local([en,hi,mr]);
  return <main id="main-content" className="v4 public-page civic-home" lang={locale}>
    <section className="public-hero">
      <Image src="/civic/parliament.webp" fill priority sizes="100vw" alt="" />
      <div className="public-wrap">
        <div className="eyeline">{l('Independent civic prototype','स्वतंत्र नागरिक प्रोटोटाइप','स्वतंत्र नागरी प्रोटोटाइप')}</div>
        <h1>{l('Report. Resolve.','शिकायत करें। हल पाएँ।','तक्रार करा. उपाय मिळवा.')} <em>{l('Verify.','सत्यापित करें।','पडताळा.')}</em></h1>
        <p className="public-intro">{local(words.intro)}</p>
        <div className="public-actions">
          <Link className="primary-action" href="/citizen">{local(words.report)} <ArrowRight size={19}/></Link>
          <Link href="/track"><FolderSearch size={19}/> {local(words.track)}</Link>
        </div>
        <Link className="demo-entry" href="/portals">{l('Explore the four-role demo','चार भूमिकाओं का डेमो देखें','चार भूमिकांचा डेमो पाहा')} <ArrowUpRight size={16}/></Link>
      </div>
      <small className="photo-credit"><MapPin size={14}/>{l('Parliament complex, New Delhi','संसद परिसर, नई दिल्ली','संसद परिसर, नवी दिल्ली')}</small>
    </section>
    <section id="services" className="public-wrap citizen-services">
      <h2>{local(words.services)}</h2>
      {easyMode ? <EasyModeHome locale={locale}/> : <div className="service-row">
        {shortcuts.map(({label,href,icon:Icon})=><Link href={href} key={label} className="public-shortcut"><Icon aria-hidden="true"/><strong>{t(label)}</strong><ArrowUpRight aria-hidden="true" size={17}/></Link>)}
      </div>}
    </section>
    <section className="journey" id="process"><div className="public-wrap public-section">
      <h2>{local(words.how)}</h2>
      <ol className="public-steps">{steps.map(([label,detail],i)=><li key={label[0]}><span aria-hidden="true">0{i+1}</span><strong>{local(label)}</strong><p>{local(detail)}</p></li>)}</ol>
      <p className="loop-note">{l('If the repair is incomplete, explain what remains. Corrective work stays on the same case.','काम अधूरा है तो बताएं कि क्या बाकी है। सुधार उसी शिकायत में दर्ज रहता है।','काम अपूर्ण असल्यास काय बाकी आहे ते सांगा. दुरुस्ती त्याच तक्रारीत नोंदवली जाते.')}</p>
      <Link href="/how-it-works">{t('Learn How It Works')} <ArrowRight size={17}/></Link>
    </div></section>
    <section className="public-wrap public-section editorial" id="about">
      <div><div className="eyeline">NIVARAN AI</div><h2>{local(words.privacy)}</h2>
      <p>{local(words.privacyText)}</p>
      <p>{local(words.trust)}</p><CivicPhoto name="south"/>
      <details className="case-tools"><summary>{l('How officers review your case','अधिकारी शिकायत की समीक्षा कैसे करते हैं','अधिकारी तक्रार कशी तपासतात')}</summary>
        {[1,2,3,4].map(i=><p key={i}><strong>{local(capabilities[i][0])}</strong> · {local(capabilities[i][1])}</p>)}
      </details><Link href="/about">{l('About the project','परियोजना के बारे में','प्रकल्पाबद्दल')} <ArrowRight size={16}/></Link></div>
      <div>{[5,8,7].map(i=><article key={i}><h3>{local(capabilities[i][0])}</h3><p>{local(capabilities[i][1])}</p></article>)}</div>
    </section>
    <section id="learn" className="public-wrap public-section editorial">
      <div>
        <h2>{l('Civic learning centre','नागरिक शिक्षा केंद्र','नागरिक शिक्षण केंद्र')}</h2>
        <Image src="/civic/vidhana.webp" alt="" width={1280} height={379} sizes="(max-width: 800px) 95vw, 540px" style={{width:'100%',height:'auto'}}/>
        <small>Vidhana Soudha, Bengaluru · iMahesh · <a href="/civic/credits.txt">CC BY-SA 4.0</a></small>
      </div>
      <div>
        <details><summary>{l('Who handles my report?','मेरी शिकायत कौन देखता है?','माझी तक्रार कोण पाहते?')}</summary>
          <p>{l('Describe one issue and choose its location. Routing rules use the category and area. An assigned officer manages the work. Regional administrators oversee cases in their area. Auditors can inspect permitted records only.','एक समस्या और स्थान बताएं। श्रेणी और क्षेत्र के नियमों से शिकायत भेजी जाती है। अधिकारी काम संभालते हैं। क्षेत्रीय प्रशासक निगरानी करते हैं। लेखा परीक्षक केवल अनुमत रिकॉर्ड देख सकते हैं।','एक समस्या व ठिकाण सांगा. प्रकार व क्षेत्रानुसार तक्रार पाठवली जाते. नेमलेले अधिकारी काम पाहतात. प्रादेशिक प्रशासक देखरेख करतात. लेखापरीक्षक फक्त परवानगी असलेल्या नोंदी पाहू शकतात.')}</p>
        </details>
        <details><summary>{l('What should I check in an AI draft?','एआई के मसौदे में क्या जाँचें?','एआयच्या मसुद्यात काय तपासावे?')}</summary>
          <p>{l('Check the place, date and description. Remove private details and correct mistakes before confirming. AI suggestions cannot authorize work or close a case.','पुष्टि से पहले स्थान, तारीख और विवरण जाँचें। निजी जानकारी हटाएं और गलतियाँ सुधारें। एआई काम मंजूर या मामला बंद नहीं कर सकता।','पुष्टीपूर्वी ठिकाण, तारीख आणि वर्णन तपासा. खाजगी माहिती काढा व चुका सुधारा. एआय काम मंजूर किंवा प्रकरण बंद करू शकत नाही.')}</p>
        </details>
        <details><summary>{l('How do I check completed work?','पूरा हुआ काम कैसे जाँचें?','झालेले काम कसे तपासावे?')}</summary>
          <p>{l('Open tracking with your receipt. Compare the officer’s completion evidence with the actual work. If only part was fixed, select partial resolution and describe what remains. Dispute work that was not done.','रसीद से स्थिति खोलें। अधिकारी के प्रमाण की काम से तुलना करें। अधूरे काम पर आंशिक समाधान चुनें और बाकी काम लिखें। काम नहीं हुआ तो आपत्ति दर्ज करें।','पावती वापरून स्थिती पहा. अधिकाऱ्याचा पुरावा आणि काम तपासा. काम अपूर्ण असल्यास अंशतः निराकरण निवडा आणि उरलेले काम लिहा. काम झाले नसल्यास आक्षेप नोंदवा.')}</p>
          <Link href="/track">{local(words.track)}</Link>
        </details>
      </div>
    </section>
    <CivicResources/>
    <section id="help" className="support-band"><div className="public-wrap public-section editorial">
      <div><Languages size={32}/><h2>{local(words.inclusion)}</h2><p>{local(words.inclusionText)}</p><CivicPhoto name="service"/>
      <Link href="/help"><HandHelping size={18}/>{local(capabilities[7][0])}</Link><br/>
      <Link href="/setu"><WifiOff size={18}/>{local(capabilities[6][0])}</Link></div>
      <div><h2>{t('Help and Support')}</h2>
        <details><summary>{l('Do I need an account?','क्या मुझे खाता चाहिए?','मला खाते आवश्यक आहे का?')}</summary><p>{l('Sign in to file a grievance. Keep your receipt to track it.','शिकायत के लिए साइन इन करें। रसीद सँभालकर रखें।','तक्रार करण्यासाठी साइन इन करा. पावती जपून ठेवा.')}</p></details>
        <details><summary>{l('What if the issue continues?','समस्या बनी रहे तो क्या करें?','समस्या कायम राहिल्यास काय करावे?')}</summary><p>{local(steps[5][1])}</p><Link href="/track#verification">{t('Verify Resolution')}</Link></details>
        <details><summary>{l('Is this a government service?','क्या यह सरकारी सेवा है?','ही सरकारी सेवा आहे का?')}</summary><p>{local(words.demo)}</p></details>
        <Link href="/help#privacy">{l('Privacy and help','गोपनीयता और सहायता','गोपनीयता आणि मदत')}</Link>
      </div>
    </div></section>
  </main>;
}
