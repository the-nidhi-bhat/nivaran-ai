'use client';

import {useEffect, useRef, useState} from 'react';
import Link from 'next/link';
import {FileText, Mic, Save, ShieldCheck} from 'lucide-react';
import OfflineNotice from '@/components/citizen/OfflineNotice';
import SaathiConsent from '@/components/citizen/SaathiConsent';
import VoiceRecorder from '@/components/citizen/VoiceRecorder';
import master from '@/data/categories.json';
import {ApiError, jsonRequest, postIntakeClarify, postIntakeDraft, request, type Category, type DraftResponse, type IntakeDraftResponse} from '@/lib/api';
import {citizenText, errorPhrase, langIndex, nextSteps, stages, type CitizenPhrase} from '@/lib/citizen-copy';
import {categoryName} from '@/lib/category-name';
import {copy} from '@/lib/i18n';
import {useLocale} from '@/lib/locale-context';
import {getSessionToken} from '@/lib/auth';
import {deleteDraft, listDrafts, saveDraft, type OfflineDraft} from '@/lib/offline';
import styles from './service.module.css';

type SetuDraftRecord={grievance_id:string;description:string;category_id:string;broad_location:string;status:string};

function withAccountAuthorization(options:RequestInit):RequestInit{
  const token=getSessionToken();
  if(!token)return options;
  const headers=new Headers(options.headers);
  headers.set('Authorization',`Bearer ${token}`);
  return {...options,headers};
}

