'use client';
import {useCallback,useEffect,useRef,useState} from 'react';
import type{FormEvent,ReactNode} from 'react';
import {ClipboardList,Inbox,RefreshCw,ShieldAlert} from 'lucide-react';
import type{Notification} from '@/lib/api';
import {ApiError,createNotification,listNotifications} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type NotificationsPanelProps={
  adminKey:string;
  onAccessDenied?:()=>void;
  grievanceId?:string|null;
};

type ErrorKind='unauthorized'|'unavailable'|'other';
type ErrorState={kind:ErrorKind;message:string};
type Scope='all'|'selected';

function formatTs(iso?:string|null){
  if(!iso)return '—';
  const d=new Date(iso);
  return Number.isNaN(d.getTime())?iso:d.toLocaleString();
}

function toErrorState(error:unknown):ErrorState{
  if(error instanceof ApiError){
    if(error.status===401||error.status===403)return {kind:'unauthorized',message:error.message};
    if(error.status===404){
      const message=error.message||'';
      if(/^not found$/i.test(message.trim()))return {kind:'unavailable',message:'Notification endpoints are not available on this backend build.'};
      return {kind:'other',message};
    }
    if(error.status===405||error.status===501)return {kind:'unavailable',message:'Notification endpoints are not available on this backend build.'};
    return {kind:'other',message:error.message||`Request failed (${error.status}).`};
  }
  if(error instanceof Error)return {kind:'unavailable',message:error.message};
  return {kind:'other',message:String(error)};
}

