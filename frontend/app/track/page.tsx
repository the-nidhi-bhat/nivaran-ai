'use client';

import {useEffect, useRef, useState} from 'react';
import {Check, CheckCheck, Circle, Clock, History, LockKeyhole, RotateCcw, Search, ShieldCheck} from 'lucide-react';
import {ApiError, jsonRequest, request, type Department, type Grievance} from '@/lib/api';
import {citizenText, errorPhrase, langIndex, nextSteps, stages, type CitizenPhrase} from '@/lib/citizen-copy';
import {useLocale} from '@/lib/locale-context';
import {getSessionToken} from '@/lib/auth';
import categories from '@/data/categories.json';
import {categoryName} from '@/lib/category-name';
import {trackingText} from './tracking-copy';
import styles from '../citizen/service.module.css';
import track from './tracking.module.css';

type CaseRecord = Grievance & {department_id?:string|null; confirmed_at?:string|null};
type FeedbackChoice = 'resolved'|'partial'|'not_resolved';
type EvidenceType = 'text'|'photo'|'document'|'audio'|'other';
type CitizenEvidence = {evidence_id:string;evidence_type:EvidenceType;caption:string;created_at:string};
type EvidenceState = 'loading'|'ready'|'unavailable'|null;
type PendingEvidence = {grievanceId:string;evidenceType:EvidenceType;caption:string;idempotencyKey:string};
const events: typeof stages = {
  DRAFT_CREATED:['Draft created','मसौदा बनाया गया','मसुदा तयार केला'],
  POLICY_GATE:['Category policy evaluated','श्रेणी के नियम जाँचे गए','प्रकाराचे नियम तपासले'],
  ASSIGN_OR_ESCALATE:['Routing decision recorded','विभाग या समीक्षा का निर्णय दर्ज हुआ','विभाग किंवा तपासणीचा निर्णय नोंदवला'],
  WORK_COMPLETED:['Officer reported completion','अधिकारी ने काम पूरा बताया','अधिकाऱ्यांनी काम पूर्ण झाल्याचे नोंदवले'],
  DISPUTE:['Citizen disputed resolution','नागरिक ने समाधान पर आपत्ति जताई','नागरिकाने निराकरणावर हरकत नोंदवली'],
  PARTIAL_RESOLUTION:['Citizen reported partial resolution','नागरिक ने आंशिक समाधान बताया','नागरिकाने अंशतः निराकरण नोंदवले'],
  CITIZEN_EVIDENCE_ADDED:['Citizen evidence description recorded','नागरिक का साक्ष्य विवरण दर्ज हुआ','नागरिकाचे पुराव्याचे वर्णन नोंदवले'],
  AUTO_CLOSE:['Closure permitted','नियम के अनुसार बंद','नियमानुसार बंद'],
  AUTO_CLOSE_DENIED:['Closure withheld by policy','नियम के तहत अभी बंद नहीं','नियमानुसार बंद करणे रोखले'],
};


