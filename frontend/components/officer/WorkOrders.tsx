'use client';
import {useOfficerCopy} from '@/components/officer/officer-copy';
import {type ReactNode} from 'react';
import {FileCheck2,ShieldAlert,Inbox} from 'lucide-react';
import type{WorkOrder} from '@/lib/api';
import StatusPill from '@/components/officer/StatusPill';

export type WorkOrdersProps={
  orders:WorkOrder[];
  loading:boolean;
  loaded:boolean;
  error:string|null;
  unauthorized:boolean;
  canLoad:boolean;
  selectedOrder:string;
  onSelectOrder:(id:string)=>void;
  note:string;
  onNoteChange:(v:string)=>void;
  onSubmit:()=>void;
  canComplete:boolean;
  completing:boolean;
  resultMessage:string|null;
  onRetry:()=>void;
};

function formatTs(locale:string,iso?:string|null){
  if(!iso)return null;
  const d=new Date(iso);
  return Number.isNaN(d.getTime())?iso:d.toLocaleString(locale);
}

export default function WorkOrders({orders,loading,loaded,error,unauthorized,canLoad,selectedOrder,onSelectOrder,note,onNoteChange,onSubmit,canComplete,completing,resultMessage,onRetry}:WorkOrdersProps){
  const {locale,t,statusLabel}=useOfficerCopy();
  const noteOk=note.trim().length>=15;
  const submitDisabled=!canLoad||!canComplete||!noteOk||completing;

  let list:ReactNode=null;
  if(loading&&orders.length===0){
    list=<div aria-live="polite"><p className="micro" role="status">{t("Loading work orders…")}</p><div className="o-skeleton" aria-hidden="true"/><div className="o-skeleton" aria-hidden="true"/></div>;
  }else if(unauthorized){
    list=<div className="o-state o-state--denied" role="status"><ShieldAlert size={19} aria-hidden="true"/><div><strong>{t("Access denied (403).")}</strong><p className="micro">{t("Check the demo officer key, then load the dashboard again.")}</p><button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>{t("Retry")}</button></div></div>;
  }else if(error){
    list=<div className="o-state o-state--error" role="status"><div><strong>{t("Work orders could not be loaded.")}</strong><p className="micro">{error}</p><button type="button" className="button secondary small" onClick={onRetry} disabled={!canLoad}>{t("Retry")}</button></div></div>;
  }else if(!loaded){
    list=<div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">{t("Enter the demo officer key and load the dashboard to view work orders.")}</p></div>;
  }else if(orders.length===0){
    list=<div className="o-state" role="status"><Inbox size={19} aria-hidden="true"/><p className="micro">{t("No work orders yet. They are created when a routine case is confirmed and routed.")}</p></div>;
  }else{
    list=<ul className="o-orders">
      {orders.map(w=>{
        const selected=w.work_order_id===selectedOrder;
        return <li key={w.work_order_id}>
          <button type="button" aria-pressed={selected} className={`o-order-row${selected?' is-selected':''}`} onClick={()=>onSelectOrder(w.work_order_id)}>
            <span className="o-queue-top"><strong>{w.grievance_id}</strong><StatusPill label={w.state}/></span>
            <span className="o-queue-meta"><span className="o-mono">{w.work_order_id.slice(0,12)}…</span><span aria-hidden="true">·</span><span>{w.department_id}</span><span aria-hidden="true">·</span><span>{t("Created")} {formatTs(locale,w.created_at)}</span></span>
            {w.officer_verified===1&&<span className="o-flag o-flag--amber">{t("Assertion recorded")}</span>}
          </button>
        </li>;
      })}
    </ul>;
  }

  return <section className="card o-card" id="work-orders" aria-labelledby="orders-heading">
    <div className="o-card-head">
      <div className="icon-heading"><FileCheck2 size={20} aria-hidden="true"/><h2 id="orders-heading">{t("ProofLock work orders")}</h2></div>
      <span className="o-count">{orders.length>0?orders.length:''}</span>
    </div>
    {list}
    <div className="o-form">
      <label className="field o-field"><span>{t("Selected work order ID")}</span>
        <input value={selectedOrder} onChange={e=>onSelectOrder(e.target.value)} placeholder={t("Click a work order above or paste an ID")} maxLength={64} className="o-mono"/>
      </label>
      <label className="field o-field"><span>{t("Completion note (assertion, min 15 characters)")}</span>
        <textarea value={note} onChange={e=>onNoteChange(e.target.value)} rows={3} maxLength={2000} placeholder={t("Describe what an authorized officer claims was done.")}/>
      </label>
      <div className="action-row">
        <button type="button" className="button primary" onClick={onSubmit} disabled={submitDisabled}>
          <FileCheck2 size={16}/> {completing?t("Recording…"):t("Record officer completion claim")}
        </button>
        {!noteOk&&note.length>0&&<span className="micro">{t("More characters needed")} · {15-note.trim().length}</span>}
      </div>
      {resultMessage&&<p role="status" className="notice">{resultMessage}</p>}
      <p className="micro o-note">{t("Citizen confirmation is still required before any eligible case closes. This claim is not independently verified repair proof, and protected cases never auto-close.")}</p>
    </div>
  </section>;
}
