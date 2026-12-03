'use client';
import {useOfficerCopy} from '@/components/officer/officer-copy';
import {type ReactNode} from 'react';
import {BrainCircuit,ShieldAlert,Search} from 'lucide-react';
import type{CaseMemoryResult} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type CaseMemoryProps={
  caseId:string;
  onCaseIdChange:(v:string)=>void;
  memory:CaseMemoryResult|null;
  loading:boolean;
  error:string|null;
  denied:boolean;
  canLoad:boolean;
  onSearch:()=>void;
};

export default function CaseMemory({caseId,onCaseIdChange,memory,loading,error,denied,canLoad,onSearch}:CaseMemoryProps){
  const {locale,t,statusLabel}=useOfficerCopy();
  let body:ReactNode=null;
  if(loading){
    body=<div aria-live="polite"><p className="micro" role="status">{t("Searching historic cases…")}</p><div className="o-skeleton" aria-hidden="true"/></div>;
  }else if(error){
    body=<div className={`o-state ${denied?'o-state--denied':'o-state--error'}`} role="status">
      {denied&&<ShieldAlert size={19} aria-hidden="true"/>}
      <div><strong>{denied?t("Lookup not permitted."):t("Case memory could not be loaded.")}</strong><p className="micro">{error}</p></div>
    </div>;
  }else if(memory){
    const isSemantic = memory.retrieval_mode === 'SEMANTIC_RAG' || memory.is_semantic_rag === true;
    body=<div className="o-memory">
      <p className="micro">
        <strong>{isSemantic ? 'Semantic RAG' : 'Lexical fallback — not vector RAG'}</strong>
        {' '}· <code>{memory.retrieval_mode}</code>
      </p>
      {(memory.model || memory.retrieval_status || memory.fallback_reason || memory.threshold != null) && (
        <p className="micro">
          {memory.model ? <>Model: <code>{memory.model}</code></> : null}
          {memory.retrieval_status ? <> {memory.model ? '· ' : ''}Status: {memory.retrieval_status}</> : null}
          {memory.threshold != null ? <> {memory.model || memory.retrieval_status ? '· ' : ''}Threshold: {String(memory.threshold)}</> : null}
          {memory.fallback_reason ? <> · Fallback: {memory.fallback_reason}</> : null}
        </p>
      )}
      {memory.supporting_cases.length===0
        ? <p className="micro" role="status">{t("No non-protected historic cases matched this grievance.")}</p>
        : <ul className="o-memory-list">
            {memory.supporting_cases.map(s=><li key={s.historical_grievance_id}>
              <div className="o-memory-top">
                <strong className="o-mono">{s.historical_grievance_id}</strong>
                <span className="o-score" title={isSemantic ? 'Similarity score' : t("Lexical similarity score (baseline)")}>{t("score")} {s.score}</span>
                <StatusPill label={s.past_status}/>
              </div>
              <p className="micro">{s.basis}</p>
              {s.resolution_text&&<p className="micro o-memory-res">{s.resolution_text}</p>}
            </li>)}
          </ul>}
      <p className="micro o-note">{isSemantic
        ? t("Historical matches are advisory and filtered for protection. Policy controls permitted actions.")
        : t("Scores combine shared terms, category and broad locality. Historical matches are advisory. Policy controls permitted actions.")}</p>
    </div>;
  }else{
    body=<p className="micro" role="status">{t("Enter a non-sensitive grievance ID (or pick one from the queue) to retrieve supporting historic cases.")}</p>;
  }

  return <section className="card o-card" id="memory" aria-labelledby="memory-heading">
    <div className="o-card-head">
      <div className="icon-heading"><BrainCircuit size={20} aria-hidden="true"/><h2 id="memory-heading">{t("Case memory")}</h2></div>
    </div>
    <p className="micro">{t("Privacy-filtered retrieval over historic cases. Protected cases are refused by the backend.")}</p>
    <div className="o-form">
      <label className="field o-field"><span>{t("Grievance ID")}</span>
        <input value={caseId} onChange={e=>onCaseIdChange(e.target.value)} placeholder="NIV-..." maxLength={64} className="o-mono"/>
      </label>
      <div className="action-row">
        <button type="button" className="button secondary" onClick={onSearch} disabled={!canLoad||!caseId.trim()||loading}>
          <Search size={16}/> {loading?t("Searching…"):t("Find supporting past cases")}
        </button>
      </div>
    </div>
    {body}
  </section>;
}
