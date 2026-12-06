'use client';

import {useEffect, useRef, useState} from 'react';
import {Check, CheckCheck, Circle, Clock, History, LockKeyhole, RotateCcw, Search, ShieldCheck} from 'lucide-react';
import {ApiError, jsonRequest, request, type Department, type Grievance} from '@/lib/api';
import {citizenText, errorPhrase, langIndex, nextSteps, stages, type CitizenPhrase} from '@/lib/citizen-copy';
import {useLocale} from '@/lib/locale-context';
import {getSessionToken} from '@/lib/auth';
import {citizenRead, citizenWrite, caseId} from '@/lib/citizen-portal';
import {useCitizenPortalCopy} from '@/components/citizen/portal-copy';
import categories from '@/data/categories.json';
import {categoryName} from '@/lib/category-name';
import {trackingText} from './tracking-copy';
import styles from '../citizen/service.module.css';
import track from './tracking.module.css';

type CaseRecord = Grievance & {department_id?:string|null; confirmed_at?:string|null};
const events: typeof stages = {
  DRAFT_CREATED:['Draft created','मसौदा बनाया गया','मसुदा तयार केला'],
  POLICY_GATE:['Category policy evaluated','श्रेणी के नियम जाँचे गए','प्रकाराचे नियम तपासले'],
  ASSIGN_OR_ESCALATE:['Routing decision recorded','विभाग या समीक्षा का निर्णय दर्ज हुआ','विभाग किंवा तपासणीचा निर्णय नोंदवला'],
  WORK_COMPLETED:['Officer reported completion','अधिकारी ने काम पूरा बताया','अधिकाऱ्यांनी काम पूर्ण झाल्याचे नोंदवले'],
  DISPUTE:['Citizen disputed resolution','नागरिक ने समाधान पर आपत्ति जताई','नागरिकाने निराकरणावर हरकत नोंदवली'],
  AUTO_CLOSE:['Closure permitted','नियम के अनुसार बंद','नियमानुसार बंद'],
  AUTO_CLOSE_DENIED:['Closure withheld by policy','नियम के तहत अभी बंद नहीं','नियमानुसार बंद करणे रोखले'],
};


