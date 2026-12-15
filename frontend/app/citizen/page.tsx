'use client';

import Link from 'next/link';
import {Suspense, useCallback, useEffect, useRef, useState} from 'react';
import {useSearchParams} from 'next/navigation';
import CitizenShell from '@/components/citizen/CitizenShell';
import {useCitizenPortalCopy} from '@/components/citizen/portal-copy';
import VoiceRecorder from '@/components/citizen/VoiceRecorder';
import GeographicSelector from '@/components/geography/GeographicSelector';
import {useResource} from '@/components/account/use-resource';
import {Alert, Badge, Button, Card, Field, Skeleton} from '@/components/design-system/Primitives';
import {ApiError, postIntakeClarify, postIntakeDraft, request, type Category, type IntakeDraftResponse} from '@/lib/api';
import {citizenText, errorPhrase, langIndex, nextSteps, stages} from '@/lib/citizen-copy';
import {categoryName} from '@/lib/category-name';
import {caseId, casePath, citizenRead, citizenWrite, type CitizenCase} from '@/lib/citizen-portal';
import {geoKinds, incidentFields, resolveGeography, searchGeography, type GeographicSelection} from '@/lib/geography';
import SaathiPanel from '@/components/citizen/SaathiPanel';
import {deleteDraft, listDrafts, privateDraftText, saveDraft, type OfflineDraft} from '@/lib/offline';

type Codes = Pick<CitizenCase,'district_code'|'subdistrict_code'|'locality_code'>;
const idempotency = () => ({request_id:crypto.randomUUID(),request_secret:crypto.randomUUID()});
const readCategories = (signal:AbortSignal) => request<Category[]>('/api/categories',{signal});
const locationText = (value: GeographicSelection) => geoKinds.flatMap(kind => value[kind]?.name ? [value[kind]!.name] : []).join(' / ');

async function restoreLocation(value: Codes, signal: AbortSignal) {
  const level = value.locality_code ? 'locality' : value.subdistrict_code ? 'subdistrict' : 'district';
  const code = value.locality_code ?? value.subdistrict_code ?? value.district_code;
  if (!code) return {};
  const hits = await searchGeography(code,1,signal);
  const hit = hits.items.find(item=>item.entity_type===level && item.code===code);
  if (!hit) return {};
  const selected = await resolveGeography(hit,signal);
  if (selected.district?.code !== value.district_code || (selected.subdistrict?.code ?? null)!==(value.subdistrict_code ?? null) ||
      (selected.locality?.code ?? null)!==(value.locality_code ?? null)) return {};
  return selected;
}