export default function NotificationsPanel({adminKey,onAccessDenied,grievanceId}:NotificationsPanelProps){
  const [notifications,setNotifications]=useState<Notification[]>([]);
  const [loading,setLoading]=useState(false);
  const [loaded,setLoaded]=useState(false);
  const [creating,setCreating]=useState(false);
  const [error,setError]=useState<ErrorState|null>(null);
  const [success,setSuccess]=useState<string|null>(null);
  const [scope,setScope]=useState<Scope>('all');
  const [manualGrievanceId,setManualGrievanceId]=useState(grievanceId||'');
  const creatingRef=useRef(false);
  const generation=useRef(0);

  const canUse=!!adminKey.trim();
  const effectiveGrievanceId=manualGrievanceId.trim();

  const loadNotifications=useCallback(async (options?:{preserveSuccess?:boolean;keepOnError?:boolean})=>{
    const gen=++generation.current;
    if(!adminKey.trim()){
      setNotifications([]);
      setLoaded(false);
      setError(null);
      setLoading(false);
      if(!options?.preserveSuccess)setSuccess(null);
      return;
    }
    setLoading(true);
    setError(null);
    if(!options?.preserveSuccess)setSuccess(null);
    try{
      const data=await listNotifications(adminKey);
      if(gen!==generation.current)return;
      setNotifications(data.notifications);
      setLoaded(true);
    }catch(e){
      if(gen!==generation.current)return;
      const next=toErrorState(e);
      setError(next);
      if(next.kind==='unauthorized'){
        setNotifications([]);
        setSuccess(null);
        onAccessDenied?.();
      }else if(!options?.keepOnError){
        setNotifications([]);
      }
      setLoaded(true);
    }finally{
      if(gen===generation.current)setLoading(false);
    }
  },[adminKey,onAccessDenied]);

  useEffect(()=>{
    generation.current++;
    setNotifications([]);
    setLoaded(false);
    setLoading(false);
    setError(null);
    setSuccess(null);
    setScope('all');
  },[adminKey]);

  useEffect(()=>{
    setManualGrievanceId(grievanceId||'');
  },[grievanceId]);

  useEffect(()=>{
    if(!effectiveGrievanceId&&scope==='selected')setScope('all');
  },[effectiveGrievanceId,scope]);

  async function handleCreate(e:FormEvent){
    e.preventDefault();
    if(creatingRef.current||loading)return;
    const target=effectiveGrievanceId;
    if(!canUse||!target)return;
    const gen=generation.current;
    creatingRef.current=true;
    setCreating(true);setError(null);setSuccess(null);
    try{
      const eventKey=`manual:${target}:in_app:pending:${Date.now()}`;
      const created=await createNotification(target,'in_app','pending',adminKey,eventKey);
      if(gen!==generation.current)return;
      setNotifications(prev=>[created,...prev.filter(n=>n.notification_id!==created.notification_id)]);
      setLoaded(true);
      setSuccess(`Notification ${created.notification_id} recorded in the outbox with backend status ${created.state}. This is not proof of delivery.`);
      await loadNotifications({preserveSuccess:true,keepOnError:true});
    }catch(e){
      if(gen!==generation.current)return;
      const next=toErrorState(e);
      setError(next);
      if(next.kind==='unauthorized'){
        setNotifications([]);
        setSuccess(null);
        onAccessDenied?.();
      }
    }finally{
      creatingRef.current=false;
      setCreating(false);
    }
  }

  const visible=scope==='selected'&&effectiveGrievanceId?notifications.filter(n=>n.grievance_id===effectiveGrievanceId):notifications;

  let body:ReactNode;
  if(!canUse){
    body=<div className="o-state" role="status"><ShieldAlert size={19} aria-hidden="true"/>
      <p className="micro">Enter the demo officer key and load the dashboard to view notification outbox records.</p></div>;
  }else if(error&&notifications.length===0){
    body=error.kind==='unauthorized'
      ?<div className="o-state o-state--denied" role="status"><ShieldAlert size={19} aria-hidden="true"/>
        <div><strong>Notification access denied (403).</strong><p className="micro">{error.message}</p></div></div>
      :<div className={`o-state ${error.kind==='unavailable'?'o-state--denied':'o-state--error'}`} role="status">
        <div><strong>{error.kind==='unavailable'?'Notification endpoints unavailable.':'Notification outbox could not be loaded.'}</strong>
          <p className="micro">{error.message}</p>
          {error.kind==='unavailable'&&<p className="micro">These actions require the verified backend-core notification contracts.</p>}
        </div></div>;
  }else if(loading&&!loaded){
    body=<div aria-live="polite"><p className="micro" role="status">Loading notification outbox…</p><div className="o-skeleton" style={{height:'48px',marginTop:'8px'}}/></div>;
  }else if(!loaded){
    body=<div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/>
      <p className="micro">Select Refresh to load notification outbox records.</p></div>;
  }else if(notifications.length===0){
    body=<div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/>
      <p className="micro">No notification outbox records yet. Record one for a grievance.</p></div>;
  }else if(visible.length===0){
    body=<p className="micro" role="status">No notification outbox records match the selected grievance filter.</p>;
  }else{
    body=<ul className="o-memory-list" style={{marginTop:'14px'}}>
      {visible.map(n=><li key={n.notification_id}>
        <div className="o-memory-top">
          <strong className="o-mono">{n.notification_id}</strong>
          <StatusPill label={n.state}/>
          <span className="o-pill o-pill--neutral">{n.channel}</span>
        </div>
        <p className="micro">Grievance · <span className="o-mono">{n.grievance_id}</span></p>
        <p className="micro">Type · {n.channel} · Created · {formatTs(n.created_at)}</p>
        <p className="micro">Backend status · {n.state}. Outbox records are not delivery receipts; rely only on the backend-reported status.</p>
      </li>)}
    </ul>;
  }

  return <section className="card o-card" id="notifications" aria-labelledby="notifications-heading">
    <div className="o-card-head">
      <div className="icon-heading"><ClipboardList size={20} aria-hidden="true"/><h2 id="notifications-heading">Notification Outbox</h2></div>
      <button type="button" className="button secondary small" onClick={()=>void loadNotifications()} disabled={loading||creating||!canUse}>
        <RefreshCw size={15} aria-hidden="true"/> {loading?'Loading…':'Refresh'}
      </button>
    </div>
    <p className="micro">Queued notification outbox records for a grievance. This is separate from the NIVARAN Trust Trail, which reads recorded audit events. An outbox record is not a delivery receipt: do not treat SMS, email or in-app messages as delivered unless the backend reports a delivery state.</p>

    <div className="o-form" style={{marginTop:'12px'}}>
      <div className="o-subcard-head"><strong>Record notification</strong>{effectiveGrievanceId?<span className="o-pill o-pill--navy">Outbox</span>:null}</div>
      <form onSubmit={handleCreate}>
        <label className="field o-field"><span>Grievance reference</span>
          <input value={manualGrievanceId} onChange={e=>setManualGrievanceId(e.target.value)} placeholder="e.g. NIV-..." maxLength={64} className="o-mono" disabled={!canUse||creating}/>
        </label>
        <p className="micro">{grievanceId&&effectiveGrievanceId===grievanceId?'Using the selected case.':'Enter the grievance reference for this notification.'}</p>
        <label className="field o-field"><span>Notification type</span>
          <span className="o-mono">in_app (outbox)</span>
        </label>
        <label className="field o-field"><span>Requested state</span>
          <span className="o-mono">pending (delivery not verified)</span>
        </label>
        <div className="action-row" style={{marginTop:'8px'}}>
          <button type="submit" className="button primary" disabled={!canUse||loading||creating||!effectiveGrievanceId}>
            <ShieldAlert size={15} aria-hidden="true"/> {creating?'Recording…':'Record notification'}
          </button>
        </div>
      </form>
      <p className="micro o-note">Outbox entries record queued notifications. A created record does not mean the message was sent, delivered or read.</p>
    </div>

    <div className="o-controls" style={{marginTop:'12px'}}>
      <label className="field o-field"><span>Filter</span>
        <select value={scope} onChange={e=>setScope(e.target.value as Scope)} disabled={!canUse||!effectiveGrievanceId||loading}>
          <option value="all">All notifications</option>
          <option value="selected">Selected grievance{effectiveGrievanceId?` · ${effectiveGrievanceId}`:''}</option>
        </select>
      </label>
      <span className="o-count">{visible.length}/{notifications.length}</span>
    </div>

    {success&&<p className="notice" role="status">{success}</p>}

    {error&&notifications.length>0&&<div className={`o-state ${error.kind==='unavailable'?'o-state--denied':'o-state--error'}`} role="status">
      <div><strong>{error.kind==='unavailable'?'Notification endpoints unavailable.':'Notification refresh failed.'}</strong>
        <p className="micro">{error.message}</p>
        {error.kind==='unavailable'&&<p className="micro">These actions require the verified backend-core notification contracts.</p>}
      </div></div>}

    {body}
  </section>;
}