export default function Track() {
  const {locale} = useLocale();
  const {t:portal} = useCitizenPortalCopy();
  const [signedIn,setSignedIn] = useState(false);
  const t = citizenText(locale);
  const label = trackingText(locale);
  const index = langIndex[locale];
  const [id,setId] = useState('');
  const [token,setToken] = useState('');
  const [data,setData] = useState<CaseRecord|null>(null);
  const [departments,setDepartments] = useState<Department[]>([]);
  const [error,setError] = useState<CitizenPhrase|null>(null);
  const [fieldError,setFieldError] = useState<'invalidRef'|'noToken'|null>(null);
  const [choice,setChoice] = useState<boolean|null>(null);
  const [notice,setNotice] = useState<'feedback'|'stale'|'uncertain'|null>(null);
  const [busy,setBusy] = useState<'lookup'|'feedback'|null>(null);
  const [online,setOnline] = useState(true);
  const locked = useRef(false);
  const result = useRef<HTMLHeadingElement>(null);

  useEffect(()=>{
    const sync = ()=>setOnline(navigator.onLine);
    const session=getSessionToken();
    setSignedIn(Boolean(session));
    const initial = new URLSearchParams(window.location.search).get('case')?.toUpperCase() ?? '';
    if (caseId(initial)) setId(initial);
    const check = window.setInterval(() => {if(session && getSessionToken()!==session) {setSignedIn(false);setData(null);}}, 1000);
    sync();
    window.addEventListener('online',sync);
    window.addEventListener('offline',sync);
    return ()=>{
      window.removeEventListener('online',sync);
      window.removeEventListener('offline',sync);
      window.clearInterval(check);
    };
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
  }
  function loadCase(ref:string) {
    const account = getSessionToken();
    if (!token.trim() && account) return citizenRead<CaseRecord>(account,'/api/grievances/' + encodeURIComponent(ref));
    return request<CaseRecord>('/api/grievances/' + encodeURIComponent(ref), {
      headers:{'X-Citizen-Token':token.trim()},
    });
  }
  async function load() {
    if (locked.current || !online) return;
    const ref = id.trim().toUpperCase();
    clear();
    if (!/^NIV-[A-F0-9]{10}$/.test(ref)) { setFieldError('invalidRef'); return; }
    if (!token.trim() && !getSessionToken()) { setSignedIn(false); setFieldError('noToken'); return; }
    locked.current=true;
    setBusy('lookup');
    try { setData(await loadCase(ref)); }
    catch (e) { if (e instanceof ApiError && e.status === 401) setSignedIn(false); setError(errorPhrase(e)); }
    finally { locked.current=false; setBusy(null); }
  }
  async function feedback() {
    if (!data || choice===null || locked.current || !online || notice==='uncertain' || notice==='stale') return;
    locked.current=true;
    setBusy('feedback');
    setError(null);
    setNotice(null);
    try {
      const path = '/api/grievances/' + encodeURIComponent(data.grievance_id) + '/feedback';
      const account = getSessionToken();
      const updated = !token.trim() && account ? await citizenWrite<{status:string}>(account,path,'POST',{fixed:choice}) :
        await request<{status:string}>(path,jsonRequest('POST', {citizen_token:token.trim(), fixed:choice}));
      if (!updated.status) throw new Error('Missing feedback status');
      setData({...data,status:updated.status});
      setChoice(null);
      setNotice('feedback');
      try { setData(await loadCase(data.grievance_id)); }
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
    <header className={styles.intro}><p className={styles.kicker}>NIVARAN / PROOFLOCK</p><h1>{t('track')}</h1><p>{portal('Verify or track using your account. Older unowned cases require their private tracking code.')}</p></header>
    <section className={styles.panel} aria-label={t('track')}>
      <form onSubmit={event=>{event.preventDefault();void load();}}>
        <fieldset disabled={!!busy} className={track.lookup}>
          <label className={styles.field}>{t('ref')}<input autoCapitalize="characters" spellCheck={false} autoComplete="off" value={id} aria-invalid={fieldError==='invalidRef'} onChange={e=>{clear();setId(e.target.value);}} placeholder="NIV-…"/></label>
          <label className={styles.field}><span><LockKeyhole size={16} aria-hidden="true"/> {t('token')}{signedIn ? ' ('+portal('Optional for an account case')+')' : ''}</span><input type="password" autoComplete="off" value={token} aria-invalid={fieldError==='noToken'} onChange={e=>{clear();setToken(e.target.value);}}/></label>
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
        {notice && <p role="status" className={styles.note}>{notice==='feedback'?t('feedback')+' '+statusText:label(notice)}</p>}
        {data && error && <p role="alert" className={styles.error}>{t(error)}</p>}
        {refreshNeeded && <button disabled={!!busy||!online} onClick={load}>{label('refresh')}</button>}
        {canDispute && !refreshNeeded && <section className={track.verdict} aria-label={t('outcome')}>
          {awaiting && <><ShieldCheck size={28} aria-hidden="true"/><h2>{label('verify')}</h2><p>{label('assertion')}</p>
            {completion && <p><strong>{events.WORK_COMPLETED[index]}</strong> · <time dateTime={completion.created_at}>{formatDate(completion.created_at)}</time></p>}</>}
          <div className={styles.actions}>
            {awaiting && <button disabled={!!busy||!online} aria-pressed={choice===true} className={styles.primary} onClick={()=>setChoice(true)}><CheckCheck size={18}/>{label('fixed')}</button>}
            <button disabled={!!busy||!online} aria-pressed={choice===false} onClick={()=>setChoice(false)}><RotateCcw size={18}/>{label(awaiting?'unresolved':'dispute')}</button>
          </div>
          {choice!==null && <div className={track.confirm}><h3>{label('review')}</h3><p>{label(choice?'yesInfo':'noInfo')}</p><div className={styles.actions}>
            <button className={styles.primary} disabled={!!busy||!online} onClick={feedback}>{label(busy==='feedback'?'sending':'send')}</button>
            <button disabled={!!busy} onClick={()=>setChoice(null)}>{label('cancel')}</button>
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
  </main>;
}
