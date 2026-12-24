'use client';
import Image from 'next/image';
import {useEffect,useRef,useState} from 'react';
import {ChevronLeft,ChevronRight,Pause,Play,MapPin} from 'lucide-react';
import {useLocale} from '@/lib/locale-context';
import {localized} from '@/app/home-copy';

const photos=[
 ['parliament',['Parliament complex, New Delhi','संसद परिसर, नई दिल्ली','संसद परिसर, नवी दिल्ली']],
 ['vidhana',['Vidhana Soudha, Bengaluru','विधान सौधा, बेंगलुरु','विधान सौध, बंगळुरू']],
 ['bhavan',['Rashtrapati Bhavan, New Delhi','राष्ट्रपति भवन, नई दिल्ली','राष्ट्रपती भवन, नवी दिल्ली']],
 ['city',['Municipal headquarters, Mumbai','महानगरपालिका मुख्यालय, मुंबई','महापालिका मुख्यालय, मुंबई']],
 ['south',['South Block, New Delhi','साउथ ब्लॉक, नई दिल्ली','साउथ ब्लॉक, नवी दिल्ली']]
] as const;

export default function CivicGallery({compact=false}:{compact?:boolean}){
 const {locale}=useLocale();
 const label=(en:string,hi:string,mr:string)=>localized(locale,[en,hi,mr]);
 const [slide,setSlide]=useState(compact?1:0);
 const [playing,setPlaying]=useState(false);
 const [visible,setVisible]=useState(true);
 const touch=useRef<[number,number]|null>(null);
 useEffect(()=>{
   const motion=matchMedia('(prefers-reduced-motion: reduce)');
   const update=()=>setPlaying(!motion.matches);
   const visibility=()=>setVisible(!document.hidden);
   update();motion.addEventListener('change',update);document.addEventListener('visibilitychange',visibility);
   return ()=>{motion.removeEventListener('change',update);document.removeEventListener('visibilitychange',visibility)};
 },[]);
 useEffect(()=>{
   if(!playing||!visible)return;
   const timer=setTimeout(()=>setSlide((slide+1)%photos.length),7200);
   return ()=>clearTimeout(timer);
 },[playing,visible,slide]);
 const select=(index:number)=>{setPlaying(false);setSlide((index+photos.length)%photos.length)};
 return <div className={'civic-gallery'+(compact?' gallery-panel':'')} role="group"
   aria-label={label('Civic photography','नागरिक भवनों के चित्र','नागरी इमारतींची छायाचित्रे')}
   onTouchStart={e=>{touch.current=[e.touches[0].clientX,e.touches[0].clientY]}}
   onTouchEnd={e=>{if(!touch.current)return;const dx=e.changedTouches[0].clientX-touch.current[0];
     if(Math.abs(dx)>55&&Math.abs(dx)>Math.abs(e.changedTouches[0].clientY-touch.current[1]))select(slide-Math.sign(dx));touch.current=null}}>
   <div className="gallery-strip" style={{transform:'translate3d(-'+slide*100+'%,0,0)'}}>
     {photos.map(([id],i)=><div key={id}><Image src={'/civic/'+id+'.webp'} alt="" fill unoptimized priority={i===(compact?1:0)} loading={i===slide? 'eager':undefined} sizes={compact?'45vw':'100vw'}/></div>)}
   </div>
   <div className="gallery-tools">
     <span aria-live={playing?'off':'polite'}><MapPin size={14}/>{localized(locale,photos[slide][1])}</span>
     <div>
       <button type="button" aria-label={label('Previous photo','पिछला चित्र','मागील चित्र')} onClick={()=>select(slide-1)}><ChevronLeft/></button>
       {photos.map(([id,title],i)=><button type="button" className="gallery-dot" key={id} aria-label={localized(locale,title)} aria-current={i===slide} onClick={()=>select(i)}/>)}
       <button type="button" aria-label={label('Next photo','अगला चित्र','पुढील चित्र')} onClick={()=>select(slide+1)}><ChevronRight/></button>
       <button type="button" aria-label={playing?label('Pause photos','चित्र रोकें','चित्रे थांबवा'):label('Play photos','चित्र चलाएँ','चित्रे सुरू करा')} onClick={()=>setPlaying(!playing)}>{playing?<Pause/>:<Play/>}</button>
     </div>
   </div>
 </div>
}
