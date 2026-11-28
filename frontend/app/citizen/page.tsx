'use client';
import {useCallback,useEffect,useState} from 'react';import Link from 'next/link';import {ArrowRight,LockKeyhole,Save,Send} from 'lucide-react';
import LanguageSwitcher from '@/components/citizen/LanguageSwitcher';import OfflineNotice from '@/components/citizen/OfflineNotice';
import {type Locale,copy,getInitialLocale,subscribeLocale} from '@/lib/i18n';import {request,jsonRequest,type Category,type DraftResponse} from '@/lib/api';import {saveDraft,listDrafts,deleteDraft,type OfflineDraft} from '@/lib/offline';
import cachedCategories from '@/data/categories.json';
import VoiceRecorder from '@/components/citizen/VoiceRecorder';
import SaathiConsent from '@/components/citizen/SaathiConsent';
export default function Citizen(){const [locale,setLocale]=useState<Locale>('en'),[categories,setCategories]=useState<Category[]>([]),[description,setDescription]=useState(''),[category,setCategory]=useState(''),[location,setLocation]=useState(''),[online,setOnline]=useState(true),[assisted,setAssisted]=useState(false),[consent,setConsent]=useState(false),[confirmConsent,setConfirmConsent]=useState(false),[result,setResult]=useState<DraftResponse|null>(null),[error,setError]=useState(''),[info,setInfo]=useState(''),[busy,setBusy]=useState(false),[stored,setStored]=useState<OfflineDraft[]>([]),[resumedId,setResumedId]=useState<string|null>(null);
useEffect(()=>{const initial=getInitialLocale();setLocale(initial);document.documentElement.lang=initial;return subscribeLocale(setLocale);},[]);
const reload=useCallback(()=>{listDrafts().then(setStored).catch(()=>{});},[]);
useEffect(()=>{setOnline(navigator.onLine);setCategories(cachedCategories);setCategory(cachedCategories[0]?.category_id||'');request<Category[]>('/api/categories').then(d=>{setCategories(d);setCategory(v=>v||d[0]?.category_id||'');}).catch(()=>setInfo('Using locally bundled category labels. Actual server confirmation needs an internet connection.'));reload();},[reload]);
const t=copy(locale);const chosen=categories.find(x=>x.category_id===category);const protectedCase=!!(chosen?.sensitive||chosen?.identity_hiding);
async function save(){setError('');setInfo('');if(protectedCase){setError('For privacy, protected complaints cannot be stored in the unencrypted offline demo. Use online assisted filing.');return;}if(!description.trim()||!category||!location.trim()){setError('Complete your complaint, category and broad locality first.');return;}try{await saveDraft({id:crypto.randomUUID(),description,category_id:category,broad_location:location,created_at:new Date().toISOString()});setInfo(t.saved);reload();}catch(e){setError(String(e));}}
async function create(){setError('');setInfo('');if(!online){setError('You are offline. Save a local draft instead.');return;}if(!consent){setError('Please confirm that you understand this is a synthetic demonstration.');return;}setBusy(true);try{const res=await request<DraftResponse>('/api/grievances',jsonRequest('POST',{description,category_id:category,broad_location:location}));setResult(res);setInfo('Server draft created. Read and confirm before routing.');}catch(e){setError(String(e));}finally{setBusy(false);}}
async function confirm(){if(!result)return;if(!confirmConsent){setError('Please read the draft and confirm the details first.');return;}setBusy(true);setError('');try{const d=await request<{status:string;policy_rule:string}>(`/api/grievances/${encodeURIComponent(result.grievance_id)}/confirm`,jsonRequest('POST',{citizen_token:result.citizen_token}));setInfo(`Confirmed! Status: ${d.status}. Policy rule: ${d.policy_rule}. Save your ID and private token to track this complaint.`);if(resumedId){await deleteDraft(resumedId);setResumedId(null);reload();}}catch(e){setError(String(e));}finally{setBusy(false);}}
function restore(d:OfflineDraft){setDescription(d.description);setCategory(d.category_id);setLocation(d.broad_location);setResult(null);setInfo('Offline draft loaded. Review, create an online server draft, then confirm.');setResumedId(d.id);}
return <main className="wrap page">
<div className="page-head"><span className="eyebrow">{t.citizen_eyebrow}</span><h1>{t.citizen_title}</h1><p>{t.citizen_subtitle}</p></div>
<div className="two-column">
<section className="card form-card">
<div className="space-between"><h2>{t.report_problem}</h2><LanguageSwitcher value={locale} onChange={setLocale}/></div>
<OfflineNotice locale={locale} onChange={setOnline}/>
<p className="micro">{t.typed_notice}</p>
<VoiceRecorder locale={locale}/>
<label className="field">{t.record}<textarea value={description} onChange={e=>setDescription(e.target.value)} placeholder={t.description_example} minLength={12} maxLength={4000} rows={5}/></label>
<label className="field">{t.category}<select value={category} onChange={e=>setCategory(e.target.value)}><option value="">{t.select_category}</option>{categories.map(c=><option key={c.category_id} value={c.category_id}>{c.category_id} — {c.subcategory}{c.sensitive?' ('+t.private_review+')':''}</option>)}</select></label>
<label className="field">{t.location}<input value={location} onChange={e=>setLocation(e.target.value)} placeholder={t.location_example} maxLength={120}/></label>
<SaathiConsent locale={locale} label={t.assistant} assisted={assisted} onChange={setAssisted}/>
<label className="checkline"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/><span>{t.consent}</span></label>
<div className="action-row"><button className="button secondary" type="button" onClick={save}><Save size={17}/> {t.save_local}</button><button disabled={busy||!online} className="button primary" type="button" onClick={create}><Send size={17}/>{busy?t.please_wait:t.create}</button></div>
{protectedCase&&<p className="warning">{t.protected_warning}</p>}{error&&<p role="alert" className="error">{error}</p>}{info&&<p role="status" className="success-note">{info}</p>}
</section>
<aside className="side-stack">
<section className="card"><div className="icon-heading"><LockKeyhole size={21}/><h2>{t.confirm_draft}</h2></div>{result?<>
<p className="micro">{t.server_draft_notice}</p><div className="ticket">{result.grievance_id}</div>
<p className="micro"><b>{t.tracking_token}</b> {t.tracking_token_notice}</p><code className="token">{result.citizen_token}</code>
<label className="checkline"><input type="checkbox" checked={confirmConsent} onChange={e=>setConfirmConsent(e.target.checked)}/><span>{t.confirm_accuracy}</span></label>
<button disabled={busy} className="button primary full" onClick={confirm}>{t.confirm_route} <ArrowRight size={17}/></button><Link className="text-link" href="/track">{t.go_tracking}</Link>
</>:<p>{t.no_draft}</p>}</section>
<section className="card"><div className="icon-heading"><Save size={21}/><h2>{t.device_drafts}</h2></div><p className="micro">{t.draft_warning}</p>{stored.length===0?<p>{t.no_offline_drafts}</p>:stored.map(d=><div className="saved-draft" key={d.id}><span>{d.description.slice(0,90)}…</span><button className="button small secondary" onClick={()=>restore(d)}>{t.resume_online}</button></div>)}</section>
</aside></div></main>}