function Report({token,expire,userId}:{token:string;expire:()=>void;userId:number}) {
  const {t,locale,date,easyMode,setEasyMode} = useCitizenPortalCopy();
  const c = citizenText(locale);
  const languageIndex = langIndex[locale];
  const selectedDraft = useSearchParams().get('draft')?.toUpperCase() ?? '';
  const [stage,setStage] = useState<'input'|'review'|'confirm'|'receipt'>('input');
  const [description,setDescription] = useState('');
  const [original,setOriginal] = useState('');
  const [category,setCategory] = useState('');
  const [landmark,setLandmark] = useState('');
  const [location,setLocation] = useState<GeographicSelection>({});
  const [savedCodes,setSavedCodes] = useState<Codes>({});
  const [draft,setDraft] = useState('');
  const [receipt,setReceipt] = useState<CitizenCase>();
  const [consent,setConsent] = useState(false);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const [notice,setNotice] = useState('');
  const [advice,setAdvice] = useState<IntakeDraftResponse>();
  const facts = advice?.structured_extraction?.extracted_facts;
  const [answer,setAnswer] = useState('');
  const [analysis,setAnalysis] = useState(false);
  const [advisorConsent,setAdvisorConsent] = useState(false);
  const [voiceOpen,setVoiceOpen] = useState(false);
  const [evidence,setEvidence] = useState<File>();
  const [uploaded,setUploaded] = useState('');
  const [categoryRetry,setCategoryRetry] = useState(0);
  const [resumePending,setResumePending] = useState(true);
  const [resumeFailed,setResumeFailed] = useState(false);
  const [resumeRetry,setResumeRetry] = useState(0);
  const [helperConsent,setHelperConsent] = useState('');
  const [helperSent,setHelperSent] = useState(false);
  const [online,setOnline] = useState(true);
  const [localDrafts,setLocalDrafts] = useState<OfflineDraft[]>([]);
  const [localId,setLocalId] = useState('');
  const sending = useRef(false);
  const draftKey = useRef<ReturnType<typeof idempotency> | undefined>(undefined);
  const pendingFields = useRef<object | undefined>(undefined);
  const analysisKey = useRef<ReturnType<typeof idempotency> | undefined>(undefined);
  const analysisAbort = useRef<AbortController | undefined>(undefined);
  const heading = useRef<HTMLHeadingElement>(null);
  const categories = useResource(useCallback((signal:AbortSignal)=>readCategories(signal),[categoryRetry]));
  const chosen = categories?.data?.find(item=>item.category_id===category);
  const broad = landmark.trim() || locationText(location).slice(0,120);
  const protectedCase = Boolean(chosen?.sensitive || chosen?.identity_hiding || privateDraftText(description,broad));
  const canonical = {...savedCodes,...incidentFields(location)};
  const valid = description.trim().length>=12 && Boolean(chosen) && broad.length>=2;
  const statusLabel = (status:string) => stages[status]?.[langIndex[locale]] ?? status;
  const loadDepartment = useCallback((signal:AbortSignal) => request<{department_id:string;department_name:string}[]>('/api/departments',{signal}),[]);
  const departments = useResource(receipt?.status==='ASSIGNED' && receipt.department_id ? loadDepartment : null);
  const next = (value:typeof stage) => {setStage(value);requestAnimationFrame(()=>heading.current?.focus());};

  useEffect(()=>{
    let active=true;
    listDrafts().then(rows=>{if(active)setLocalDrafts(rows.filter(item=>item.owner_id===userId));}).catch(()=>{});
    return ()=>{active=false;};
  },[userId]);

  async function saveLocal() {
    if (!valid || !chosen || protectedCase || helperConsent || draft || sending.current) return;
    try {
      const id=localId || crypto.randomUUID();
      await saveDraft({id,owner_id:userId,description,category_id:category,broad_location:broad,created_at:new Date().toISOString(),...canonical});
      setLocalId(id);setLocalDrafts((await listDrafts()).filter(item=>item.owner_id===userId));setNotice(c('saved'));
    } catch {setError(c('storage'));}
  }

  function resumeLocal(item:OfflineDraft) {
    if (item.owner_id!==userId || draft || helperConsent) return;
    setDescription(item.description);setOriginal(item.description);setCategory(item.category_id);setLandmark(item.broad_location);setLocation({});
    setSavedCodes({district_code:item.district_code,subdistrict_code:item.subdistrict_code,locality_code:item.locality_code});setLocalId(item.id);
  }

  function handle(error: unknown) {
    if (error instanceof ApiError && error.status===401) expire();
    else setError(c(errorPhrase(error)));
  }

  useEffect(() => {
    const sync = () => setOnline(navigator.onLine);
    sync();
    const showVoice = () => {if(window.location.hash==='#voice-reporting') setVoiceOpen(true);};
    showVoice();
    window.addEventListener('online',sync);
    window.addEventListener('offline',sync);
    window.addEventListener('hashchange',showVoice);
    return () => {
      window.removeEventListener('online',sync);
      window.removeEventListener('offline',sync);
      window.removeEventListener('hashchange',showVoice);
      analysisAbort.current?.abort();
    };
  },[]);
  useEffect(() => {
    const query = selectedDraft;
    if (!caseId(query)) {setResumePending(false);return;}
    const controller=new AbortController();
    const signal=AbortSignal.any([controller.signal,AbortSignal.timeout(18000)]);
    setResumePending(true);setResumeFailed(false);
    void citizenRead<CitizenCase>(token,casePath(query),signal).then(async data => {
      if (controller.signal.aborted) return;
      if (data.status!=='DRAFT' || !data.description) {setResumeFailed(true);return;}
      setDraft(query);setStage('input');setConsent(false);
      setDescription(data.description);
      setOriginal(data.description);
      setCategory(data.category_id);
      setLandmark(data.broad_location);
      setSavedCodes({district_code:data.district_code,subdistrict_code:data.subdistrict_code,locality_code:data.locality_code});
      const chain=await restoreLocation(data,signal).catch(()=>({}));
      if (!controller.signal.aborted) setLocation(chain);
    }).catch(error=> {
      if (controller.signal.aborted) return;
      if (error instanceof ApiError && error.status===401) expire();
      else setResumeFailed(true);
    }).finally(()=>{if(!controller.signal.aborted)setResumePending(false);});
    return ()=>controller.abort();
  },[token,expire,resumeRetry,selectedDraft]);

  async function analyze(clarify=false) {
    if (analysisAbort.current || !advisorConsent || description.trim().length<12 || (clarify && !answer.trim())) return;
    const controller=new AbortController();
    analysisAbort.current=controller;setAnalysis(true);setError('');
    const recorded=description.trim();
    if (!original) setOriginal(recorded);
    try {
      analysisKey.current ??= idempotency();
      const body={description:recorded,category_id:category||undefined,broad_location:broad||undefined,language:locale,...analysisKey.current};
      const signal=AbortSignal.any([controller.signal,AbortSignal.timeout(90000)]);
      const result=clarify ? await postIntakeClarify({...body,clarification_response:answer.trim()},signal) : await postIntakeDraft(body,signal);
      if (!signal.aborted) {setAdvice(result);setAnswer('');}
    } catch(error) {
      setError(c(error instanceof Error && error.name==='TimeoutError'?'timedOut':
        error instanceof Error && error.name==='AbortError'?'cancelled':'intakeFailed'));
    } finally {analysisAbort.current=undefined;setAnalysis(false);}
  }
  const invalidFile = evidence && (!evidence.size || evidence.size>2*1024*1024 ||
    !['image/png','image/jpeg','application/pdf','audio/wav','audio/x-wav'].includes(evidence.type));
  const fileHelp = ['Choose a non-empty PNG, JPEG, PDF or WAV file up to 2 MiB.',
    'PNG, JPEG, PDF या WAV फ़ाइल चुनें। फ़ाइल खाली या 2 MiB से बड़ी नहीं होनी चाहिए।',
    'रिकामी नसलेली 2 MiB पर्यंतची PNG, JPEG, PDF किंवा WAV फाइल निवडा.'][languageIndex];
  function review() {
    if (invalidFile) {setError(fileHelp);return;}
    if (!valid) {
      setError(c(description.trim().length<12?'needDescription':!chosen?'needCategory':'needLocation'));
      return;
    }
    if (!original) setOriginal(description.trim());
    setConsent(false);setError('');next('review');
  }
  async function operation(action:()=>Promise<void>) {
    if (!online || sending.current) return;
    sending.current=true;setBusy(true);setError('');setNotice('');
    try {await action();} catch(error) {handle(error);} finally {sending.current=false;setBusy(false);}
  }
  async function upload(id:string) {
    if (!evidence || uploaded) return;
    const form=new FormData();
    form.append('file',evidence);
    const result=await request<{evidence_id:string}>('/api/private-evidence/cases/'+encodeURIComponent(id),{
      method:'POST',headers:{Authorization:`Bearer ${token}`},body:form,signal:AbortSignal.timeout(30000),
    });
    if (!result.evidence_id) throw new Error('Invalid evidence acknowledgement');
    setUploaded(result.evidence_id);
    setEvidence(undefined);
  }
  function prepare() {
    if (!valid) return;
    void operation(async () => {
      const fields={description:description.trim(),category_id:category,broad_location:broad,
        district_code:canonical.district_code??null,subdistrict_code:canonical.subdistrict_code??null,locality_code:canonical.locality_code??null};
      if (helperConsent) {
        if (protectedCase) throw new ApiError('Protected category',403);
        const clean=Object.fromEntries(Object.entries(fields).filter(([,value])=>value!==null));
        const result=await citizenWrite<{status:string;grievance_id:string}>(token,
          '/api/saathi/consents/'+encodeURIComponent(helperConsent)+'/draft','POST',{action:'create',fields:clean});
        if (result.status!=='DRAFT' || !caseId(result.grievance_id)) throw new Error('Invalid draft response');
        setDraft(result.grievance_id);setHelperSent(true);return;
      }
      let id=draft;
      if (id) await citizenWrite(token,casePath(id),'PATCH',fields);
      else {
        draftKey.current ??= idempotency();
        pendingFields.current ??= fields;
        let result: {status:string;grievance_id:string};
        try {
          result=await citizenWrite(token,'/api/grievances','POST',{...pendingFields.current,...draftKey.current});
        } catch(error) {
          if (error instanceof ApiError && error.status===422) pendingFields.current=undefined;
          throw error;
        }
        if (result.status!=='DRAFT' || !caseId(result.grievance_id)) throw new Error('Invalid draft response');
        id=result.grievance_id;setDraft(id);
        if (JSON.stringify(pendingFields.current)!==JSON.stringify(fields)) await citizenWrite(token,casePath(id),'PATCH',fields);
      }
      await upload(id);setConsent(false);next('confirm');
    });
  }
  function submit() {
    if (!draft || !consent || helperConsent) return;
    void operation(async () => {
      let confirmed: CitizenCase;
      try {
        await citizenWrite(token,casePath(draft)+'/confirm','POST',{});
        confirmed=await citizenRead<CitizenCase>(token,casePath(draft),AbortSignal.timeout(15000));
      } catch(error) {
        if (error instanceof ApiError && [401,403,404,422].includes(error.status)) throw error;
        confirmed=await citizenRead<CitizenCase>(token,casePath(draft),AbortSignal.timeout(15000));
        if (confirmed.status==='DRAFT' || !confirmed.confirmed_at) throw error;
      }
      if (!confirmed.confirmed_at || confirmed.status==='DRAFT' || confirmed.grievance_id!==draft) throw new Error('Missing confirmation');
      setReceipt(confirmed);next('receipt');
      if(localId) {try {await deleteDraft(localId);} catch {setNotice(c('storage'));}}
    });
  }
  function clarifyAssisted() {
    if (!helperConsent || description.trim().length<12) return;
    void operation(async()=>{
      await citizenWrite(token,'/api/saathi/consents/'+encodeURIComponent(helperConsent)+'/draft','POST',{
        action:'clarify',fields:{description:description.trim()},
      });
      setNotice(t('Saved draft. Confirmation is required.'));
    });
  }

  if (resumePending) return <Skeleton label={t('Loading results…')}/>;
  if (resumeFailed) return <Alert error>{t('The service could not complete the request. Try again.')} <Button onClick={()=>setResumeRetry(n=>n+1)}>{t('Retry')}</Button> <Link href="/citizen/dashboard">{t('Return to Dashboard')}</Link></Alert>;
  const title = stage==='receipt' ? c('submitted') : stage==='confirm' ? c('submit') : stage==='review' ? c('review') : c('report');
  return <>
    <header className="citizen-heading"><h1 ref={heading} tabIndex={-1}>{title}</h1><p>{c('demo')}</p></header>
    {!online && <Alert>{c('offline')}</Alert>}
    {error && <Alert error>{error}</Alert>}{notice && <Alert>{notice}</Alert>}
    {!helperSent && !helperConsent && <ol className="filing-progress" aria-label={c('report')}>
      {(['input','review','confirm','receipt'] as const).map((value,i)=>
        <li key={value} aria-current={stage===value?'step':undefined} className={i<['input','review','confirm','receipt'].indexOf(stage)?'done':''}>
          {i+1}. {[c('report'),c('review'),c('submit'),c('receipt')][i]}
        </li>)}
    </ol>}
    {stage==='input' && !helperSent && <>
      <Card title={easyMode ? c('question') : c('describe')} id="citizen-description">
        <div className="citizen-actions">
          <Button onClick={()=>setEasyMode(true)} aria-pressed={easyMode}>{t('Easy Mode')}</Button>
          <Button onClick={()=>setEasyMode(false)} aria-pressed={!easyMode}>{t('Normal Mode')}</Button>
        </div>
        <form method="post" className="citizen-form" noValidate onSubmit={event=>{event.preventDefault();review();}}>
          <fieldset disabled={busy||analysis}>
            <Field label={c('describe')}><textarea id="complaint-description" name="description" rows={easyMode?5:7} maxLength={4000} value={description} onChange={event=>{
              setDescription(event.target.value);setError('');
            }}/></Field>
            {easyMode && <p>{c('hint')} {c('example')}</p>}
            <details id="voice-reporting" open={voiceOpen} onToggle={event=>setVoiceOpen(event.currentTarget.open)}>
              <summary>{c('voice')}</summary><p>{c('voiceHelp')}</p>
              <VoiceRecorder locale={locale} disabled={busy||analysis} onTranscript={text=>setDescription(current=>[current.trim(),text.trim()].filter(Boolean).join('\n').slice(0,4000))}/>
            </details>
            {!categories?.data ? categories?.error ? <Alert error>{t('Unavailable')} <Button onClick={()=>setCategoryRetry(n=>n+1)}>{t('Retry')}</Button></Alert> :
              <Skeleton label={t('Loading results…')}/> :
              <Field label={c('intakeCategory')}><select id="complaint-category" value={category} onChange={event=>setCategory(event.target.value)}>
                <option value="">{c('choose')}</option>{categories.data.filter(row=>!helperConsent || !(row.sensitive||row.identity_hiding))
                  .map(row=><option key={row.category_id} value={row.category_id}>{categoryName(row,locale)}</option>)}
              </select></Field>}
            {protectedCase && <Alert>{c('protected')}</Alert>}
            <GeographicSelector value={location} onChange={value=>{setLocation(value);setSavedCodes({});}} legend={t('Incident location')} showReferences={false}/>
            <p>{t('Select the incident location independently of your residence.')}</p>
            {!canonical.district_code && <p>{t('Without a verified district, the report may require human review before assignment.')}</p>}
            <Field label={t('Incident landmark or description')}><input id="complaint-location" maxLength={120} value={landmark} onChange={event=>setLandmark(event.target.value)}/></Field>
            {!helperConsent && !uploaded && <Field label={t('Optional private evidence (PNG, JPEG, PDF or WAV)')}>
              <input type="file" aria-describedby="evidence-help" aria-invalid={!!invalidFile}
                accept="image/png,image/jpeg,application/pdf,audio/wav,audio/x-wav" onChange={event=>{setEvidence(event.target.files?.[0]);setError('');}}/>
            </Field>}
              {!helperConsent && !uploaded && <p id="evidence-help" role={invalidFile?'alert':undefined}>{fileHelp}</p>}
            <div className="citizen-actions"><Button type="submit" variant="primary">{c('proceed')}</Button>{helperConsent && <Button disabled={busy || description.trim().length<12 || !online} onClick={clarifyAssisted}>{t('Update assisted description')}</Button>}</div>
          </fieldset>
        </form>
      </Card>
      {!helperConsent && <Card title={c('intakeResult')} id="citizen-advice">
        <p>{c('analyzeHelp')} {c('intakeNoAuto')}</p>
        <div className="citizen-form">
          <label className="citizen-check"><input type="checkbox" checked={advisorConsent} onChange={event=>setAdvisorConsent(event.target.checked)}/>
            {t('Allow advisory analysis of this sample complaint')}</label>
          <div className="citizen-actions"><Button disabled={!advisorConsent||analysis||!online||description.trim().length<12} onClick={()=>void analyze()}>{c(analysis?'analyzing':'analyze')}</Button>
            {analysis && <Button onClick={()=>analysisAbort.current?.abort()}>{c('stopAnalysis')}</Button>}</div>
          {advice && <>
            {advice.llm_advisory && <p><strong>{c('llmAdvisory')}:</strong> {
              advice.llm_advisory.mode === 'cached_advisory'
                ? c('llmModeCached')
                : advice.llm_advisory.mode === 'llm_inference' && advice.llm_advisory.real_call
                  ? c('llmModeReal')
                  : advice.llm_advisory.mode === 'invalid_output_fallback' && advice.llm_advisory.real_call
                    ? c('llmModeInvalid')
                    : advice.llm_advisory.mode === 'disabled'
                      ? c('llmModeDisabled')
                      : c('llmModeFallback')
            }</p>}
            <p>{advice.structured_extraction?.normalized_description}</p>
            {advice.category_suggestion?.category_id && <p>{c('intakeCategory')} · {advice.category_suggestion.category_id} {advice.category_suggestion.abstention_reason}</p>}
            {!!advice.open_questions?.length && <ul>{advice.open_questions.map((question,index)=><li key={index}>{question}</li>)}</ul>}
            {Array.isArray(facts) && facts.length > 0 && !advice.structured_extraction?.is_protected &&
              <p><strong>{['Check these details','इन विवरणों को जांचें','हे तपशील तपासा'][languageIndex]}</strong> · {facts.join(' · ')}</p>}
            {!!advice.missing_fields?.length && <p>{c('intakeMissing')} · {advice.missing_fields.map(field =>
              field === 'broad_location' ? ['Incident location','घटना का स्थान','घटनेचे ठिकाण'][languageIndex] :
              field === 'category_id' ? c('intakeCategory') : field).join(', ')}</p>}
            {advice.structured_extraction?.urgency === true &&
              <p>{t('Suggested urgency')} · {['Urgent','तत्काल','तातडीचे'][languageIndex]}</p>}
            {advice.editable_draft && <div><Button onClick={()=>{
              if (!original) setOriginal(description);
              if (advice.editable_draft?.description) setDescription(advice.editable_draft.description);
              const suggested=String(advice.editable_draft?.category_id ?? advice.category_suggestion?.category_id ?? '');
              if (categories?.data?.some(row=>row.category_id===suggested)) setCategory(suggested);
            }}>{c('intakeApplyDraft')}</Button></div>}
            <Field label={c('clarifyLabel')}><textarea rows={3} maxLength={2000} value={answer} onChange={event=>setAnswer(event.target.value)}/></Field>
            <div><Button disabled={!answer.trim()||analysis||!online||!advisorConsent} onClick={()=>void analyze(true)}>{c('clarifySend')}</Button></div>
          </>}
        </div>
      </Card>}
      {!draft && !helperConsent && <Card title={c('local')} id="local-drafts"><p>{c('localInfo')}</p>
        <Button disabled={!valid||protectedCase||busy} onClick={()=>void saveLocal()}>{c('save')}</Button>
        <ul className="citizen-list">{localDrafts.map(item=><li key={item.id}><span>{item.broad_location}</span><Button onClick={()=>resumeLocal(item)}>{c('resume')}</Button></li>)}</ul>
      </Card>}
      {!draft && <SaathiPanel token={token} userId={userId} helperConsent={helperConsent} onHelper={setHelperConsent} expire={expire}/>}
    </>}
    {(stage==='review'||stage==='confirm') && !helperSent && <Card title={c(stage==='review'?'review':'submit')} id="citizen-review">
      <div className="citizen-form"><p>{stage==='confirm'?t('Saved draft. Confirmation is required.'):c('demo')}</p>
        <dl className="citizen-facts">
          <dt>{t('Original complaint')}</dt><dd>{original}</dd>
          <dt>{t('Editable complaint summary')}</dt><dd>{description}</dd>
          <dt>{c('intakeCategory')}</dt><dd>{chosen?categoryName(chosen,locale):category}</dd>
          <dt>{t('Incident location')}</dt><dd>{[locationText(location),broad].filter((value,index,all)=>value&&all.indexOf(value)===index).join(' · ') || '—'}</dd>
          {evidence && <><dt>{t('Evidence')}</dt><dd>{evidence.name}</dd></>}
          {uploaded && <><dt>{t('Evidence')}</dt><dd>{t('Private evidence saved.')}</dd></>}
        </dl>
        {!canonical.district_code && <Alert>{t('Without a verified district, the report may require human review before assignment.')}</Alert>}
        {protectedCase && <Alert>{c('protected')}</Alert>}
        {helperConsent ? <Alert>{t('The represented citizen must review and confirm this draft.')}</Alert> :
          stage==='confirm' && <label className="citizen-check"><input type="checkbox" checked={consent} disabled={busy} onChange={event=>setConsent(event.target.checked)}/>{c('confirm')}</label>}
        <div className="citizen-actions">
          <Button disabled={busy} onClick={()=>{setConsent(false);next('input');}}>{c('edit')}</Button>
          {stage==='review' ? <Button variant="primary" disabled={busy||!online} onClick={prepare}>{busy?c('wait'):t(helperConsent?'Save assisted draft':c('prepare'))}</Button> :
            <Button variant="primary" disabled={busy||!consent||!online} onClick={submit}>{busy?c('wait'):c('submit')}</Button>}
          {stage==='review' && evidence && !busy && <Button onClick={()=>setEvidence(undefined)}>{t('Remove pending evidence')}</Button>}
        </div>
      </div>
    </Card>}
    {helperSent && <Card title={t('Saved draft. Confirmation is required.')} id="assisted-draft-result">
      <p>{t('The represented citizen must review and confirm this draft.')} · {draft}</p>
      <div className="citizen-form">
        <Field label={t('Editable complaint summary')}><textarea maxLength={4000} value={description} onChange={event=>setDescription(event.target.value)}/></Field>
        <div><Button disabled={busy||!online} onClick={clarifyAssisted}>{t('Update assisted description')}</Button></div>
      </div>
    </Card>}
    {stage==='receipt' && receipt && <Card title={c('receipt')} id="citizen-receipt">
      <Badge tone={receipt.status==='ASSIGNED'?'green':'amber'}>{statusLabel(receipt.status)}</Badge>
      <dl className="citizen-facts">
        <dt>{c('ref')}</dt><dd><strong>{receipt.grievance_id}</strong></dd>
        <dt>{t('Submission time')}</dt><dd>{date(receipt.confirmed_at)}</dd>
        <dt>{t('Department')}</dt><dd>{receipt.status==='ASSIGNED' ?
          departments?.data?.find(item=>item.department_id===receipt.department_id)?.department_name ?? receipt.department_id ?? t('Pending assignment') : t('Pending assignment')}</dd>
        <dt>{t('SLA deadline')}</dt><dd>{date(receipt.due_at)}</dd>
      </dl>
      <p>{nextSteps[receipt.status]?.[langIndex[locale]]}</p>
      <div className="citizen-actions">
        <Link href={`/track?case=${receipt.grievance_id}`} className="v4-button v4-button--primary">{t('Track grievance')}</Link>
        <Link href="/citizen/dashboard" className="v4-button v4-button--secondary">{t('Return to Dashboard')}</Link>
      </div>
    </Card>}
  </>;
}
export default function CitizenReportPage(){
  return <CitizenShell>{member=><Suspense fallback={<Skeleton label={citizenText('en')('wait')}/>}><Report token={member.token} expire={member.expire} userId={member.user.user_id}/></Suspense>}</CitizenShell>;
}
