'use client';

import {useEffect, useRef, useState} from 'react';
import {Check, CheckCheck, Circle, Clock, History, LockKeyhole, RotateCcw, Search, ShieldCheck} from 'lucide-react';
import {API, ApiError, jsonRequest, request, type Department} from '@/lib/api';
import {citizenText, errorPhrase, langIndex, nextSteps, stages, type CitizenPhrase} from '@/lib/citizen-copy';
import {useLocale} from '@/lib/locale-context';
import {getSessionToken} from '@/lib/auth';
import {citizenRead, citizenWrite, caseId, type CitizenTracking, type DisputeReason, type FeedbackInput, type FeedbackResolution} from '@/lib/citizen-portal';
import {useCitizenPortalCopy} from '@/components/citizen/portal-copy';
import categories from '@/data/categories.json';
import {categoryName} from '@/lib/category-name';
import {trackingText} from './tracking-copy';
import styles from '../citizen/service.module.css';
import track from './tracking.module.css';
import '@/components/design-system/v4.css';
import '../public.css';

type CaseRecord = CitizenTracking;
const events: typeof stages = {
  DRAFT_CREATED:['Draft created','मसौदा बनाया गया','मसुदा तयार केला'],
  POLICY_GATE:['Category policy evaluated','श्रेणी नियम का मूल्यांकन','वर्ग नियमाचे मूल्यांकन'],
  ASSIGN_OR_ESCALATE:['Routing decision recorded','रूटिंग निर्णय दर्ज','मार्ग निर्णय नोंदवला'],
  WORK_COMPLETED:['Officer reported completion','अधिकारी ने पूर्णता दर्ज की','अधिकाऱ्याने पूर्णता नोंदवली'],
  DISPUTE:['Citizen disputed resolution','नागरिक ने समाधान पर आपत्ति','नागरिकाने निराकरणाला आक्षेप'],
  AUTO_CLOSE:['Closure permitted','समापन की अनुमति','समापनास परवानगी'],
  AUTO_CLOSE_DENIED:['Closure withheld by policy','नीति के कारण समापन रोका','धोरणामुळे समापन थांबवले'],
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
  const [choice,setChoice] = useState<FeedbackResolution|null>(null);
  const [note,setNote] = useState('');
  const [reason,setReason] = useState<DisputeReason>('other');
  const [verified,setVerified] = useState(false);
  const [notice,setNotice] = useState<'uncertain'|'stale'|{status:string}|null>(null);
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
    setNote('');
    setReason('other');
    setVerified(false);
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
  async function downloadRepair(file: NonNullable<CaseRecord['repair_files']>[number]) {
    const account = getSessionToken();
    if (!account) return;
    try {
      const response = await fetch(API + '/api/private-evidence/' + encodeURIComponent(file.evidence_id)
        + '/versions/' + file.version + '?download=true', {
        headers: {Authorization: 'Bearer ' + account}, cache: 'no-store', signal: AbortSignal.timeout(30000),
      });
      if (!response.ok) throw new ApiError('Evidence unavailable', response.status);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      const extension = {'application/pdf': 'pdf', 'image/png': 'png', 'image/jpeg': 'jpg', 'audio/wav': 'wav'}[blob.type] || 'bin';
      link.download = file.work_order_id + '-v' + file.version + '.' + extension;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 10000);
    } catch (e) {
      setError(errorPhrase(e));
    }
  }
  async function feedback() {
    if (!data || !choice || locked.current || !online || refreshNeeded || !verified) return;
    if (choice !== 'resolved' && note.trim().length < 5) return;
    locked.current=true;
    setBusy('feedback');
    setError(null);
    setNotice(null);
    try {
      const path = '/api/grievances/' + encodeURIComponent(data.grievance_id) + '/feedback';
      const account = getSessionToken();
      const workOrderId = data.resolution_contract?.latest_assertion?.work_order_id
        ?? data.work_orders?.at(-1)?.work_order_id;
      const body: FeedbackInput = {
        resolution: choice,
        note: note.trim(),
        ...(choice !== 'resolved' ? {dispute_reason: reason} : {}),
        ...(workOrderId ? {work_order_id: workOrderId} : {}),
      };
      const updated = !token.trim() && account
        ? await citizenWrite<{status:string;resolution_status?:string}>(account,path,'POST',body)
        : await request<{status:string;resolution_status?:string}>(path,jsonRequest('POST', {...body,citizen_token:token.trim()}));
      if (!updated.status) throw new Error('Missing feedback status');
      setData({...data,status:updated.status,resolution_status:updated.resolution_status ?? data.resolution_status});
      setChoice(null);
      setNote('');
      setReason('other');
      setVerified(false);
      setNotice({status:updated.status});
      try { setData(await loadCase(data.grievance_id)); }
      catch { setNotice('stale'); }
    } catch (e) {
      if (e instanceof ApiError && e.status===403) clear();
      else { setChoice(null); setVerified(false); setNotice('uncertain'); }
      setError(errorPhrase(e));
    } finally { locked.current=false; setBusy(null); }
  }
  const statusText = data && (stages[data.status]?.[index] ?? label('unknown'));
  const knownNext = data && nextSteps[data.status]?.[index];
  const category = categories.find(item=>item.category_id===data?.category_id);
  const completion = data?.audit?.filter(event=>event.action==='WORK_COMPLETED').at(-1);
  const awaiting = data?.status==='AWAITING_CITIZEN';
  const canRespond = data && ['ASSIGNED','HUMAN_REVIEW','AWAITING_CITIZEN','REOPENED','PARTIALLY_RESOLVED'].includes(data.status);
  const refreshNeeded = typeof notice === 'string';
  const contract = data?.resolution_contract;
  const workOrders = data?.work_orders ?? [];
  const latestWorkOrder = workOrders.at(-1);
  const formatDate = (value:string) => new Date(value).toLocaleString(locale,{dateStyle:'medium',timeStyle:'short'});
  const explanationRequired = choice === 'partial' || choice === 'not_resolved';
  const sendReady = Boolean(choice) && verified && (!explanationRequired || note.trim().length >= 5);

  return <main className={`${styles.page} v4 public-page`} lang={locale}>
    <header id="verification" tabIndex={-1} className={styles.intro}><p className={styles.kicker}>NIVARAN / PROOFLOCK</p><h1>{t('track')}</h1><p>{portal('Verify or track using your account. Older unowned cases require their private tracking code.')}</p></header>
    <section className={styles.panel} aria-label={t('track')}>
      <form method="post" onSubmit={event=>{event.preventDefault();void load();}}>
        <fieldset disabled={!!busy} className={track.lookup}>
          <label className={styles.field}>{t('ref')}<input autoCapitalize="characters" spellCheck={false} autoComplete="off" value={id} aria-invalid={fieldError==='invalidRef'} onChange={e=>{clear();setId(e.target.value);}} placeholder="NIV-..."/></label>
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
          <h3>{label('summary')}</h3><p className={track.summary}>{data.description}</p>
          <dl className={track.facts}>
            <div><dt>{label('category')}</dt><dd>{category?categoryName(category,locale):data.category_id}</dd></div>
            <div><dt>{t('place')}</dt><dd>{data.broad_location}</dd></div>
            <div><dt>{t('department')}</dt><dd>{departments.find(row=>row.department_id===departmentId)?.department_name || departmentId || t('pending')}</dd></div>
            {data.confirmed_at && <div><dt>{label('submitted')}</dt><dd>{formatDate(data.confirmed_at)}</dd></div>}
            {data.due_at && <div><dt>{t('due')}</dt><dd>{formatDate(data.due_at)}</dd></div>}
            {data.resolution_status && <div><dt>{portal('Resolution status')}</dt><dd>{data.resolution_status.replace(/_/g,' ')}</dd></div>}
            {data.jurisdiction_status && <div><dt>{portal('Jurisdiction')}</dt><dd>{data.jurisdiction_status}</dd></div>}
          </dl>
        </section>

        <section className={styles.panel}>
          <h2>{portal('Work-order progress')}</h2>
          {workOrders.length ? <ol className={track.timeline}>
            {workOrders.map((order,i)=><li key={order.work_order_id} className={i===workOrders.length-1?track.current:undefined}>
              <Check aria-hidden="true"/><div><small>{order.state}</small><strong>{order.work_order_id}</strong>
              <time dateTime={order.completed_at || order.created_at}>{formatDate(order.completed_at || order.created_at)}</time></div>
            </li>)}
          </ol> : <p>{portal('No work orders have been recorded for this case.')}</p>}
          {latestWorkOrder && <p>{portal('Latest work order')}: <code>{latestWorkOrder.work_order_id}</code> ({latestWorkOrder.state})</p>}
        </section>

        <section className={styles.panel}>
          <h2>{portal('Resolution evidence')}</h2>
          {contract ? <>
            <p>{portal('Required evidence')}: {contract.required_evidence_types.length ? contract.required_evidence_types.join(', ') : portal('None recorded')}</p>
            <p>{portal('Officer completion assertion')}: {contract.officer_assertion_required ? portal('Required') : portal('Not required')}</p>
            <p>{portal('Citizen verification required')}: {contract.citizen_verification_required ? portal('Yes') : portal('No')}</p>
            {contract.latest_assertion && <p>{portal('Latest completion assertion')}: <code>{contract.latest_assertion.work_order_id}</code>{contract.latest_assertion.due_at ? <> · {portal('SLA deadline')} {formatDate(contract.latest_assertion.due_at)}</> : null}</p>}
            {data.repair_evidence?.map(item => <p key={item.evidence_id}>
              <code>{item.work_order_id}</code> · {item.caption} · {formatDate(item.created_at)}
            </p>)}
            {data.repair_files?.map(file => <button key={file.evidence_id + ':' + file.version}
              onClick={() => void downloadRepair(file)}>
              {portal('Download evidence')} · {file.work_order_id} · {portal('Version')} {file.version}
            </button>)}
          </> : <p>{portal('Resolution requirements are not available for this case.')}</p>}
        </section>

        {notice && <p role="status" className={styles.note}>{typeof notice === 'string' ? label(notice) : t('feedback') + ' ' + (stages[notice.status]?.[index] ?? label('unknown'))}</p>}
        {data && error && <p role="alert" className={styles.error}>{t(error)}</p>}
        {refreshNeeded && <button disabled={!!busy||!online} onClick={load}>{label('refresh')}</button>}
        {canRespond && !refreshNeeded && <section className={track.verdict} aria-label={t('outcome')}>
          {awaiting && <><ShieldCheck size={28} aria-hidden="true"/><h2>{label('verify')}</h2><p>{label('assertion')}</p>
            {completion && <p><strong>{events.WORK_COMPLETED[index]}</strong> · <time dateTime={completion.created_at}>{formatDate(completion.created_at)}</time></p>}</>}
          {!awaiting && <><h2>{portal('Report a resolution outcome')}</h2><p>{portal('Officer completion is separate from citizen verification. Choose the outcome you actually observe.')}</p></>}
          <div className={styles.actions}>
            <button disabled={!!busy||!online} aria-pressed={choice==='resolved'} className={styles.primary} onClick={()=>setChoice('resolved')}><CheckCheck size={18}/>{label('fixed')}</button>
            <button disabled={!!busy||!online} aria-pressed={choice==='partial'} onClick={()=>setChoice('partial')}><Clock size={18}/>{portal('Partially resolved')}</button>
            <button disabled={!!busy||!online} aria-pressed={choice==='not_resolved'} onClick={()=>setChoice('not_resolved')}><RotateCcw size={18}/>{label(awaiting?'unresolved':'dispute')}</button>
          </div>
          {choice && <div className={track.confirm}><h3>{label('review')}</h3>
            <p>{choice==='resolved'?label('yesInfo'):choice==='partial'?portal('Partial resolution records corrective work and cannot be auto-closed.'):label('noInfo')}</p>
            <label className={styles.field}>{portal('Explanation')}{explanationRequired ? ' *' : ''}
              <textarea rows={3} maxLength={1000} value={note} onChange={event=>setNote(event.target.value)}/>
            </label>
            {explanationRequired && <label className={styles.field}>{portal('Dispute reason')}
              <select value={reason} onChange={event=>setReason(event.target.value as DisputeReason)}>
                <option value="incomplete_work">{portal('Incomplete work')}</option>
                <option value="issue_recurred">{portal('Issue recurred')}</option>
                <option value="wrong_location">{portal('Wrong location')}</option>
                <option value="other">{portal('Other')}</option>
              </select>
            </label>}
            <label className="citizen-check"><input type="checkbox" checked={verified} onChange={event=>setVerified(event.target.checked)}/>
              {portal('I confirm this response is accurate and reflects the actual condition.')}</label>
            {explanationRequired && note.trim().length < 5 && <p role="alert" className={styles.error}>{portal('Provide a brief explanation (at least 5 characters).')}</p>}
            <div className={styles.actions}>
              <button className={styles.primary} disabled={!!busy||!online||!sendReady} onClick={feedback}>{label(busy==='feedback'?'sending':'send')}</button>
              <button disabled={!!busy} onClick={()=>{setChoice(null);setVerified(false);setNote('');}}>{label('cancel')}</button>
            </div>
          </div>}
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
