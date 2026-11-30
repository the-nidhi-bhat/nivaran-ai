'use client';
import {useState} from 'react';
import {ShieldAlert,Timer} from 'lucide-react';
import type{CaseMemoryResult} from '@/lib/api';
import {agentRun,getCaseMemory} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type HumanReviewWorkbenchProps={
  adminKey:string;
  grievanceId?:string|null;
};

type ActionDef={
  value:string;
  label:string;
  needsToken:boolean;
  blocked?:boolean;
};

const ACTIONS:ActionDef[]=[
  {value:'complete_work_order',label:'Complete work order (officer assertion)',needsToken:false},
  {value:'get_case_status',label:'Get case status & audit trace',needsToken:false},
  {value:'clear_dispute',label:'Clear dispute (blocked - backend not operational)',needsToken:false,blocked:true},
];

type ActionType=ActionDef['value'];

export default function HumanReviewWorkbench({adminKey,grievanceId}:HumanReviewWorkbenchProps){
  const [action,setAction]=useState<ActionType>('get_case_status');
  const [payload,setPayload]=useState<Record<string,string>>({});
  const [result,setResult]=useState<Record<string,unknown>|null>(null);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState<string|null>(null);
  const [caseMemory,setCaseMemory]=useState<CaseMemoryResult|null>(null);

  const selectedAction=ACTIONS.find(a=>a.value===action);

  async function handleRun(e:React.FormEvent){
    e.preventDefault();
    setError(null);setResult(null);setCaseMemory(null);setLoading(true);
    try{
      const cleanPayload=Object.fromEntries(Object.entries(payload).filter(([,v])=>v!==''&&v!==null));
      const r=await agentRun(action,cleanPayload,undefined,adminKey);
      setResult(r);
      // Also fetch case memory if we have a grievance id
      if(grievanceId){
        try{
          setCaseMemory(await getCaseMemory(grievanceId,adminKey));
        }catch{}
      }
    }catch(e:any){
      setError(e instanceof Error?e.message:String(e));
    }finally{setLoading(false);}
  }

  return <section className="card o-card" id="human-review" aria-labelledby="review-heading">
    <div className="o-card-head">
      <div className="icon-heading"><ShieldAlert size={20} aria-hidden="true"/><h2 id="review-heading">Human Review Workbench</h2></div>
    </div>
    <p className="micro">Authorized agent actions through the backend\u2019s deterministic agent runner. Every action is policy-checked and audit-logged\u2014nothing bypasses authorization or modifies restricted records.</p>

    <div className="o-form" style={{marginTop:'10px'}}>
      <label className="field o-field"><span>Action</span>
        <select value={action} onChange={e=>{setAction(e.target.value);setPayload({});}} disabled={loading}>
          {ACTIONS.map(a=><option key={a.value} value={a.value} disabled={a.blocked}>{a.label}{a.blocked?' \u2014 blocked':''}</option>)}
        </select>
      </label>
      {selectedAction&&(
        <>
        {selectedAction.value==='complete_work_order'&&(
          <>
          <label className="field o-field"><span>Work order ID</span><input value={payload.orderId??''} onChange={e=>setPayload({...payload,orderId:e.target.value})} placeholder="e2b82f00-..." className="o-mono"/></label>
          <label className="field o-field"><span>Completion note</span><input value={payload.completionNote??''} onChange={e=>setPayload({...payload,completionNote:e.target.value})} placeholder="Describe what was done" minLength={15}/></label>
          </>
        )}
        {selectedAction.value==='get_case_status'&&(
          <>
          <label className="field o-field"><span>Grievance ID</span><input value={payload.grievanceId??(grievanceId??'')} onChange={e=>setPayload({...payload,grievanceId:e.target.value})} placeholder="NIV-..." className="o-mono"/></label>
          </>
        )}
        {selectedAction.value==='clear_dispute'&&(
          <>
          <label className="field o-field"><span>Grievance ID</span><input value={payload.grievanceId??(grievanceId??'')} onChange={e=>setPayload({...payload,grievanceId:e.target.value})} placeholder="NIV-..." className="o-mono"/></label>
          <p className="micro o-note">Clear dispute is blocked on the backend (returns HTTP 500). Not available.</p>
          </>
        )}
        </>
      )}
      <div className="action-row" style={{marginTop:'10px'}}>
        <button type="submit" className="button primary" onClick={handleRun} disabled={loading||selectedAction?.blocked}>
          <Timer size={15} aria-hidden="true"/> Run {action.replace(/_/g,' ')}
        </button>
      </div>
    </div>

    {error&&<p className="notice" style={{marginTop:'10px'}}>{error}</p>}
    {result&&(
      <div className="o-subcard" style={{marginTop:'12px'}}>
        <div className="o-subcard-head"><strong>Result</strong></div>
        <pre className="o-mono" style={{whiteSpace:'pre-wrap',fontSize:'12px',margin:0,background:'#F9FBFD',padding:'10px',borderRadius:'8px',border:'1px solid var(--o-line)'}}>{JSON.stringify(result,null,2)}</pre>
      </div>
      )}
    {caseMemory&&(
      <div className="o-subcard" style={{marginTop:'12px'}}>
        <div className="o-subcard-head"><strong>Case memory (lexical baseline)</strong></div>
        <p className="micro">{caseMemory.retrieval_mode}</p>
        <ul className="o-memory-list" style={{marginTop:'8px'}}>
          {caseMemory.supporting_cases.length===0?<p className="micro" role="status">No supporting historical cases.</p>:
          caseMemory.supporting_cases.map(s=><li key={s.historical_grievance_id}>
            <div className="o-memory-top"><strong className="o-mono">{s.historical_grievance_id}</strong><span className="o-score" title="Lexical similarity score">score {s.score}</span><StatusPill label={s.past_status}/></div>
            <p className="micro">{s.basis}</p>
            {s.resolution_text&&<p className="micro">{s.resolution_text}</p>}
          </li>)}
        </ul>
        <p className="micro o-note">Scores are deterministic lexical similarity, not model confidence.</p>
      </div>
      )}
  </section>;
}
