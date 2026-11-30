'use client';
import {useState} from 'react';
import {ShieldAlert,Timer} from 'lucide-react';
import type{CaseMemoryResult} from '@/lib/api';
import {agentRun,getCaseMemory} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type HumanReviewWorkbenchProps={
  key:string;
  grievanceId?:string|null;
  citizenToken?:string|null;
};

const ACTIONS=[
  {value:'confirm_complaint',label:'Confirm complaint (DRAFT \u2192 ASSIGNED/HUMAN_REVIEW)',needsToken:true},
  {value:'submit_feedback',label:'Submit feedback (fixed / dispute)',needsToken:true},
  {value:'complete_work_order',label:'Complete work order (officer assertion)',needsToken:false},
  {value:'get_case_status',label:'Get case status & audit trace',needsToken:false},
  {value:'clear_dispute',label:'Clear dispute (authorized admin only)',needsToken:false},
] as const;

export default function HumanReviewWorkbench({key,grievanceId,citizenToken}:HumanReviewWorkbenchProps){
  const [action,setAction]=useState<string>('get_case_status');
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
      const body:any={action,payload:Object.fromEntries(Object.entries(payload).filter(([,v])=>v!=''))};
      if(citizenToken)body.citizen_token=citizenToken;
      const r=await agentRun(action,body,citizenToken??undefined,key);
      setResult(r);
      // Also fetch case memory if we have a grievance id
      if(grievanceId){
        try{
          setCaseMemory(await getCaseMemory(grievanceId,key));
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
          {ACTIONS.map(a=><option key={a.value} value={a.value} disabled={a.needsToken&&!citizenToken}>{a.label}{a.needsToken&&!citizenToken?' \u2014 citizen token required':''}</option>)}
        </select>
      </label>
      {selectedAction&&(
        <>
        {selectedAction.value==='confirm_complaint'&&(
          <>
          <label className="field o-field"><span>Grievance ID</span><input value={payload.grievanceId??(grievanceId??'')} onChange={e=>setPayload({...payload,grievanceId:e.target.value})} placeholder="NIV-..." className="o-mono"/></label>
          <label className="field o-field"><span>Citizen token</span><input value={payload.citizenToken??citizenToken??''} onChange={e=>setPayload({...payload,citizenToken:e.target.value})} type="password" placeholder="Private tracking token"/></label>
          </>
        )}
        {selectedAction.value==='submit_feedback'&&(
          <>
          <label className="field o-field"><span>Grievance ID</span><input value={payload.grievanceId??(grievanceId??'')} onChange={e=>setPayload({...payload,grievanceId:e.target.value})} placeholder="NIV-..." className="o-mono"/></label>
          <label className="field o-field"><span>Citizen token</span><input value={payload.citizenToken??citizenToken??''} onChange={e=>setPayload({...payload,citizenToken:e.target.value})} type="password" placeholder="Private tracking token"/></label>
          <label className="field o-field"><span>Fixed?</span><select value={payload.fixed??'true'} onChange={e=>setPayload({...payload,fixed:e.target.value})}><option value="true">Yes, fixed</option><option value="false">Not fixed / dispute</option></select></label>
          <label className="field o-field"><span>Note</span><input value={payload.note??''} onChange={e=>setPayload({...payload,note:e.target.value})} placeholder="Optional note"/></label>
          </>
        )}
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
          </>
        )}
        </>
      )}
      <div className="action-row" style={{marginTop:'10px'}}>
        <button type="submit" className="button primary" onClick={handleRun} disabled={loading||(selectedAction?.needsToken&&!citizenToken)}>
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
