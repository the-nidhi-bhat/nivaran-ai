'use client';
import {useState} from 'react';
import {Network,Plus,ShieldAlert,RefreshCw,Search} from 'lucide-react';
import type{Category,IncidentGroupDetail,OfficerCase} from '@/lib/api';
import {ApiError,createIncidentGroup,getIncidentGroup,addIncidentMember} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type IncidentEvidenceCardProps={
  adminKey:string;
  onAccessDenied?:()=>void;
  grievanceId?:string|null;
  cases?:OfficerCase[];
  categories?:Category[];
  onSelectCase?:(gid:string)=>void;
};

type ErrorKind='unauthorized'|'unavailable'|'notfound'|'conflict'|'other';
type ErrorState={kind:ErrorKind;message:string};

function formatTs(iso?:string|null){
  if(!iso)return '—';
  const d=new Date(iso);
  return Number.isNaN(d.getTime())?iso:d.toLocaleString();
}

function toErrorState(error:unknown):ErrorState{
  if(error instanceof ApiError){
    if(error.status===401||error.status===403)return {kind:'unauthorized',message:error.message};
    if(error.status===409)return {kind:'conflict',message:error.message};
    if(error.status===404){
      const message=error.message||'';
      if(/^not found$/i.test(message.trim()))return {kind:'unavailable',message:'Incident endpoints are not available on this backend build.'};
      return {kind:'notfound',message};
    }
    if(error.status===405||error.status===501)return {kind:'unavailable',message:'Incident endpoints are not available on this backend build.'};
    return {kind:'other',message:error.message||`Request failed (${error.status}).`};
  }
  if(error instanceof Error)return {kind:'unavailable',message:error.message};
  return {kind:'other',message:String(error)};
}

