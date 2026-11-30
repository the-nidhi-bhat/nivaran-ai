'use client';
import {useEffect,useState} from 'react';
import {ClipboardList,RefreshCw,ShieldAlert} from 'lucide-react';
import type{Notification} from '@/lib/api';
import {createNotification,listNotifications} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type NotificationsPanelProps={
  key:string;
  grievanceId?:string|null;
};

export default function NotificationsPanel({key,grievanceId}:NotificationsPanelProps){
  const [notifications,setNotifications]=useState<Notification[]>([]);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState<string|null>(null);
  const [newChannel,setNewChannel]=useState('sms');
  const [newState,setNewState]=useState('pending');

  useEffect(()=>{
    if(!key)return;
    setLoading(true);setError(null);
    listNotifications(key).then(d=>setNotifications(d.notifications)).catch(e=>{
      setError(e instanceof Error?e.message:String(e));
    }).finally(()=>setLoading(false));
  },[key]);

  async function handleCreate(e:React.FormEvent){
    e.preventDefault();
    if(!grievanceId){setError('Select a grievance first.');return;}
    setError(null);
    try{
      await createNotification(grievanceId,newChannel,newState,key);
      setLoading(true);setError(null);
      listNotifications(key).then(d=>{setNotifications(d.notifications);setLoading(false);}).catch(e=>{
        setError(e instanceof Error?e.message:String(e));setLoading(false);
      });
    }catch(e:any){
      setError(e instanceof Error?e.message:String(e));
    }
  }

  return <section className="card o-card" id="notifications" aria-labelledby="notifications-heading">
    <div className="o-card-head">
      <div className="icon-heading"><ClipboardList size={20} aria-hidden="true"/><h2 id="notifications-heading">NIVARAN Trust Trail</h2></div>
      <button type="button" className="button secondary small" onClick={()=>{setLoading(true);listNotifications(key).then(d=>setNotifications(d.notifications)).finally(()=>setLoading(false));}} disabled={loading}>
        <RefreshCw size={15} aria-hidden="true"/> Refresh
      </button>
    </div>
    <p className="micro">Sanctioned status updates and alerts for a grievance. Entries are write-once audit records\u2014nothing is fabricated or silently replaced.</p>

    <div className="o-form" style={{marginTop:'12px'}}>
      {grievanceId?(
        <form onSubmit={handleCreate}>
          <label className="field o-field"><span>Channel</span>
            <select value={newChannel} onChange={e=>setNewChannel(e.target.value)}>
              <option value="sms">SMS</option><option value="email">Email</option><option value="in_app">In-app</option><option value="letter">Letter</option>
            </select>
          </label>
          <label className="field o-field"><span>State</span>
            <select value={newState} onChange={e=>setNewState(e.target.value)}>
              <option value="pending">Pending</option><option value="sent">Sent</option><option value="delivered">Delivered</option><option value="failed">Failed</option>
            </select>
          </label>
          <div className="action-row" style={{marginTop:'8px'}}>
            <button type="submit" className="button primary" disabled={loading||!grievanceId}>
              <ShieldAlert size={15} aria-hidden="true"/> Create notification
            </button>
          </div>
        </form>
      ):(
        <p className="micro">Select a grievance from the case queue to create notifications for it.</p>
      )}
      {error&&<p className="notice" style={{marginTop:'8px'}}>{error}</p>}
    </div>

    <ul className="o-memory-list" style={{marginTop:'14px'}}>
      {notifications.length===0?<p className="micro" role="status">No notifications yet.</p>:
      notifications.map(n=><li key={n.notification_id}>
        <div className="o-memory-top">
          <strong className="o-mono">{n.notification_id}</strong>
          <StatusPill label={n.state}/>
          <span className="o-pill o-pill--neutral">{n.channel}</span>
        </div>
        <p className="micro">{n.grievance_id}</p>
        <p className="micro">{new Date(n.created_at).toLocaleString()}</p>
      </li>)}
    </ul>
    {loading&&<p className="micro" role="status">Loading\u2026</p>}
  </section>;
}