export default function Track() {
  const {locale} = useLocale();
  const t = citizenText(locale);
  const label = trackingText(locale);
  const index = langIndex[locale];
  const [id,setId] = useState('');
  const [token,setToken] = useState('');
  const [data,setData] = useState<CaseRecord|null>(null);
  const [departments,setDepartments] = useState<Department[]>([]);
  const [evidence,setEvidence] = useState<CitizenEvidence[]>([]);
  const [evidenceState,setEvidenceState] = useState<EvidenceState>(null);
  const [evidenceType,setEvidenceType] = useState<EvidenceType>('text');
  const [evidenceCaption,setEvidenceCaption] = useState('');
  const [feedbackNote,setFeedbackNote] = useState('');
  const [error,setError] = useState<CitizenPhrase|null>(null);
  const [fieldError,setFieldError] = useState<'invalidRef'|'noToken'|null>(null);
  const [choice,setChoice] = useState<FeedbackChoice|null>(null);
  const [notice,setNotice] = useState<'feedback'|'stale'|'uncertain'|null>(null);
  const [busy,setBusy] = useState<'lookup'|'feedback'|null>(null);
  const [online,setOnline] = useState(true);
  const locked = useRef(false);
  const evidenceOperation = useRef<PendingEvidence|null>(null);
  const result = useRef<HTMLHeadingElement>(null);

  useEffect(()=>{
    const sync = ()=>setOnline(navigator.onLine);
    sync();
    window.addEventListener('online',sync);
    window.addEventListener('offline',sync);
    return ()=>{
      window.removeEventListener('online',sync);
      window.removeEventListener('offline',sync);
    };
  },[]);
  useEffect(()=>{
    const accountToken=getSessionToken();
    const ref=new URLSearchParams(window.location.search).get('ref');
    if(ref){
      setId(ref);
      if(accountToken)void load(ref);
    }
  },[]);
  const departmentId = data?.department_id;
  useEffect(()=>{
    if (!departmentId) return;
    let active = true;
    request<Department[]>('/api/departments').then(rows=>{
      if (active && Array.isArray(rows)) setDepartments(rows);
    }).catch(()=>{/* Keep the department identifier when the directory is unavailable. */});
    return ()=>{active=false;};
  },[departmentId]);
  useEffect(()=>{if (data?.grievance_id) result.current?.focus();},[data?.grievance_id]);

  function clear() {
    setData(null);
    setError(null);
    setFieldError(null);
    setNotice(null);
    setChoice(null);
    setEvidence([]);
    setEvidenceState(null);
  }
  function caseHeaders():Record<string,string> {
    const headers:Record<string,string>={};
    const accountToken=getSessionToken();
    if(accountToken)headers.Authorization=`Bearer ${accountToken}`;
    if(token.trim())headers['X-Citizen-Token']=token.trim();
    return headers;
  }
  function loadCase(ref:string) {
    return request<CaseRecord>('/api/grievances/' + encodeURIComponent(ref), {
      headers:caseHeaders(),
    });
  }
  async function loadEvidence(ref:string) {
    setEvidenceState('loading');
    try {
      const body=await request<{evidence:CitizenEvidence[]}>(`/api/grievances/${encodeURIComponent(ref)}/evidence`,{headers:caseHeaders()});
      if(!Array.isArray(body.evidence))throw new Error('Evidence response is malformed');
      setEvidence(body.evidence);
      setEvidenceState('ready');
    } catch {
      setEvidence([]);
      setEvidenceState('unavailable');
    }
  }
  async function load(reference=id) {
    if (locked.current || !online) return;
    const ref = reference.trim().toUpperCase();
    clear();
    if (!/^NIV-[A-F0-9]{10}$/.test(ref)) { setFieldError('invalidRef'); return; }
    if (!token.trim()&&!getSessionToken()) { setFieldError('noToken'); return; }
    locked.current=true;
    setBusy('lookup');
    try {
      setData(await loadCase(ref));
      await loadEvidence(ref);
    }
    catch (e) { setError(errorPhrase(e)); }
    finally { locked.current=false; setBusy(null); }
  }
  async function feedback() {
    const grievance=data;
    const verdict=choice;
    if (!grievance || verdict===null || locked.current || !online || notice==='uncertain' || notice==='stale') return;
    locked.current=true;
    setBusy('feedback');
    setError(null);
    setNotice(null);
    try {
      const accountToken=getSessionToken();
      const trackingToken=token.trim();
      const evidenceIds:string[]=[];
      const caption=evidenceCaption.trim();
      if(verdict!=='resolved'&&caption){
        let pending=evidenceOperation.current;
        if(!pending||pending.grievanceId!==grievance.grievance_id||pending.evidenceType!==evidenceType||pending.caption!==caption){
          pending={grievanceId:grievance.grievance_id,evidenceType,caption,idempotencyKey:crypto.randomUUID()};
          evidenceOperation.current=pending;
        }
        const evidenceOptions=jsonRequest('POST',{
          evidence_type:evidenceType,
          caption,
          idempotency_key:pending.idempotencyKey,
        });
        const evidenceHeaders=new Headers(evidenceOptions.headers);
        for(const [name,value] of Object.entries(caseHeaders()))evidenceHeaders.set(name,value);
        evidenceOptions.headers=evidenceHeaders;
        const added=await request<CitizenEvidence>(`/api/grievances/${encodeURIComponent(grievance.grievance_id)}/evidence`,evidenceOptions);
        evidenceIds.push(added.evidence_id);
        if(evidenceState==='ready')setEvidence(current=>current.some(item=>item.evidence_id===added.evidence_id)?current:[...current,added]);
      }
      const options=jsonRequest('POST', {
        citizen_token:trackingToken||undefined,
        resolution:verdict,
        note:verdict==='resolved'?'':feedbackNote.trim(),
        ...(evidenceIds.length?{evidence_ids:evidenceIds}:{}),
      });
      if(accountToken){
        const headers=new Headers(options.headers);
        headers.set('Authorization',`Bearer ${accountToken}`);
        options.headers=headers;
      }
      const updated = await request<{status:string}>('/api/grievances/' + encodeURIComponent(grievance.grievance_id) + '/feedback',
        options);
      if (!updated.status) throw new Error('Missing feedback status');
      setData({...grievance,status:updated.status});
      setChoice(null);
      setFeedbackNote('');
      setEvidenceCaption('');
      evidenceOperation.current=null;
      setNotice('feedback');
      try {
        setData(await loadCase(grievance.grievance_id));
        await loadEvidence(grievance.grievance_id);
      }
      catch { setNotice('stale'); }
    } catch (e) {
      if (e instanceof ApiError && e.status===403) clear();
      else { setChoice(null); setNotice('uncertain'); }
      setError(errorPhrase(e));
    } finally { locked.current=false; setBusy(null); }
  }
  const statusText = data && (stages[data.status]?.[index] ?? label('unknown'));
  const knownNext = data && nextSteps[data.status]?.[index];
  const category = categories.find(item=>item.category_id===data?.category_id);
  const completion = data?.audit?.filter(event=>event.action==='WORK_COMPLETED').at(-1);
  const awaiting = data?.status==='AWAITING_CITIZEN';
  const canDispute = data && ['ASSIGNED','HUMAN_REVIEW','AWAITING_CITIZEN'].includes(data.status);
  const refreshNeeded = notice==='uncertain' || notice==='stale';
  const formatDate = (value:string) => new Date(value).toLocaleString(locale,{dateStyle:'medium',timeStyle:'short'});

  return <main className={styles.page}>
    <header className={styles.intro}><p className={styles.kicker}>NIVARAN / PROOFLOCK</p><h1>{t('track')}</h1><p>{label('referenceHelp')}</p></header>
    <section className={styles.panel} aria-label={t('track')}>
      <form onSubmit={event=>{event.preventDefault();void load();}}>
        <fieldset disabled={!!busy} className={track.lookup}>
          <label className={styles.field}>{t('ref')}<input autoCapitalize="characters" spellCheck={false} autoComplete="off" value={id} aria-invalid={fieldError==='invalidRef'} onChange={e=>{if(e.target.value!==id){setEvidenceCaption('');setFeedbackNote('');setEvidenceType('text');evidenceOperation.current=null;setToken('');}clear();setId(e.target.value);}} placeholder="NIV-…"/></label>
          <label className={styles.field}><span><LockKeyhole size={16} aria-hidden="true"/> {t('token')}</span><input type="password" autoComplete="off" value={token} aria-invalid={fieldError==='noToken'} onChange={e=>{clear();setToken(e.target.value);}}/></label>
          <button disabled={!online} className={styles.primary}><Search size={18} aria-hidden="true"/>{label(busy==='lookup'?'loading':'lookup')}</button>
        </fieldset>
      </form>
      {fieldError && <p role="alert" className={styles.error}>{label(fieldError)}</p>}
      {!online && <p role="status" className={styles.note}>{label('offline')}</p>}
      {!data && error && <p role="alert" className={styles.error}>{t(error)}</p>}
    </section>
    {data && <div className={track.workspace}>
      <div className={track.column}>
        <section className={styles.panel}>
          <div className={track.heading}><h2 tabIndex={-1} ref={result}>{data.grievance_id}</h2><span className={styles.badge}>{statusText}</span></div>
          <h3>{label('summary')}</h3><p className={track.summary}>{data.description_redacted}</p>
          <dl className={track.facts}>
            <div><dt>{label('category')}</dt><dd>{category?categoryName(category,locale):data.category_id}</dd></div>
            <div><dt>{t('place')}</dt><dd>{data.broad_location}</dd></div>
            <div><dt>{t('department')}</dt><dd>{departments.find(row=>row.department_id===departmentId)?.department_name || departmentId || t('pending')}</dd></div>
            {data.confirmed_at && <div><dt>{label('submitted')}</dt><dd>{formatDate(data.confirmed_at)}</dd></div>}
            {data.due_at && <div><dt>{t('due')}</dt><dd>{formatDate(data.due_at)}</dd></div>}
          </dl>
        </section>
        {notice && <p role="status" className={styles.note}>{notice==='feedback'?label('feedbackRecorded')+' '+statusText:label(notice)}</p>}
        {data && error && <p role="alert" className={styles.error}>{t(error)}</p>}
        {refreshNeeded && <button disabled={!!busy||!online} onClick={()=>void load()}>{label('refresh')}</button>}
        {canDispute && !refreshNeeded && <section className={track.verdict} aria-label={t('outcome')}>
          {awaiting && <><ShieldCheck size={28} aria-hidden="true"/><h2>{label('verify')}</h2><p>{label('assertion')}</p>
            {completion && <p><strong>{events.WORK_COMPLETED[index]}</strong> · <time dateTime={completion.created_at}>{formatDate(completion.created_at)}</time></p>}</>}
          <div className={styles.actions}>
            {awaiting && <>
              <button type="button" disabled={!!busy||!online} aria-pressed={choice==='resolved'} className={styles.primary} onClick={()=>{setChoice('resolved');setEvidenceCaption('');setFeedbackNote('');}}><CheckCheck size={18}/>{label('fixed')}</button>
              <button type="button" disabled={!!busy||!online} aria-pressed={choice==='partial'} onClick={()=>setChoice('partial')}><RotateCcw size={18}/>{label('partial')}</button>
            </>}
            <button type="button" disabled={!!busy||!online} aria-pressed={choice==='not_resolved'} onClick={()=>setChoice('not_resolved')}><RotateCcw size={18}/>{label(awaiting?'unresolved':'dispute')}</button>
          </div>
          {choice!==null && <div className={track.confirm}><h3>{label('review')}</h3><p>{label(choice==='resolved'?'yesInfo':choice==='partial'?'partialInfo':'noInfo')}</p>
            {choice!=='resolved'&&<fieldset className={track.evidenceFields} disabled={!!busy}>
              <legend>{label('supportingEvidence')}</legend>
              <p>{label('evidenceMetadataOnly')}</p>
              <label>{label('evidenceType')}
                <select value={evidenceType} onChange={event=>{
                  const value=event.currentTarget.value;
                  if(value==='text'||value==='photo'||value==='document'||value==='audio'||value==='other')setEvidenceType(value);
                }}>
                  <option value="text">{label('evidenceText')}</option>
                  <option value="photo">{label('evidencePhoto')}</option>
                  <option value="document">{label('evidenceDocument')}</option>
                  <option value="audio">{label('evidenceAudio')}</option>
                  <option value="other">{label('evidenceOther')}</option>
                </select>
              </label>
              <label>{label('evidenceCaption')}
                <textarea maxLength={1000} rows={3} value={evidenceCaption} onChange={event=>setEvidenceCaption(event.target.value)}/>
              </label>
              <label>{label('feedbackNote')}
                <textarea maxLength={1000} rows={3} value={feedbackNote} onChange={event=>setFeedbackNote(event.target.value)}/>
              </label>
            </fieldset>}
            <div className={styles.actions}>
            <button type="button" className={styles.primary} disabled={!!busy||!online} onClick={feedback}>{label(busy==='feedback'?'sending':'send')}</button>
            <button type="button" disabled={!!busy} onClick={()=>setChoice(null)}>{label('cancel')}</button>
          </div></div>}
        </section>}
      </div>
      <aside className={track.history}><History aria-hidden="true"/><h2>{label('timeline')}</h2>
        <ol className={track.timeline}>
          {data.audit?.map((event,i)=><li key={event.created_at+i}><Check aria-hidden="true"/><div>
            <small>{label('recorded')}</small><strong>{events[event.action]?.[index]??label('unknown')}</strong>
            <time dateTime={event.created_at}>{formatDate(event.created_at)}</time>
            <details><summary>{t('details')}</summary><p lang="en">{event.reason}</p><code>{event.rule_code}</code></details></div></li>)}
          <li className={track.current} aria-current="step"><Clock aria-hidden="true"/><div><small>{label('current')}</small><strong>{statusText}</strong></div></li>
          {knownNext && <li className={track.upcoming}><Circle aria-hidden="true"/><div><small>{label('upcoming')}</small><p>{knownNext}</p></div></li>}
        </ol>
      </aside>
    </div>}
    {data&&<section className={`${styles.panel} ${track.evidencePanel}`} aria-labelledby="evidence-heading">
      <h2 id="evidence-heading">{label('evidence')}</h2>
      <p>{label('evidenceNotice')}</p>
      {evidenceState==='loading'&&<p role="status">{label('evidenceLoading')}</p>}
      {evidenceState==='unavailable'&&<>
        <p role="alert">{label('evidenceUnavailable')}</p>
        <button type="button" disabled={!!busy||!online} onClick={()=>void loadEvidence(data.grievance_id)}>{label('evidenceRetry')}</button>
      </>}
      {evidenceState==='ready'&&evidence.length===0&&<p>{label('evidenceEmpty')}</p>}
      {evidence.length>0&&<ul className={track.evidenceList}>{evidence.map(item=><li key={item.evidence_id} className={track.evidenceItem}>
        <strong>{label('evidenceRecorded')}</strong>
        <p>{item.evidence_type==='text'?label('evidenceText'):item.evidence_type==='photo'?label('evidencePhoto'):item.evidence_type==='document'?label('evidenceDocument'):item.evidence_type==='audio'?label('evidenceAudio'):label('evidenceOther')} · {item.caption}</p>
        <small>{label('evidenceId')}: <code>{item.evidence_id}</code> · {label('evidenceDate')}: <time dateTime={item.created_at}>{formatDate(item.created_at)}</time></small>
      </li>)}</ul>}
    </section>}
  </main>;
}