export default function IncidentEvidenceCard({adminKey,onAccessDenied,grievanceId,cases=[],categories=[],onSelectCase}:IncidentEvidenceCardProps){
  const [newIncidentId,setNewIncidentId]=useState('');
  const [newRationale,setNewRationale]=useState('');
  const [openId,setOpenId]=useState('');
  const [active,setActive]=useState<IncidentGroupDetail|null>(null);
  const [newMemberId,setNewMemberId]=useState('');
  const [busy,setBusy]=useState<null|'create'|'open'|'refresh'|'add'>(null);
  const [error,setError]=useState<ErrorState|null>(null);
  const [success,setSuccess]=useState<string|null>(null);

  const canUse=!!adminKey.trim();

  function handleError(error:unknown){
    const next=toErrorState(error);
    setError(next);
    if(next.kind==='unauthorized'){
      setActive(null);
      setSuccess(null);
      onAccessDenied?.();
    }
  }

  async function handleCreate(e:React.FormEvent){
    e.preventDefault();
    const id=newIncidentId.trim();
    const rationale=newRationale.trim();
    if(!canUse||!id||!rationale)return;
    setBusy('create');setError(null);setSuccess(null);
    try{
      const created=await createIncidentGroup(id,rationale,adminKey);
      setActive({...created,members:[]});
      setOpenId(created.incident_id);
      setNewIncidentId('');setNewRationale('');
      let refreshNote='';
      try{
        const detail=await getIncidentGroup(created.incident_id,adminKey);
        setActive(detail);
      }catch(refreshError){
        if(toErrorState(refreshError).kind==='unauthorized')throw refreshError;
        refreshNote=` Linked grievances could not be refreshed: ${toErrorState(refreshError).message}`;
      }
      setSuccess(`Incident ${created.incident_id} created with status ${created.status}.${refreshNote}`);
    }catch(e){
      handleError(e);
    }finally{
      setBusy(null);
    }
  }

  async function handleOpen(e:React.FormEvent){
    e.preventDefault();
    const id=openId.trim();
    if(!canUse||!id)return;
    setBusy('open');setError(null);setSuccess(null);
    try{
      const detail=await getIncidentGroup(id,adminKey);
      setActive(detail);
      setOpenId(detail.incident_id);
      setSuccess(`Incident ${detail.incident_id} loaded with status ${detail.status}.`);
    }catch(e){
      handleError(e);
    }finally{
      setBusy(null);
    }
  }

  async function handleRefresh(){
    const id=active?.incident_id;
    if(!canUse||!id)return;
    setBusy('refresh');setError(null);setSuccess(null);
    try{
      const detail=await getIncidentGroup(id,adminKey);
      setActive(detail);
      setSuccess(`Incident ${detail.incident_id} refreshed.`);
    }catch(e){
      handleError(e);
    }finally{
      setBusy(null);
    }
  }

  async function handleAddMember(e:React.FormEvent){
    e.preventDefault();
    const id=active?.incident_id;
    const gid=newMemberId.trim();
    if(!canUse||!id||!gid)return;
    setBusy('add');setError(null);setSuccess(null);
    try{
      const result=await addIncidentMember(id,gid,adminKey);
      setNewMemberId('');
      let detail:IncidentGroupDetail|null=null;
      let refreshNote='';
      try{
        detail=await getIncidentGroup(id,adminKey);
        setActive(detail);
      }catch(refreshError){
        if(toErrorState(refreshError).kind==='unauthorized')throw refreshError;
        refreshNote=` Linked grievances could not be refreshed: ${toErrorState(refreshError).message}`;
      }
      const count=detail?.members.length;
      setSuccess(`${result.grievance_id} linked to incident ${id}.${count!==undefined?` ${count} linked grievance${count===1?'':'s'} recorded.`:''} Individual identities and statuses remain separate.${refreshNote}`);
    }catch(e){
      handleError(e);
    }finally{
      setBusy(null);
    }
  }

  const showRationale=active?.members.every(member=>{
    const record=cases.find(c=>c.grievance_id===member.grievance_id);
    const category=categories.find(c=>c.category_id===(record?.category_id||member.category_id));
    return !!category&&!category.sensitive&&!category.identity_hiding&&
      !member.sensitive&&!member.identity_hiding&&!record?.sensitive&&!record?.identity_hiding;
  });

  const loadingLabel=busy==='create'?'Creating incident…':busy==='open'?'Opening incident…':busy==='refresh'?'Refreshing incident…':busy==='add'?'Adding grievance…':null;

  return <section className="card o-card" id="incident-evidence" aria-labelledby="incident-heading">
    <div className="o-card-head">
      <div className="icon-heading"><Network size={20} aria-hidden="true"/><h2 id="incident-heading">Incident Evidence Card</h2></div>
      <StatusPill label={active?.status||'REVIEW_REQUIRED'} tone={active?undefined:'amber'}/>
    </div>
    <p className="micro">Group related complaints into an incident for shared review. Linking records evidence only—individual grievances keep their own references, statuses and decisions, and nothing is merged, closed or deleted.</p>

    {!canUse&&<div className="o-state" role="status"><ShieldAlert size={19} aria-hidden="true"/>
      <p className="micro">Enter the demo officer key and load the dashboard to create or inspect incident groups.</p></div>}

    <div className="o-form" style={{marginTop:'14px'}}>
      <form onSubmit={handleCreate}>
        <label className="field o-field"><span>New incident group ID</span>
          <input value={newIncidentId} onChange={e=>setNewIncidentId(e.target.value)} placeholder="e.g. INC-001" maxLength={64} className="o-mono" disabled={!canUse||!!busy}/>
        </label>
        <label className="field o-field"><span>Grouping rationale</span>
          <textarea value={newRationale} onChange={e=>setNewRationale(e.target.value)} rows={2} placeholder="Why do these complaints belong together?" maxLength={1000} disabled={!canUse||!!busy}/>
        </label>
        <div className="action-row" style={{marginTop:'8px'}}>
          <button type="submit" className="button primary" disabled={!canUse||!!busy||!newIncidentId.trim()||!newRationale.trim()}>
            <Plus size={15} aria-hidden="true"/> {busy==='create'?'Creating…':'Create incident group'}
          </button>
        </div>
      </form>

      <form onSubmit={handleOpen} style={{marginTop:'12px'}}>
        <label className="field o-field"><span>Open existing incident</span>
          <input value={openId} onChange={e=>setOpenId(e.target.value)} placeholder="Enter incident ID" maxLength={64} className="o-mono" disabled={!canUse||!!busy}/>
        </label>
        <div className="action-row" style={{marginTop:'8px'}}>
          <button type="submit" className="button secondary" disabled={!canUse||!!busy||!openId.trim()}>
            <Search size={15} aria-hidden="true"/> {busy==='open'?'Opening…':'Open incident'}
          </button>
          {active&&<button type="button" className="button secondary" onClick={handleRefresh} disabled={!canUse||!!busy}>
            <RefreshCw size={15} aria-hidden="true"/> {busy==='refresh'?'Refreshing…':'Refresh incident'}
          </button>}
        </div>
      </form>
    </div>

    {loadingLabel&&<p className="micro" role="status" aria-live="polite">{loadingLabel}</p>}

    {error&&(error.kind==='unauthorized'
      ?<div className="o-state o-state--denied" role="status"><ShieldAlert size={19} aria-hidden="true"/>
        <div><strong>Incident access denied (403).</strong><p className="micro">{error.message}</p></div></div>
      :<div className={`o-state ${error.kind==='unavailable'?'o-state--denied':'o-state--error'}`} role="status">
        <div><strong>{error.kind==='unavailable'?'Incident endpoints unavailable.':error.kind==='notfound'?'Incident not found.':error.kind==='conflict'?'Incident already exists.':'Incident action failed.'}</strong>
          <p className="micro">{error.message}</p>
          {error.kind==='unavailable'&&<p className="micro">These actions require the verified backend-core incident contracts.</p>}
        </div></div>)}
    {success&&<p className="notice" role="status">{success}</p>}

    {!active
      ?<div className="o-state" role="status"><Network size={19} aria-hidden="true"/>
        <p className="micro">No incident is open. Create an incident group or open an existing incident ID to inspect its linked grievances.</p></div>
      :<div className="o-subcard" style={{marginTop:'14px'}}>
        <div className="o-subcard-head">
          <strong>Incident <span className="o-mono">{active.incident_id}</span></strong>
          <StatusPill label={active.status}/>
        </div>
        <dl className="o-fields o-fields--tight">
          <div><dt>Incident reference</dt><dd className="o-mono">{active.incident_id}</dd></div>
          <div><dt>Current status</dt><dd>{active.status}</dd></div>
          <div><dt>Created</dt><dd>{formatTs(active.created_at)}</dd></div>
          <div><dt>Linked grievances</dt><dd>{active.members.length}</dd></div>
        </dl>

        <div className="o-subcard" style={{marginTop:'12px'}}>
          <div className="o-subcard-head"><strong>Grouping rationale</strong></div>
          <p className="micro o-detail-desc" style={{marginBottom:0}}>{showRationale?(active.rationale||'No rationale recorded.'):'Rationale withheld for protected or unclassified grievances.'}</p>
        </div>

        <form onSubmit={handleAddMember} style={{marginTop:'12px'}}>
          <label className="field o-field"><span>Add grievance to this incident</span>
            <input value={newMemberId} onChange={e=>setNewMemberId(e.target.value)} placeholder="Grievance ID (e.g. NIV-...)" maxLength={64} className="o-mono" disabled={!canUse||!!busy}/>
          </label>
          <div className="action-row" style={{marginTop:'8px'}}>
            <button type="submit" className="button secondary" disabled={!canUse||!!busy||!newMemberId.trim()}>
              <Plus size={15} aria-hidden="true"/> {busy==='add'?'Adding…':'Add grievance'}
            </button>
            {grievanceId&&<button type="button" className="button secondary small" onClick={()=>setNewMemberId(grievanceId)} disabled={!!busy}>
              Use selected case
            </button>}
          </div>
        </form>

        <div className="o-subcard-head" style={{marginTop:'14px'}}><strong>Linked grievances & supporting evidence</strong><span className="o-count">{active.members.length}</span></div>
        {active.members.length===0
          ?<p className="micro" role="status">No grievances are linked to this incident yet. Add a grievance ID above; each ticket keeps its own identity and status.</p>
          :<ul className="o-memory-list">
            {active.members.map(member=>{
              const queueCase=cases.find(c=>c.grievance_id===member.grievance_id);
              const categoryId=member.category_id||queueCase?.category_id;
              const category=categories.find(c=>c.category_id===categoryId);
              const status=member.status||queueCase?.status||'';
              const sensitive=!!member.sensitive||!!queueCase?.sensitive||!!category?.sensitive;
              const identityProtected=!!member.identity_hiding||!!queueCase?.identity_hiding||!!category?.identity_hiding;
              const locality=sensitive||identityProtected||!category?'Protected — not shown':(member.broad_location||queueCase?.broad_location||'Not recorded');
              const summary=identityProtected||!category?'Identity protected — summary withheld.':sensitive?'Sensitive case — details restricted in this view.':(member.description_redacted||queueCase?.description_redacted||'No redacted summary available.');
              return <li key={member.grievance_id}>
                <div className="o-memory-top">
                  <strong className="o-mono">{member.grievance_id}</strong>
                  {status&&<StatusPill label={status}/>}
                  {sensitive&&<span className="o-flag o-flag--amber"><ShieldAlert size={13} aria-hidden="true"/> Sensitive</span>}
                  {identityProtected&&<span className="o-flag o-flag--navy"><ShieldAlert size={13} aria-hidden="true"/> Identity protected</span>}
                </div>
                <p className="micro">{category?`${category.category} — ${category.subcategory}`:(categoryId||'Category not recorded')} · {locality}</p>
                <p className="micro">{summary}</p>
                {queueCase?.department_id&&<p className="micro">Department · {queueCase?.department_id}{queueCase?.due_at?` · Due ${formatTs(queueCase.due_at)}`:''}</p>}
                <div className="action-row" style={{marginTop:'6px'}}>
                  {queueCase&&onSelectCase
                    ?<button type="button" className="button secondary small" onClick={()=>onSelectCase(member.grievance_id)}>Inspect in case detail</button>
                    :<span className="micro">Not present in the current officer queue.</span>}
                </div>
              </li>;
            })}
          </ul>}
        <p className="micro o-note">Linking preserves every grievance reference and status. This card never approves, rejects, merges, deletes or closes individual grievances.</p>
      </div>}
  </section>;
}
