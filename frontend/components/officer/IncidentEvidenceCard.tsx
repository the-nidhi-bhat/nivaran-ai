'use client';
import {useEffect,useRef,useState} from 'react';
import {Network,Plus,ShieldAlert} from 'lucide-react';
import type{IncidentGroupDetail,IncidentMember} from '@/lib/api';
import {createIncidentGroup,getIncidentGroup,addIncidentMember,listIncidentMembers} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type IncidentEvidenceCardProps={
  adminKey:string;
  grievanceId?:string|null;
};

export default function IncidentEvidenceCard({adminKey,grievanceId}:IncidentEvidenceCardProps){
  const [groups,setGroups]=useState<IncidentGroupDetail[]>([]);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState<string|null>(null);
  const [newIncidentId,setNewIncidentId]=useState('');
  const [newRationale,setNewRationale]=useState('');
  const [selectedGroup,setSelectedGroup]=useState<string|null>(null);
  const [newMemberId,setNewMemberId]=useState('');

  useEffect(()=>{
    if(!adminKey)return;
    setLoading(true);setError(null);
    // We cannot list all groups without a list endpoint; groups are discovered per-incident.
    // If a grievance is provided, try to find groups containing it is not supported by backend;
    // instead we show the create form and any group the user opens.
    setLoading(false);
  },[adminKey]);

  async function handleCreate(e:React.FormEvent){
    e.preventDefault();
    if(!newIncidentId.trim()||!newRationale.trim())return;
    setError(null);
    try{
      const g=await createIncidentGroup(newIncidentId.trim(),newRationale.trim(),adminKey);
      setGroups([{...g,members:[]},...groups]);
      setNewIncidentId('');setNewRationale('');
      if(!selectedGroup)setSelectedGroup(g.incident_id);
    }catch(e:any){
      setError(e instanceof Error?e.message:String(e));
    }
  }

  async function handleOpen(id:string){
    setError(null);setLoading(true);
    try{
      const g=await getIncidentGroup(id,adminKey);
      setGroups(prev=>prev.some(x=>x.incident_id===id)?prev.map(x=>x.incident_id===id?g:x):[g,...prev]);
      setSelectedGroup(id);
    }catch(e:any){
      setError(e instanceof Error?e.message:String(e));
    }finally{setLoading(false);}
  }

  async function handleAddMember(e:React.FormEvent){
    e.preventDefault();
    if(!selectedGroup||!newMemberId.trim())return;
    setError(null);
    try{
      await addIncidentMember(selectedGroup,newMemberId.trim(),adminKey);
      setNewMemberId('');
      await handleOpen(selectedGroup);
    }catch(e:any){
      setError(e instanceof Error?e.message:String(e));
    }
  }

  const group=selectedGroup?groups.find(g=>g.incident_id===selectedGroup):undefined;
  const members=group?.members??[];

  return <section className="card o-card" id="incident-evidence" aria-labelledby="incident-heading">
    <div className="o-card-head">
      <div className="icon-heading"><Network size={20} aria-hidden="true"/><h2 id="incident-heading">Incident Evidence Card</h2></div>
      <StatusPill label="REVIEW_REQUIRED" tone="amber"/>
    </div>
    <p className="micro">Group related complaints into an incident for shared review. Individual tickets keep their own references\u2014nothing is merged or closed silently.</p>

    <div className="o-form" style={{marginTop:'14px'}}>
      <form onSubmit={handleCreate} className="o-form">
        <label className="field o-field"><span>New incident group ID</span>
          <input value={newIncidentId} onChange={e=>setNewIncidentId(e.target.value)} placeholder="e.g. INC-001" maxLength={64} className="o-mono"/>
        </label>
        <label className="field o-field"><span>Reason / rationale</span>
          <textarea value={newRationale} onChange={e=>setNewRationale(e.target.value)} rows={2} placeholder="Why do these complaints belong together?" maxLength={1000}/>
        </label>
        <div className="action-row" style={{marginTop:'8px'}}>
          <button type="submit" className="button primary" disabled={loading||!newIncidentId.trim()||!newRationale.trim()}>
            <Plus size={15} aria-hidden="true"/> Create incident group
          </button>
        </div>
      </form>
      {error&&<p className="notice" style={{marginTop:'8px'}}>{error}</p>}
      <label className="field o-field"><span>Open existing incident</span>
          <input value={selectedGroup??''} onChange={e=>setSelectedGroup(e.target.value||null)} placeholder="Enter incident ID" maxLength={64} className="o-mono"/>
      </label>
      <div className="action-row" style={{marginTop:'8px'}}>
        <button type="button" className="button secondary" onClick={()=>selectedGroup?handleOpen(selectedGroup):setError('Enter an incident ID first')}>Open incident</button>
      </div>
    </div>

    {group&&(
      <>
      <div className="o-subcard" style={{marginTop:'14px'}}>
        <div className="o-subcard-head">
          <strong>Incident {group.incident_id}</strong><span className="o-pill o-pill--neutral">{group.status}</span>
        </div>
        <p className="micro">{group.rationale}</p>
        <p className="micro o-mono">Created {new Date(group.created_at).toLocaleString()}</p>
        <label className="field o-field" style={{marginTop:'10px'}}><span>Add grievance to this incident</span>
          <input value={newMemberId} onChange={e=>setNewMemberId(e.target.value)} placeholder="Grievance ID (e.g. NIV-...)" maxLength={64} className="o-mono"/>
        </label>
        <div className="action-row" style={{marginTop:'8px'}}>
          <button type="button" className="button secondary" onClick={handleAddMember} disabled={loading||!selectedGroup||!newMemberId.trim()}>
            <Plus size={15} aria-hidden="true"/> Add grievance
          </button>
        </div>
        <ul className="o-memory-list" style={{marginTop:'12px'}}>
          {members.length===0?<p className="micro" role="status">No grievances in this incident yet.</p>:
          members.map(m=><li key={m.grievance_id}>
            <div className="o-memory-top">
              <strong className="o-mono">{m.grievance_id}</strong>
              <StatusPill label={m.status}/>
              {m.sensitive?<span className="o-flag o-flag--navy">Identity protected</span>:null}
            </div>
            <p className="micro">{m.category_id} \u00b7 {m.broad_location}</p>
            <p className="micro">{m.description_redacted}</p>
          </li>)}
        </ul>
      </div>
      </>
      )}
    {loading&&<p className="micro" role="status">Loading\u2026</p>}
  </section>;
}