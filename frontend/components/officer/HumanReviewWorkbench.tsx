'use client';
import {useEffect,useMemo,useRef,useState,type ReactNode} from 'react';
import {ShieldAlert,RefreshCw,FileCheck2,BrainCircuit,History} from 'lucide-react';
import type{AuditEvent,CaseMemoryResult,Category,OfficerCase} from '@/lib/api';
import {getCaseMemory,officerReviewDecision,agentRun,ApiError} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type HumanReviewWorkbenchProps={
  adminKey:string;
  onAccessDenied?:()=>void;
  grievanceId?:string|null;
  cases?:OfficerCase[];
  categories?:Category[];
  casesLoaded?:boolean;
  queueLoading?:boolean;
  queueError?:string|null;
  queueDenied?:boolean;
  audit?:AuditEvent[]|null;
  auditLoading?:boolean;
  auditError?:string|null;
  auditDenied?:boolean;
  onRefreshAudit?:()=>void;
  onRefreshQueue?:()=>void;
};

function formatTs(iso:string|null|undefined){
  if(!iso)return '—';
  const d=new Date(iso);
  return Number.isNaN(d.getTime())?iso:d.toLocaleString();
}

export default function HumanReviewWorkbench({
  adminKey,
  onAccessDenied,
  grievanceId,
  cases=[],
  categories=[],
  casesLoaded=false,
  queueLoading=false,
  queueError=null,
  queueDenied=false,
  audit=null,
  auditLoading=false,
  auditError=null,
  auditDenied=false,
  onRefreshAudit,
  onRefreshQueue,
}:HumanReviewWorkbenchProps){
  const [selectedId,setSelectedId]=useState<string|null>(null);
  const [evidence,setEvidence]=useState<CaseMemoryResult|null>(null);
  const [evidenceLoading,setEvidenceLoading]=useState(false);
  const [evidenceError,setEvidenceError]=useState<string|null>(null);
  const [evidenceDenied,setEvidenceDenied]=useState(false);
  const [evidenceNonce,setEvidenceNonce]=useState(0);
  const evidenceSeq=useRef(0);
  const lastPropRef=useRef<string|null|undefined>(undefined);
  const [reviewer,setReviewer]=useState('Officer');
  const [reviewReason,setReviewReason]=useState('');
  const [reviewBusy,setReviewBusy]=useState(false);
  const [reviewMsg,setReviewMsg]=useState<string|null>(null);
  const [reviewErr,setReviewErr]=useState<string|null>(null);

  const humanReviewCases=useMemo(()=>cases.filter(c=>c.status==='HUMAN_REVIEW' || c.status==='REOPENED'),[cases]);
  const selectedCase=useMemo(()=>selectedId?humanReviewCases.find(c=>c.grievance_id===selectedId)||null:null,[humanReviewCases,selectedId]);
  const selectedCategory=useMemo(()=>selectedCase?categories.find(c=>c.category_id===selectedCase.category_id)||null:null,[categories,selectedCase]);
  const caseEvents=useMemo(()=>{
    if(!audit||!selectedCase)return [];
    return audit.filter(e=>e.grievance_id===selectedCase.grievance_id);
  },[audit,selectedCase]);

  useEffect(()=>{
    if(grievanceId===lastPropRef.current)return;
    lastPropRef.current=grievanceId??null;
    if(grievanceId&&humanReviewCases.some(c=>c.grievance_id===grievanceId))setSelectedId(grievanceId);
  },[grievanceId,humanReviewCases]);

  useEffect(()=>{
    setSelectedId(prev=>{
      if(prev&&humanReviewCases.some(c=>c.grievance_id===prev))return prev;
      return humanReviewCases.length?humanReviewCases[0].grievance_id:null;
    });
  },[humanReviewCases]);

  const protectedCase=!!selectedCase&&(!!selectedCase.sensitive||!!selectedCase.identity_hiding||!!selectedCategory?.sensitive||!!selectedCategory?.identity_hiding);

  useEffect(()=>{
    const gid=selectedCase?.grievance_id;
    const seq=++evidenceSeq.current;
    setEvidence(null);
    setEvidenceError(null);
    setEvidenceDenied(false);
    setEvidenceLoading(false);
    if(!gid||!adminKey||protectedCase)return;
    let cancelled=false;
    setEvidenceLoading(true);
    (async()=>{
      try{
        const m=await getCaseMemory(gid,adminKey);
        if(cancelled||seq!==evidenceSeq.current)return;
        setEvidence(m);
      }catch(e){
        if(cancelled||seq!==evidenceSeq.current)return;
        if(e instanceof ApiError&&(e.status===401||e.status===403)){
          if(e.status===403&&e.message.startsWith('Protected case:'))setEvidenceDenied(true);
          else onAccessDenied?.();
        }
        setEvidenceError(e instanceof Error?e.message:String(e));
      }finally{
        if(!cancelled&&seq===evidenceSeq.current)setEvidenceLoading(false);
      }
    })();
    return ()=>{cancelled=true;};
  },[selectedCase?.grievance_id,protectedCase,adminKey,evidenceNonce,onAccessDenied]);


  async function handleReview(decision:'approve'|'reject'|'escalate'){
    if(!selectedCase||!adminKey.trim())return;
    setReviewBusy(true); setReviewMsg(null); setReviewErr(null);
    try{
      const res=await officerReviewDecision(selectedCase.grievance_id, decision, reviewer.trim()||'Officer', reviewReason.trim()||'Officer review decision', adminKey);
      const corrective = res && (res as Record<string,unknown>).corrective_work_order ? ` Corrective work order: ${String((res as Record<string,unknown>).work_order_id||'created')}.` : '';
      setReviewMsg(`Review ${decision} recorded. Status: ${String((res as Record<string,unknown>).status||'updated')}.${corrective}`);
      setReviewReason('');
      onRefreshQueue?.();
      onRefreshAudit?.();
    }catch(e){
      setReviewErr(e instanceof Error?e.message:String(e));
    }finally{ setReviewBusy(false); }
  }

  async function handleClearDispute(){
    if(!selectedCase||!adminKey.trim())return;
    setReviewBusy(true); setReviewMsg(null); setReviewErr(null);
    try{
      const res = await agentRun('clear_dispute', {grievance_id: selectedCase.grievance_id}, undefined, adminKey);
      setReviewMsg(`Dispute clearance recorded. ${res && (res as Record<string,unknown>).status_preserved ? 'Status preserved.' : ''}`.trim());
      onRefreshQueue?.();
      onRefreshAudit?.();
    }catch(e){
      setReviewErr(e instanceof Error?e.message:String(e));
    }finally{ setReviewBusy(false); }
  }

  let body:ReactNode;
  if(!adminKey.trim()){
    body=<div className="o-state" role="status"><ShieldAlert size={19} aria-hidden="true"/>
      <p className="micro">Enter the demo officer key and load the dashboard to review grievances awaiting human review.</p></div>;
  }else if(queueDenied){
    body=<div className="o-state o-state--denied" role="status"><ShieldAlert size={19} aria-hidden="true"/>
      <div><strong>Human review access denied (403).</strong><p className="micro">Check your demo officer key and try again.</p></div></div>;
  }else if(queueError){
    body=<div className="o-state o-state--error" role="status"><div><strong>Human-review cases could not be loaded.</strong><p className="micro">{queueError}</p></div></div>;
  }else if(queueLoading&&!casesLoaded){
    body=<div aria-live="polite"><p className="micro" role="status">Loading human-review cases…</p><div className="o-skeleton" aria-hidden="true"/></div>;
  }else if(!casesLoaded){
    body=<div className="o-state" role="status"><ShieldAlert size={19} aria-hidden="true"/>
      <p className="micro">Load the dashboard to see grievances with HUMAN_REVIEW status.</p></div>;
  }else if(humanReviewCases.length===0){
    body=<div className="o-state" role="status"><ShieldAlert size={19} aria-hidden="true"/>
      <p className="micro">No grievances are currently awaiting officer review.</p></div>;
  }else{
    body=<div className="o-workspace" style={{marginTop:'14px'}}>
      <div>
        <div className="o-subcard-head"><strong>Grievances awaiting officer review</strong><span className="o-count">{humanReviewCases.length}</span></div>
        <ul className="o-queue">
          {humanReviewCases.map(c=>{
            const selected=c.grievance_id===selectedId;
            const restricted=!!c.sensitive;
            const protectedLocality=!!c.identity_hiding;
            const category=categories.find(x=>x.category_id===c.category_id);
            return <li key={c.grievance_id}>
              <button type="button" aria-pressed={selected} className={`o-queue-row${selected?' is-selected':''}`} onClick={()=>setSelectedId(c.grievance_id)}>
                <span className="o-queue-top"><strong>{c.grievance_id}</strong><StatusPill label={c.status}/></span>
                <span className="o-queue-desc">{c.sensitive||protectedLocality||category?.sensitive||category?.identity_hiding?'Protected details withheld.':c.description_redacted}</span>
                <span className="o-queue-meta">
                  <span>{category?`${category.category} — ${category.subcategory}`:c.category_id}</span>
                  {restricted&&<><span aria-hidden="true">·</span><span className="o-flag o-flag--amber">Sensitive review</span></>}
                  {protectedLocality&&<><span aria-hidden="true">·</span><span className="o-flag o-flag--navy">Identity protected</span></>}
                  {c.due_at&&<><span aria-hidden="true">·</span><span>Due {new Date(c.due_at).toLocaleDateString()}</span></>}
                </span>
              </button>
            </li>;
          })}
        </ul>
      </div>

      <div>
        {!selectedCase?<p className="micro" role="status">Select a human-review case to open its review panel.</p>:<>
          <div className="o-subcard" style={{marginTop:0}}>
            <div className="o-subcard-head"><strong className="o-mono">{selectedCase.grievance_id}</strong><StatusPill label={selectedCase.status}/></div>
            <div className="o-badges">
              {selectedCase.sensitive?<span className="o-flag o-flag--amber"><ShieldAlert size={13} aria-hidden="true"/> Sensitive — human review only</span>:null}
              {selectedCase.identity_hiding?<span className="o-flag o-flag--navy"><ShieldAlert size={13} aria-hidden="true"/> Identity protected</span>:null}
            </div>
            <p className="o-detail-desc">{protectedCase?'Protected details withheld.':selectedCase.description_redacted}</p>
            <dl className="o-fields">
              <div><dt>Category</dt><dd>{selectedCategory?`${selectedCategory.category} — ${selectedCategory.subcategory}`:selectedCase.category_id}</dd></div>
              <div><dt>Broad locality</dt><dd>{selectedCase.identity_hiding?'Protected — not shown':selectedCase.broad_location}</dd></div>
              <div><dt>Department</dt><dd>{selectedCase.department_id||'Not yet assigned'}</dd></div>
              <div><dt>Created</dt><dd>{formatTs(selectedCase.created_at)}</dd></div>
              <div><dt>Due date</dt><dd>{formatTs(selectedCase.due_at)}</dd></div>
              <div><dt>Sensitive case</dt><dd>{selectedCase.sensitive?'Yes — human review only':'No'}</dd></div>
            </dl>
          </div>

          <div className="o-subcard">
            <div className="o-subcard-head">
              <strong><History size={15} aria-hidden="true"/> Policy reasons & audit trace</strong>
              <button type="button" className="button secondary small" onClick={()=>onRefreshAudit?.()} disabled={!adminKey||auditLoading||!onRefreshAudit}>
                <RefreshCw size={14} aria-hidden="true"/> {auditLoading?'Loading…':'Refresh'}
              </button>
            </div>
            {auditDenied
              ?<p className="micro o-note">Policy reasons are unavailable: audit access denied (403).</p>
              :auditError
                ?<p className="micro o-note">Policy reasons could not be loaded: {auditError}</p>
                :auditLoading&&!audit
                  ?<p className="micro" role="status">Loading policy reasons…</p>
                  :!audit
                    ?<p className="micro o-note">Load the dashboard to retrieve the policy reasons recorded for this case.</p>
                    :caseEvents.length===0
                      ?<p className="micro o-note" role="status">No policy or routing events are recorded for this case yet.</p>
                      :<ul className="o-memory-list">
                        {caseEvents.map(e=><li key={e.event_id}>
                          <div className="o-memory-top">
                            <strong className="o-mono">{e.action}</strong>
                            {e.rule_code&&<span className="o-score">{e.rule_code}</span>}
                            <span className="micro">{e.actor}</span>
                          </div>
                          {!protectedCase&&e.reason&&<p className="micro">{e.reason}</p>}
                          <p className="micro o-mono">{formatTs(e.created_at)}</p>
                        </li>)}
                      </ul>}
            <p className="micro o-note">Reasons are recorded by the deterministic policy engine and router, not generated by a model.</p>
          </div>

          <div className="o-subcard">
            <div className="o-subcard-head">
              <strong><BrainCircuit size={15} aria-hidden="true"/> Supporting evidence (case memory)</strong>
              {!protectedCase&&<button type="button" className="button secondary small" onClick={()=>setEvidenceNonce(n=>n+1)} disabled={evidenceLoading||!adminKey}>Retry</button>}
            </div>
            {protectedCase
              ?<p className="micro o-note">Supporting evidence is unavailable for sensitive or identity-protected cases. The case-memory endpoint refuses protected records.</p>
              :evidenceLoading
                ?<p className="micro" role="status">Searching supporting historic cases…</p>
                :evidenceDenied
                  ?<p className="micro o-note">Supporting evidence lookup was not permitted for this case.</p>
                  :evidenceError
                    ?<p className="micro o-note">Supporting evidence could not be loaded: {evidenceError}</p>
                    :evidence?.grievance_id===selectedCase.grievance_id
                      ?<>
                        <p className="micro">Retrieval method · <code>{evidence.retrieval_mode}</code></p>
                        {evidence.supporting_cases.length===0
                          ?<p className="micro" role="status">No non-protected historic cases matched this grievance.</p>
                          :<ul className="o-memory-list">
                            {evidence.supporting_cases.map(s=><li key={s.historical_grievance_id}>
                              <div className="o-memory-top">
                                <strong className="o-mono">{s.historical_grievance_id}</strong>
                                <span className="o-score" title="Lexical similarity score">score {s.score}</span>
                                <StatusPill label={s.past_status}/>
                              </div>
                              <p className="micro">{s.basis}</p>
                              {s.resolution_text&&<p className="micro o-memory-res">{s.resolution_text}</p>}
                            </li>)}
                          </ul>}
                        <p className="micro o-note">Scores are deterministic lexical similarity, not model confidence. Historic matches are advisory.</p>
                      </>
                      :<p className="micro o-note" role="status">No supporting evidence loaded.</p>}
          </div>

          <div className="o-subcard">
            <div className="o-subcard-head"><strong>Authorized actions</strong></div>
            <div style={{display:'grid',gap:8}}>
              <label className="micro">Reviewer<input value={reviewer} onChange={e=>setReviewer(e.target.value)} /></label>
              <label className="micro">Reason<input value={reviewReason} onChange={e=>setReviewReason(e.target.value)} placeholder="Reason for review decision" /></label>
              <div className="action-row" style={{marginTop:0}}>
                <button type="button" className="button" onClick={()=>void handleReview('approve')} disabled={!adminKey||reviewBusy||!selectedCase}>
                  <FileCheck2 size={15} aria-hidden="true"/> {reviewBusy?'Working…':'Approve review & assign'}
                </button>
                <button type="button" className="button secondary" onClick={()=>void handleReview('escalate')} disabled={!adminKey||reviewBusy||!selectedCase}>
                  Escalate
                </button>
                <button type="button" className="button secondary" onClick={()=>onRefreshAudit?.()} disabled={!adminKey||auditLoading||!onRefreshAudit}>
                  <RefreshCw size={15} aria-hidden="true"/> Refresh audit
                </button>
              </div>
              <div className="action-row" style={{marginTop:0}}>
                <button type="button" className="button secondary" disabled>
                  <FileCheck2 size={15} aria-hidden="true"/> Complete work order — unavailable during human review
                </button>
                <button type="button" className="button secondary" onClick={()=>void handleClearDispute()} disabled={!adminKey||reviewBusy||!selectedCase||selectedCase.status!=='REOPENED'} title="Clear an open citizen dispute before corrective reassignment.">
                  Clear dispute
                </button>
              </div>
              {reviewMsg && <p className="micro" role="status">{reviewMsg}</p>}
              {reviewErr && <p className="micro o-note" role="alert">{reviewErr}</p>}
            </div>
            <p className="micro o-note">Approval creates/keeps an authorized work order and records reviewer identity + reason. Sensitive cases remain human-only and never auto-close.</p>
          </div>
        </>}
      </div>
    </div>;
  }

  return <section className="card o-card" id="human-review" aria-labelledby="review-heading">
    <div className="o-card-head">
      <div className="icon-heading"><ShieldAlert size={20} aria-hidden="true"/><h2 id="review-heading">Human Review Workbench</h2></div>
      <span className="o-count">{casesLoaded?`${humanReviewCases.length} awaiting review`:''}</span>
    </div>
    <p className="micro">Review grievances routed to HUMAN_REVIEW or REOPENED after citizen dispute. Policy reasons and supporting evidence are read from existing server records; no action bypasses authorization, and protected cases never auto-close.</p>
    {body}
  </section>;
}