export default function Citizen() {
  const {locale,easyMode} = useLocale();
  const t = citizenText(locale);
  const labels = copy(locale);
  const [categories, setCategories] = useState<Category[]>(master);
  const [cached, setCached] = useState(false);
  const [description, setDescription] = useState('');
  const [category, setCategory] = useState('');
  const [location, setLocation] = useState('');
  const [online, setOnline] = useState(true);
  const [assisted, setAssisted] = useState(false);
  const [consent, setConsent] = useState(false);
  const [step, setStep] = useState(0);
  const [draft, setDraft] = useState<DraftResponse|null>(null);
  const [status, setStatus] = useState('');
  const [error, setError] = useState<CitizenPhrase|null>(null);
  const [notice, setNotice] = useState<CitizenPhrase|null>(null);
  const [busy, setBusy] = useState(false);
  const [stored, setStored] = useState<OfflineDraft[]>([]);
  const [localId, setLocalId] = useState<string|null>(null);
  const [setuDraftId, setSetuDraftId] = useState<string|null>(null);
  const [requestId, setRequestId] = useState<string>('');
  const [requestSecret, setRequestSecret] = useState<string>('');
  const [voiceOpen, setVoiceOpen] = useState(false);
  const [intake, setIntake] = useState<IntakeDraftResponse|null>(null);
  const [intakeBusy, setIntakeBusy] = useState(false);
  const [intakeError, setIntakeError] = useState<CitizenPhrase|null>(null);
  const [clarification, setClarification] = useState('');
  const [clarifyBusy, setClarifyBusy] = useState(false);
  const intakeAbortRef = useRef<AbortController | null>(null);
  const panel = useRef<HTMLHeadingElement>(null);
  const previousStep = useRef(step);
  const sending = useRef(false);

  useEffect(() => {
    setRequestId(id => id || crypto.randomUUID());
    setRequestSecret(s => s || crypto.randomUUID());
    const controller = new AbortController();
    request<Category[]>('/api/categories', {signal:controller.signal}).then(items => {
      if (Array.isArray(items) && items.length) setCategories(items);
      else setCached(true);
    }).catch(() => {
      if (!controller.signal.aborted) setCached(true);
    });
    listDrafts().then(setStored).catch(() => setNotice('storage'));
    const showRecorder = () => { if (window.location.hash === '#voice-reporting') setVoiceOpen(true); };
    showRecorder();
    window.addEventListener('hashchange', showRecorder);
    return () => { controller.abort(); window.removeEventListener('hashchange', showRecorder); };
  }, []);
  useEffect(()=>{
    const draftId=new URLSearchParams(window.location.search).get('setuDraftId');
    if(!draftId)return;
    const token=getSessionToken();
    if(!token){setError('accountRequired');return;}
    setBusy(true);
    request<SetuDraftRecord>(`/api/setu/drafts/${encodeURIComponent(draftId)}`,{headers:{Authorization:`Bearer ${token}`}})
      .then(record=>{
        setDescription(record.description);
        setCategory(record.category_id);
        setLocation(record.broad_location);
        setLocalId(draftId);
        setSetuDraftId(draftId);
        setDraft({grievance_id:record.grievance_id,citizen_token:'',status:record.status,next_step:''});
        setStep(1);
      })
      .catch(()=>setError('setuLoadError'))
      .finally(()=>setBusy(false));
  },[]);
  useEffect(() => {
    if (previousStep.current !== step) panel.current?.focus();
    previousStep.current = step;
  }, [step]);
  const chosen = categories.find(item => item.category_id === category);
  const protectedCase = Boolean(chosen?.sensitive || chosen?.identity_hiding);
  const missing = description.trim().length < 12 ? 'description' : !chosen ? 'category' : location.trim().length < 2 ? 'location' : null;
  const valid = missing === null;
  function explainMissing() {
    if (missing === null) return;
    setError(({description:'needDescription', category:'needCategory', location:'needLocation'} as const)[missing]);
    document.getElementById('complaint-' + missing)?.focus();
  }

  function applyIntakeDraft(next: IntakeDraftResponse | null) {
    setIntake(next);
    const d = next?.editable_draft;
    if (!d) return;
    if (typeof d.description === 'string' && d.description.trim()) setDescription(d.description);
    if (typeof d.broad_location === 'string' && d.broad_location.trim()) setLocation(d.broad_location);
    if (typeof d.category_id === 'string' && d.category_id.trim()) setCategory(d.category_id);
  }

  async function analyzeDraft() {
    if (intakeBusy || clarifyBusy) return;
    if (description.trim().length < 12) {
      setError('needDescription');
      setIntakeError(null);
      document.getElementById('complaint-description')?.focus();
      return;
    }
    intakeAbortRef.current?.abort();
    const controller = new AbortController();
    intakeAbortRef.current = controller;
    const timeoutId = window.setTimeout(() => controller.abort(new DOMException('Timeout', 'TimeoutError')), 90000);
    setIntakeBusy(true);
    setIntakeError(null);
    setError(null);
    try {
      const rid = requestId || crypto.randomUUID();
      const rsec = requestSecret || crypto.randomUUID();
      if (!requestId) setRequestId(rid);
      if (!requestSecret) setRequestSecret(rsec);
      const res = await postIntakeDraft({
        description: description.trim(),
        category_id: category || undefined,
        broad_location: location.trim() || undefined,
        language: locale,
        request_id: rid,
        request_secret: rsec,
      }, controller.signal);
      setIntake(res);
      const suggested = res.category_suggestion?.category_id;
      if (suggested && !category) setCategory(suggested);
    } catch (e) {
      if (e instanceof Error && e.name === 'TimeoutError') setIntakeError('timedOut');
      else if (e instanceof Error && e.name === 'AbortError') setIntakeError('cancelled');
      else setIntakeError('intakeFailed');
    } finally {
      window.clearTimeout(timeoutId);
      if (intakeAbortRef.current === controller) intakeAbortRef.current = null;
      setIntakeBusy(false);
    }
  }

  async function clarifyDraft() {
    const answer = clarification.trim();
    if (!answer || intakeBusy || clarifyBusy) return;
    if (description.trim().length < 12) {
      setError('needDescription');
      document.getElementById('complaint-description')?.focus();
      return;
    }
    intakeAbortRef.current?.abort();
    const controller = new AbortController();
    intakeAbortRef.current = controller;
    const timeoutId = window.setTimeout(() => controller.abort(new DOMException('Timeout', 'TimeoutError')), 90000);
    setClarifyBusy(true);
    setIntakeError(null);
    setError(null);
    try {
      const rid = requestId || crypto.randomUUID();
      const rsec = requestSecret || crypto.randomUUID();
      if (!requestId) setRequestId(rid);
      if (!requestSecret) setRequestSecret(rsec);
      const res = await postIntakeClarify({
        description: description.trim(),
        clarification_response: answer,
        category_id: category || undefined,
        broad_location: location.trim() || undefined,
        language: locale,
        request_id: rid,
        request_secret: rsec,
      }, controller.signal);
      setIntake(res);
      applyIntakeDraft(res);
      setClarification('');
    } catch (e) {
      if (e instanceof Error && e.name === 'TimeoutError') setIntakeError('timedOut');
      else if (e instanceof Error && e.name === 'AbortError') setIntakeError('cancelled');
      else setIntakeError('intakeFailed');
    } finally {
      window.clearTimeout(timeoutId);
      if (intakeAbortRef.current === controller) intakeAbortRef.current = null;
      setClarifyBusy(false);
    }
  }

  async function save() {
    setError(null);
    setNotice(null);
    if (!valid) { explainMissing(); return; }
    if (protectedCase) { setError('protected'); return; }
    setBusy(true);
    try {
      const id = localId ?? crypto.randomUUID();
      await saveDraft({id, description, category_id:category, broad_location:location, created_at:new Date().toISOString()});
      setLocalId(id);
      setStored(await listDrafts());
      setNotice('saved');
    } catch { setError('storage'); }
    finally { setBusy(false); }
  }
  function review() {
    setNotice(null);
    if (!valid) { explainMissing(); return; }
    setError(null);
    setConsent(false);
    setStep(1);
  }
  async function prepare() {
    if (!valid || !online || sending.current) return;
    sending.current = true;
    setBusy(true);
    setError(null);
    try {
      if(setuDraftId&&draft){
        await request(`/api/grievances/${encodeURIComponent(draft.grievance_id)}`,withAccountAuthorization({
          ...jsonRequest('PATCH',{description:description.trim(),category_id:category,broad_location:location.trim()}),
          signal:AbortSignal.timeout(15000),
        }));
        setStep(2);
        return;
      }
      let rid = requestId || crypto.randomUUID();
      let rsec = requestSecret || crypto.randomUUID();
      if (!requestId) setRequestId(rid);
      if (!requestSecret) setRequestSecret(rsec);
      const normalizedLocation = location.trim();
      const body = {
        description:description.trim(),
        category_id:category,
        broad_location:normalizedLocation,
        request_id: rid,
        request_secret: rsec,
      };
      let current: DraftResponse;
      try {
        current = await request<DraftResponse>('/api/grievances', withAccountAuthorization({
          ...jsonRequest('POST', body),
          signal:AbortSignal.timeout(15000),
        }));
      } catch (e) {
        if (e instanceof ApiError && e.status === 409 && /request_id conflicts/.test(e.message)) {
          rid = crypto.randomUUID();
          rsec = crypto.randomUUID();
          setRequestId(rid);
          setRequestSecret(rsec);
          current = await request<DraftResponse>('/api/grievances', withAccountAuthorization({
            ...jsonRequest('POST', {...body, request_id: rid, request_secret: rsec}),
            signal:AbortSignal.timeout(15000),
          }));
        } else {
          throw e;
        }
      }
      if (!current.grievance_id || !current.citizen_token || current.status !== 'DRAFT') throw Error();
      setDraft(current);
      setStep(2);
    } catch (e) { setError(errorPhrase(e)); }
    finally { sending.current = false; setBusy(false); }
  }
  async function submit() {
    if (!consent || !draft || !online || sending.current) return;
    sending.current = true;
    setBusy(true);
    setError(null);
    try {
      const current = draft;
      const path = '/api/grievances/' + encodeURIComponent(current.grievance_id);
      const confirmationBody=current.citizen_token?{citizen_token:current.citizen_token}:{};
      let confirmed;
      try {
        confirmed = await request<{status:string}>(path + '/confirm', withAccountAuthorization({
          ...jsonRequest('POST', confirmationBody), signal:AbortSignal.timeout(15000),
        }));
      } catch (e) {
        if (!(e instanceof ApiError) || e.status !== 409) throw e;
        confirmed = await request<{status:string}>(path, withAccountAuthorization({headers:{'X-Citizen-Token':current.citizen_token}, signal:AbortSignal.timeout(15000)}));
        if (confirmed.status === 'DRAFT') throw e;
      }
      if (!confirmed.status || confirmed.status === 'DRAFT') throw Error();
      setStatus(confirmed.status);
      setStep(3);
      setRequestId(crypto.randomUUID());
      setRequestSecret(crypto.randomUUID());
      if (localId) {
        try { await deleteDraft(localId); setStored(await listDrafts()); }
        catch { setNotice('storage'); }
      }
    } catch (e) { setError(errorPhrase(e)); }
    finally { sending.current = false; setBusy(false); }
  }
  function resume(item:OfflineDraft) {
    setDescription(item.description);
    setLocation(item.broad_location);
    setCategory(item.category_id);
    setLocalId(item.id);
    setRequestId(crypto.randomUUID());
    setRequestSecret(crypto.randomUUID());
    setConsent(false);
    setAssisted(false);
    setNotice(null);
    setError(null);
    setIntake(null);
    setIntakeError(null);
    setClarification('');
    panel.current?.focus();
  }
  const steps = [t('describe'), t('review'), t('submit'), t('receipt')];
  return <main className={styles.page}>
    <header className={styles.intro}><p className={styles.kicker}>NIVARAN / SETU</p><h1>{step===0?t('question'):step===3?t('submitted'):steps[step]}</h1><p>{t('demo')}</p></header>
    {easyMode&&<p className={styles.note}>{labels.easy_mode_report_help}</p>}
    <ol className={styles.progress}>{steps.map((label,i) => <li key={i} aria-current={step===i?'step':undefined}><b>{i+1}</b>{label}</li>)}</ol>
    <div className={styles.grid}><section className={styles.panel}>
      <h2 ref={panel} tabIndex={-1}>{steps[step]}</h2>
      <div hidden><OfflineNotice onChange={setOnline}/></div>
      {!online && <p role="status" className={styles.note}>{t('offline')}</p>}
      {step===0 && <form onSubmit={event => {event.preventDefault(); review();}} noValidate>
        <fieldset disabled={busy}><label className={styles.field}>{labels.record}<textarea id="complaint-description" required rows={5} maxLength={4000} aria-describedby="issue-hint" aria-invalid={error==='needDescription'} value={description} onChange={e=>{setDescription(e.target.value);setError(null);}}/></label>
          <p id="issue-hint">{t('hint')} {t('example')}</p>
          <details id="voice-reporting" className={styles.details} open={voiceOpen} onToggle={e=>setVoiceOpen(e.currentTarget.open)}>
            <summary><Mic size={19} aria-hidden="true"/> {t('voice')}</summary>
            <p>{t('voiceHelp')}</p>
            <VoiceRecorder
              locale={locale}
              disabled={busy || intakeBusy || clarifyBusy}
              onTranscript={(text) => {
                setDescription(prev => {
                  const next = prev.trim() ? `${prev.trim()}\n${text.trim()}` : text.trim();
                  return next.slice(0, 4000);
                });
                setError(null);
              }}
            />
          </details>
          <label className={styles.field}>{labels.category}<select id="complaint-category" required value={chosen?.category_id ?? ''} aria-invalid={error==='needCategory'} onChange={e=>{setCategory(e.target.value);setError(null);}}>
            <option value="">{t('choose')}</option>{categories.map(c=><option value={c.category_id} key={c.category_id}>{categoryName(c,locale)}</option>)}
          </select></label><p>{cached?t('cached'):t('catHelp')}</p>
          {protectedCase && <p className={styles.note}>{t('protected')}</p>}
          <label className={styles.field}>{t('place')}<input id="complaint-location" required maxLength={120} aria-invalid={error==='needLocation'} value={location} onChange={e=>{setLocation(e.target.value);setError(null);}}/></label>
          <p className={styles.note}>{t('geographyNotice')}</p>

          {!easyMode&&(intakeBusy || intakeError || intake) && <section className={styles.details} aria-labelledby="intake-draft-heading" aria-busy={intakeBusy}>
            <h3 id="intake-draft-heading" style={{marginTop: 0}}>{t('intakeResult')}</h3>
            <p className="micro">{t('analyzeHelp')} {t('intakeNoAuto')}</p>
            {(intakeBusy || clarifyBusy) && <p role="status" className="micro">{t('analyzing')} <button type="button" className="button small secondary" style={{marginLeft:8}} onClick={() => intakeAbortRef.current?.abort()}>{t('stopAnalysis')}</button></p>}
            {intakeError && <p role="alert" className={styles.error}>{t(intakeError)}</p>}
            {intake && !intakeBusy && <>
              {intake.structured_extraction?.is_protected && <p className={styles.note}>{t('intakeProtected')}</p>}
              <dl className={styles.facts}>
                {intake.structured_extraction?.normalized_description && <><dt>{labels.record}</dt><dd>{String(intake.structured_extraction.normalized_description)}</dd></>}
                {intake.category_suggestion?.category_id && <><dt>{t('intakeCategory')}</dt><dd>
                  {categoryName(categories.find(c => c.category_id === intake.category_suggestion?.category_id) || {category_id: intake.category_suggestion.category_id, category: intake.category_suggestion.category_id, subcategory: '', sensitive: 0, identity_hiding: 0}, locale)}
                  {typeof intake.category_suggestion.confidence === 'number' ? ` (${Math.round(intake.category_suggestion.confidence * 100)}%)` : ''}
                  {intake.category_suggestion.abstention_reason ? ` · ${String(intake.category_suggestion.abstention_reason)}` : ''}
                  {' '}
                  <button type="button" className="button small secondary" onClick={() => { const id = intake.category_suggestion?.category_id; if (id) { setCategory(id); setError(null); } }}>{t('intakeApply')}</button>
                </dd></>}
                {Array.isArray(intake.missing_fields) && intake.missing_fields.length > 0 && <><dt>{t('intakeMissing')}</dt><dd>{intake.missing_fields.join(', ')}</dd></>}
                {Array.isArray(intake.open_questions) && intake.open_questions.length > 0 && <><dt>{t('intakeQuestions')}</dt><dd><ul style={{margin: 0, paddingLeft: 18}}>{intake.open_questions.map((q, i) => <li key={i}>{String(q)}</li>)}</ul></dd></>}
                {intake.structured_extraction?.urgency != null && <><dt>{t('urgency')}</dt><dd>{String(intake.structured_extraction.urgency)}</dd></>}
                {intake.structured_extraction?.severity != null && <><dt>{t('severity')}</dt><dd>{String(intake.structured_extraction.severity)}</dd></>}
              </dl>
              {intake.llm_advisory && (() => {
                const a = intake.llm_advisory;
                const s = (a.structured || {}) as Record<string, unknown>;
                const summaryGrounding = typeof s.summary_grounding === 'string' ? s.summary_grounding : '';
                const summary = (typeof s.summary === 'string' && summaryGrounding !== 'unverified_non_latin') ? s.summary : '';
                const issue = typeof s.issue_type === 'string' ? s.issue_type : '';
                const detected = typeof s.detected_language === 'string' ? s.detected_language : '';
                const isReal = a.real_call === true && a.mode === 'llm_inference';
                const isFallback = !isReal;
                return (
                  <div className={styles.note} style={{marginTop: 10}} aria-label={t('llmAdvisory')}>
                    <strong>{t('llmAdvisory')}</strong>
                    <p className="micro" style={{margin: '4px 0'}}>{t('llmAdvisoryHelp')}</p>
                    <p className="micro" style={{margin: '4px 0'}}>
                      {isReal ? t('llmModeReal') : t('llmModeFallback')}
                      {a.model_id ? ` · ${a.model_id}` : ''}
                      {typeof a.latency_ms === 'number' ? ` · ${Math.round(a.latency_ms)}ms` : ''}
                    </p>
                    {a.error ? <p className="micro" role="status">{t('llmError')}: {String(a.error)}</p> : null}
                    {summary ? <p><strong>{t('llmSummary')}:</strong> {summary}</p> : null}
                    {issue ? <p className="micro"><strong>{t('llmIssue')}:</strong> {issue}{detected ? ` (${detected})` : ''}</p> : null}
                    {Array.isArray(s.missing_information) && s.missing_information.length > 0 ? (
                      <p className="micro"><strong>{t('intakeMissing')}:</strong> {s.missing_information.map(String).join(', ')}</p>
                    ) : null}
                  </div>
                );
              })()}
              {intake.editable_draft && <div className={styles.actions} style={{marginTop: 8}}>
                <button type="button" className="button small secondary" onClick={() => applyIntakeDraft(intake)}>{t('intakeApplyDraft')}</button>
                <span className="micro">{t('intakeEdited')}</span>
              </div>}
              {(Array.isArray(intake.open_questions) && intake.open_questions.length > 0 || Array.isArray(intake.missing_fields) && intake.missing_fields.length > 0) && (
                <div style={{marginTop: 10, display: 'grid', gap: 8}}>
                  <label className={styles.field}>{t('clarifyLabel')}
                    <textarea rows={3} maxLength={2000} value={clarification} onChange={e => setClarification(e.target.value)} placeholder={t('clarifyPlaceholder')} disabled={clarifyBusy || intakeBusy}/>
                  </label>
                  <div>
                    <button type="button" className="button small" onClick={clarifyDraft} disabled={clarifyBusy || intakeBusy || !clarification.trim()}>
                      {t(clarifyBusy ? 'clarifying' : 'clarifySend')}
                    </button>
                  </div>
                </div>
              )}
            </>}
          </section>}

          <SaathiConsent label={t('helper')} assisted={assisted} onChange={setAssisted} locale={locale}/>
          <div className={styles.actions}>
            <button className={styles.primary}>{t('proceed')}</button>
            {!easyMode&&<button type="button" onClick={analyzeDraft} disabled={intakeBusy || clarifyBusy || busy}><ShieldCheck size={17} aria-hidden="true"/>{t(intakeBusy ? 'analyzing' : 'analyze')}</button>}
            <button type="button" disabled={protectedCase} onClick={save}><Save size={17} aria-hidden="true"/>{t('save')}</button>
          </div>
        </fieldset></form>}
      {(step===1 || step===2) && <><p>{t(step===1?'reviewHelp':'routeHelp')}</p><dl className={styles.facts}><dt>{labels.record}</dt><dd>{description}</dd><dt>{labels.category}</dt><dd>{chosen && categoryName(chosen,locale)}</dd><dt>{t('place')}</dt><dd>{location}</dd></dl>
        {protectedCase && <p className={styles.note}>{t('protected')}</p>}</>}
      {step===1 && <div className={styles.actions}><button disabled={busy||!online} className={styles.primary} onClick={prepare}>{t(busy?'wait':'prepare')}</button><button disabled={busy} onClick={()=>{setStep(0);setError(null);}}>{t('edit')}</button></div>}
      {step===2 && <>
        <label className={styles.check}><input type="checkbox" disabled={busy} checked={consent} onChange={e=>setConsent(e.target.checked)}/>{t('confirm')}</label>
        <div className={styles.actions}><button disabled={!online||busy||!consent} className={styles.primary} onClick={submit}>{t(busy?'wait':error?'retry':'submit')}</button></div></>}
      {step===3 && draft && <><p className={styles.badge}><ShieldCheck size={18}/>{stages[status]?.[langIndex[locale]]??status}</p>
        <dl className={styles.facts}><dt>{t('ref')}</dt><dd><strong>{draft.grievance_id}</strong></dd>{draft.citizen_token&&<><dt>{t('token')}</dt><dd><code>{draft.citizen_token}</code></dd></>}</dl>
        <p>{draft.citizen_token?t('keep'):t('accountReceiptKeep')}</p><p>{nextSteps[status]?.[langIndex[locale]]}</p>
        <div className={styles.actions}><button onClick={async()=>{try{await navigator.clipboard.writeText(draft.grievance_id);setNotice('copied');}catch{setNotice('copyManual');}}}>{t('copyRef')}</button><Link href="/track" className={styles.primary}>{t('track')}</Link><Link className={styles.homeLink} href="/">{t('home')}</Link></div></>}
      {error && <p role="alert" className={styles.error}>{t(error)}</p>}{notice && <p role="status" className={styles.note}>{t(notice)}</p>}
    </section><aside id="local-drafts" className={styles.aside}><FileText aria-hidden="true"/><h2>{t('local')}</h2><p>{t('localInfo')}</p>
      {!stored.length && <p>{t('empty')}</p>}
      {stored.map(d=><div className={styles.saved} key={d.id}><strong>{d.broad_location}</strong><small>{new Date(d.created_at).toLocaleDateString(locale)}</small>
        <button disabled={busy||step!==0} onClick={()=>resume(d)}>{t('resume')}</button></div>)}
    </aside></div>
  </main>;
}
