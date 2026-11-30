'use client';

import {useState} from 'react';
import {CheckCheck, History, RotateCcw, Search} from 'lucide-react';
import {jsonRequest, request, type Grievance} from '@/lib/api';
import {citizenText, errorPhrase, langIndex, nextSteps, stages, type CitizenPhrase} from '@/lib/citizen-copy';
import {useLocale} from '@/lib/locale-context';
import {copy} from '@/lib/i18n';
import styles from '../citizen/service.module.css';

type CaseRecord = Grievance & {department_id?:string|null};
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
  const t = citizenText(locale);
  const index = langIndex[locale];
  const [id,setId] = useState('');
  const [token,setToken] = useState('');
  const [data,setData] = useState<CaseRecord|null>(null);
  const [error,setError] = useState<CitizenPhrase|null>(null);
  const [feedbackStatus,setFeedbackStatus] = useState('');
  const [busy,setBusy] = useState(false);

  function clear() {
    setData(null);
    setError(null);
    setFeedbackStatus('');
  }
  function loadCase(ref:string) {
    return request<CaseRecord>('/api/grievances/' + encodeURIComponent(ref), {
      headers:{'X-Citizen-Token':token.trim()}, signal:AbortSignal.timeout(15000),
    });
  }
  async function load() {
    clear();
    if (!id.trim() || !token.trim()) { setError('denied'); return; }
    setBusy(true);
    try { setData(await loadCase(id.trim())); }
    catch (e) { setError(errorPhrase(e)); }
    finally { setBusy(false); }
  }
  async function feedback(fixed:boolean) {
    if (!data || busy) return;
    setBusy(true);
    setError(null);
    setFeedbackStatus('');
    try {
      const updated = await request<{status:string}>('/api/grievances/' + encodeURIComponent(data.grievance_id) + '/feedback', {
        ...jsonRequest('POST', {citizen_token:token.trim(), fixed, note:''}), signal:AbortSignal.timeout(15000),
      });
      setFeedbackStatus(updated.status);
      setData(null);
      setData(await loadCase(data.grievance_id));
    } catch (e) { setError(errorPhrase(e)); }
    finally { setBusy(false); }
  }
  const knownNext = data && nextSteps[data.status]?.[index];
  return <main className={styles.page}>
    <header className={styles.intro}><p className={styles.kicker}>NIVARAN / PROOFLOCK</p><h1>{t('track')}</h1><p>{t('lookup')}</p></header>
    <div className={styles.grid}><section className={styles.panel}>
      <form onSubmit={event=>{event.preventDefault();load();}}><fieldset disabled={busy}>
        <label className={styles.field}>{t('ref')}<input autoCapitalize="characters" spellCheck={false} autoComplete="off" value={id} onChange={e=>{clear();setId(e.target.value);}} placeholder="NIV-…"/></label>
        <label className={styles.field}>{t('token')}<input type="password" autoComplete="off" value={token} onChange={e=>{clear();setToken(e.target.value);}}/></label>
        <div className={styles.actions}><button className={styles.primary}><Search size={18} aria-hidden="true"/>{t(busy?'wait':'search')}</button></div>
      </fieldset></form>
      {feedbackStatus && <p role="status" className={styles.note}>{t('feedback')} {stages[feedbackStatus]?.[index]??feedbackStatus}</p>}
      {error && <p role="alert" className={styles.error}>{t(error)}</p>}
      {data && <><h2 style={{marginTop:'1.75rem'}}>{data.grievance_id}</h2><p role="status" className={styles.badge}>{stages[data.status]?.[index]??data.status}</p>
        <dl className={styles.facts}>
          <dt>{copy(locale).record}</dt><dd>{data.description_redacted}</dd>
          <dt>{t('place')}</dt><dd>{data.broad_location}</dd>
          <dt>{t('department')}</dt><dd>{data.department_id || t('pending')}</dd>
          <dt>{t('due')}</dt><dd>{data.due_at ? new Date(data.due_at).toLocaleDateString(locale,{dateStyle:'long'}) : t('unavailable')}</dd>
        </dl>
        {knownNext && <div className={styles.note}><strong>{t('nextStep')}</strong><p>{knownNext}</p></div>}
        {!['DRAFT','CLOSED'].includes(data.status) && <><h3 style={{marginTop:'1rem'}}>{t('outcome')}</h3>
          <div className={styles.actions}><button disabled={busy} className={styles.primary} onClick={()=>feedback(true)}><CheckCheck size={18} aria-hidden="true"/>{t('fixed')}</button>
          <button disabled={busy} onClick={()=>feedback(false)}><RotateCcw size={18} aria-hidden="true"/>{t('unresolved')}</button></div></>}
      </>}
    </section><aside className={styles.aside}><History aria-hidden="true"/><h2>{t('history')}</h2>
      {data?.audit?.length ? <ol className={styles.timeline}>{data.audit.map((event,i)=><li key={event.created_at + i}>
        <strong>{events[event.action]?.[index]??event.action}</strong>
        <time dateTime={event.created_at}>{new Date(event.created_at).toLocaleString(locale,{dateStyle:'medium',timeStyle:'short'})}</time>
        <details><summary>{t('details')}</summary><p lang="en">{event.reason}</p><code>{event.rule_code}</code></details>
      </li>)}</ol> : <p>{data?t('historyEmpty'):t('lookup')}</p>}
    </aside></div>
  </main>;
}
