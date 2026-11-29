'use client';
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
  let body:ReactNode=null;
  if(loading){
    body=<div aria-live="polite"><p className="micro" role="status">Searching historic cases…</p><div className="o-skeleton" aria-hidden="true"/></div>;
  }else if(error){
    body=<div className={`o-state ${denied?'o-state--denied':'o-state--error'}`} role="status">
      {denied&&<ShieldAlert size={19} aria-hidden="true"/>}
      <div><strong>{denied?'Lookup not permitted.':'Case memory could not be loaded.'}</strong><p className="micro">{error}</p></div>
    </div>;
  }else if(memory){
    body=<div className="o-memory">
      <p className="micro">retrieval_mode: <code>{memory.retrieval_mode}</code> — not vector RAG.</p>
      {memory.supporting_cases.length===0
        ? <p className="micro" role="status">No non-protected historic cases matched this grievance.</p>
        : <ul className="o-memory-list">
            {memory.supporting_cases.map(s=><li key={s.historical_grievance_id}>
              <div className="o-memory-top">
                <strong className="o-mono">{s.historical_grievance_id}</strong>
                <span className="o-score" title="Lexical similarity score (baseline)">score {s.score}</span>
                <StatusPill label={s.past_status}/>
              </div>
              <p className="micro">{s.basis}</p>
              {s.resolution_text&&<p className="micro o-memory-res">{s.resolution_text}</p>}
            </li>)}
          </ul>}
      <p className="micro o-note">Scores are deterministic lexical similarity, not model confidence. Never merged into the current case.</p>
    </div>;
  }else{
    body=<p className="micro" role="status">Enter a non-sensitive grievance ID (or pick one from the queue) to retrieve supporting historic cases.</p>;
  }

  return <section className="card o-card" id="memory" aria-labelledby="memory-heading">
    <div className="o-card-head">
      <div className="icon-heading"><BrainCircuit size={20} aria-hidden="true"/><h2 id="memory-heading">Case memory</h2></div>
    </div>
    <p className="micro">Privacy-filtered lexical retrieval over historic cases. Protected cases are refused by the backend.</p>
    <div className="o-form">
      <label className="field o-field"><span>Grievance ID</span>
        <input value={caseId} onChange={e=>onCaseIdChange(e.target.value)} placeholder="NIV-..." maxLength={64} className="o-mono"/>
      </label>
      <div className="action-row">
        <button type="button" className="button secondary" onClick={onSearch} disabled={!canLoad||!caseId.trim()||loading}>
          <Search size={16}/> {loading?'Searching…':'Find supporting past cases'}
        </button>
      </div>
    </div>
    {body}
  </section>;
}
