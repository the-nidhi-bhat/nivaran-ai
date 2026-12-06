'use client';
import {useOfficerCopy} from '@/components/officer/officer-copy';
import {useCallback,useEffect,useMemo,useRef,useState} from 'react';
import {request,jsonRequest,ApiError,type AuditEvent,type OfficerQueue,type Insights,type CaseMemoryResult,type Department} from '@/lib/api';
import AuditTimeline from '@/components/officer/AuditTimeline';
import CaseDetail from '@/components/officer/CaseDetail';
import HumanReviewWorkbench from '@/components/officer/HumanReviewWorkbench';
import TrustTrail from '@/components/officer/TrustTrail';
import IncidentEvidenceCard from '@/components/officer/IncidentEvidenceCard';
import InsightsPanel from '@/components/officer/InsightsPanel';
import NotificationsPanel from '@/components/officer/NotificationsPanel';
import WorkOrders from '@/components/officer/WorkOrders';
import CaseMemoryPanel from '@/components/officer/CaseMemory';
import {allQueuePages} from './command-api';
import cachedCategories from '@/data/categories.json';

function isAccessDenied(error:unknown):error is ApiError{
  return error instanceof ApiError&&(error.status===401||error.status===403);
}

function isProtected(record:OfficerQueue['cases'][number]){
  const category=cachedCategories.find(c=>c.category_id===record.category_id);
  return !!(record.sensitive||record.identity_hiding||category?.sensitive||category?.identity_hiding);
}

function eligibleOrder(queue:OfficerQueue|null,id:string){
  const order=queue?.work_orders.find(w=>w.work_order_id===id&&(w.state==='CREATED'||w.state==='ASSIGNED'));
  const record=queue?.cases.find(c=>c.grievance_id===order?.grievance_id);
  return !!record && ['ASSIGNED','REOPENED','AWAITING_CITIZEN','PARTIALLY_RESOLVED'].includes(record.status) && !isProtected(record);
}

export default function OfficerTools({token:key, section, grievanceId, onSection, onSelect, onExpired, onCaseChanged}: {token:string; section:string; grievanceId?:string; onSection:(section:string)=>void; onSelect:(record:OfficerQueue['cases'][number])=>void; onExpired:()=>void; onCaseChanged:()=>void}){
  const {t,statusLabel}=useOfficerCopy();
  const generation=useRef(0);
  const [session,setSession]=useState(0);
  const auditInFlight=useRef<number|null>(null);
  const departmentsLoaded=useRef(false);
  const insightsSeq=useRef(0);
  const memorySeq=useRef(0);

  const[queue,setQueue]=useState<OfficerQueue|null>(null);
  const[queueLoading,setQueueLoading]=useState(false);
  const[queueError,setQueueError]=useState<string|null>(null);
  const[queueDenied,setQueueDenied]=useState(false);

  const[insights,setInsights]=useState<Insights|null>(null);
  const[insightsLoading,setInsightsLoading]=useState(false);
  const[insightsError,setInsightsError]=useState<string|null>(null);
  const[insightsDenied,setInsightsDenied]=useState(false);
  const[simulateDays,setSimulateDays]=useState(0);

  const[audit,setAudit]=useState<AuditEvent[]|null>(null);
  const[auditLoading,setAuditLoading]=useState(false);
  const[auditError,setAuditError]=useState<string|null>(null);
  const[auditDenied,setAuditDenied]=useState(false);
  const[auditScope,setAuditScope]=useState<string|null>(null);

  const[departments,setDepartments]=useState<Department[]|null>(null);

  const[memory,setMemory]=useState<CaseMemoryResult|null>(null);
  const[memoryLoading,setMemoryLoading]=useState(false);
  const[memoryError,setMemoryError]=useState<string|null>(null);
  const[memoryDenied,setMemoryDenied]=useState(false);
  const[memoryCaseId,setMemoryCaseId]=useState('');

  const[auditFilter,setAuditFilter]=useState('');
  const[selectedId,setSelectedId]=useState<string|null>(grievanceId ?? null);
  const[selectedOrder,setSelectedOrder]=useState('');
  const[note,setNote]=useState('');
  const[resultMessage,setResultMessage]=useState<string|null>(null);
  const[completing,setCompleting]=useState(false);
  const completingRef=useRef(false);

  const headers=()=>({'Authorization':`Bearer ${key}`});

  const clearSession=useCallback(()=>{
    setSession(++generation.current);
    auditInFlight.current=null;
    setQueue(null);setQueueLoading(false);setQueueError(null);setQueueDenied(false);
    setInsights(null);setInsightsLoading(false);setInsightsError(null);setInsightsDenied(false);
    setSimulateDays(0);
    setAudit(null);setAuditLoading(false);setAuditError(null);setAuditDenied(false);setAuditScope(null);
    setMemory(null);setMemoryLoading(false);setMemoryError(null);setMemoryDenied(false);setMemoryCaseId('');
    setSelectedId(null);setSelectedOrder('');setNote('');setResultMessage(null);
    setAuditFilter('');
    departmentsLoaded.current=false;
  },[]);

  useEffect(()=>{
    if(key.trim()) void refresh();
  },[key]);

  const denySession=useCallback((gen:number)=>{
    if(gen!==generation.current)return;
    clearSession();
    setQueueDenied(true);
    setAuditDenied(true);
    setInsightsDenied(true);
  },[clearSession]);

  const handlePanelDenial=useCallback(()=>denySession(session),[denySession,session]);

  async function loadQueue(){
    if(!key)return;
    const gen=generation.current;
    setQueueLoading(true);setQueueError(null);setQueueDenied(false);
    try{
      const q=await allQueuePages(key);
      if(gen!==generation.current)return;
      const restrictedIds=new Set(q.cases.filter(isProtected).map(c=>c.grievance_id));
      setQueue({
        cases:q.cases.map(c=>restrictedIds.has(c.grievance_id)
          ? {...c,description_redacted:'',broad_location:''}
          : c),
        work_orders:q.work_orders.map(w=>restrictedIds.has(w.grievance_id)||!q.cases.some(c=>c.grievance_id===w.grievance_id)
          ? {...w,completion_note:null}
          : w),
      });
      if(selectedId&&!q.cases.some(c=>c.grievance_id===selectedId))setSelectedId(null);
    }catch(e){
      if(gen!==generation.current)return;
      if(e instanceof ApiError && e.status===401){onExpired();return;}
      if(isAccessDenied(e)){denySession(gen);return;}
      setQueue(null);
      setQueueError(String(e));
    }finally{
      if(gen===generation.current)setQueueLoading(false);
    }
  }

  async function loadInsights(days:number){
    const gen=generation.current;
    const seq=++insightsSeq.current;
    if(!key){setInsights(null);setInsightsError(null);setInsightsDenied(false);setInsightsLoading(false);return;}
    setInsightsLoading(true);setInsightsError(null);setInsightsDenied(false);
    try{
      const path=days>0?`/api/officer/insights?simulate_days_ahead=${days}`:'/api/officer/insights';
      const data=await request<Insights>(path,{headers:headers()});
      if(gen!==generation.current||seq!==insightsSeq.current)return;
      setInsights(data);
    }catch(e){
      if(gen!==generation.current||seq!==insightsSeq.current)return;
      if(isAccessDenied(e)){denySession(gen);return;}
      setInsights(null);
      setInsightsError(String(e));
    }finally{
      if(gen===generation.current&&seq===insightsSeq.current)setInsightsLoading(false);
    }
  }

  async function loadAudit(){
    if(!key){setAudit(null);setAuditError(null);setAuditDenied(false);setAuditLoading(false);return;}
    const gen=generation.current;
    if(auditInFlight.current===gen)return;
    auditInFlight.current=gen;
    setAuditLoading(true);setAuditError(null);setAuditDenied(false);
    try{
      const data=await request<AuditEvent[]>('/api/officer/audit',{headers:headers()});
      if(gen!==generation.current)return;
      setAudit(data);
    }catch(e){
      if(gen!==generation.current)return;
      if(isAccessDenied(e)){denySession(gen);return;}
      setAudit(null);
      setAuditError(String(e));
    }finally{
      if(auditInFlight.current===gen)auditInFlight.current=null;
      if(gen===generation.current)setAuditLoading(false);
    }
  }

  async function loadDepartments(){
    if(departmentsLoaded.current)return;
    const gen=generation.current;
    departmentsLoaded.current=true;
    try{
      const d=await request<Department[]>('/api/departments');
      if(gen!==generation.current)return;
      setDepartments(d);
    }catch{
      departmentsLoaded.current=false;
    }
  }

  async function loadMemory(target:string){
    const gid=target.trim();
    const gen=generation.current;
    const seq=++memorySeq.current;
    if(!gid||!key){setMemory(null);setMemoryError(null);setMemoryDenied(false);setMemoryLoading(false);return;}
    const knownCase=queue?.cases.find(c=>c.grievance_id===gid);
    if(knownCase&&isProtected(knownCase)){
      setMemory(null);setMemoryError('Supporting evidence is restricted for protected cases.');setMemoryDenied(true);setMemoryLoading(false);
      return;
    }
    setMemoryLoading(true);setMemoryError(null);setMemoryDenied(false);setMemory(null);
    try{
      const m=await request<CaseMemoryResult>(`/api/officer/case-memory/${encodeURIComponent(gid)}`,{headers:headers()});
      if(gen!==generation.current||seq!==memorySeq.current)return;
      setMemory(m);
    }catch(e){
      if(gen!==generation.current||seq!==memorySeq.current)return;
      setMemory(null);
      if(isAccessDenied(e)){
        if(e.status===403&&e.message.startsWith('Protected case:')){
          setMemoryDenied(true);
          setMemoryError(e.message);
        }
        else {
          setMemoryDenied(true);
          setMemoryError(e.message || 'Case Memory access denied.');
        }
        return;
      }
      setMemoryError(String(e));
    }finally{
      if(gen===generation.current&&seq===memorySeq.current)setMemoryLoading(false);
    }
  }

  async function refresh(){
    await Promise.all([loadQueue(),loadInsights(simulateDays),loadAudit(),loadDepartments()]);
  }

  function changeSimulateDays(days:number){
    setSimulateDays(days);
    setInsights(null);
    if(key)void loadInsights(days);
  }

  function selectCase(gid:string){
    memorySeq.current++;
    setMemoryLoading(false);
    setSelectedId(gid);
    setMemoryCaseId(gid);
    setMemory(null);setMemoryError(null);setMemoryDenied(false);
    const order=queue?.work_orders.find(w=>w.grievance_id===gid);
    setSelectedOrder(order?.work_order_id ?? '');
    const record=queue?.cases.find(item=>item.grievance_id===gid);
    if(record)onSelect(record);
    onSection('case-detail');
    setNote('');setResultMessage(null);
  }

  function showAuditFor(gid:string){
    setAuditScope(gid);
    onSection('trust-trail');
  }

  function findMemoryFor(gid:string){
    setMemoryCaseId(gid);
    void loadMemory(gid);
    onSection('memory');
  }

  async function finish(){
    if(completingRef.current)return;
    const orderId=selectedOrder.trim();
    const body=note.trim();
    if(!eligibleOrder(queue,orderId) || body.length<15 || !key || queueLoading) return;
    const gen=generation.current;
    completingRef.current=true;
    setCompleting(true);
    setResultMessage(null);
    try{
      const current=await allQueuePages(key);
      if(gen!==generation.current)return;
      if(!eligibleOrder(current,orderId)){
        await loadQueue();
        if(gen===generation.current)setResultMessage('This work order is no longer eligible for completion.');
        return;
      }
      const r=await request<{status:string;grievance_status?:string}>(`/api/officer/work-orders/${encodeURIComponent(orderId)}/complete`,
        {...jsonRequest('POST',{completion_note:body}),headers:{'Authorization':`Bearer ${key}`,'Content-Type':'application/json'}});
      if(gen!==generation.current)return;
      setResultMessage(`${t("Work order")} · ${statusLabel(r.status)}. ${r.grievance_status ? statusLabel(r.grievance_status) : ""}. ${t("Citizen confirmation is required.")}`);
      setNote('');
      onCaseChanged();
      await Promise.all([loadQueue(),loadAudit()]);
    }catch(e){
      if(gen===generation.current){
        if(e instanceof ApiError && e.status===401)onExpired();
        else if(isAccessDenied(e))denySession(gen);
        else setResultMessage(String(e));
      }
    }finally{
      completingRef.current=false;
      setCompleting(false);
    }
  }

  const safeAudit=useMemo(()=>{
    const routineIds=new Set(queue?.cases.filter(c=>!isProtected(c)).map(c=>c.grievance_id));
    return audit?.map(event=>routineIds.has(event.grievance_id)?event:{...event,reason:''})??null;
  },[audit,queue]);

  const department=(id?:string|null)=>id?(departments?.find(d=>d.department_id===id)||null):null;
  const selectedCase=selectedId?(queue?.cases.find(c=>c.grievance_id===selectedId)||null):null;
  const orderForCase=queue?.work_orders.find(w=>w.grievance_id===selectedId && w.state!=='COMPLETED');
  const caseWorkOrder=orderForCase ?? queue?.work_orders.find(w=>w.grievance_id===selectedId) ?? null;

  const selectedDefaultOrder = caseWorkOrder?.work_order_id ?? '';
  useEffect(() => {
    setSelectedId(grievanceId ?? null);
    setMemoryCaseId(grievanceId ?? '');
  }, [grievanceId]);
  useEffect(() => {
    setSelectedOrder(selectedDefaultOrder);
  }, [selectedDefaultOrder]);

  return <div className="officer-page command-tools" data-module={section}>
        <div hidden={section!=='case-detail'}>
          <CaseDetail
            record={selectedCase}
            loading={queueLoading}
            workOrder={caseWorkOrder}
            department={department(selectedCase?.department_id)}
            categories={cachedCategories}
            onFindMemory={findMemoryFor}
            onShowAudit={showAuditFor}
          />
        </div>

        <div hidden={section!=='radar'&&section!=='sla'}>
          <InsightsPanel
            insights={insights}
            loading={insightsLoading}
            error={insightsError}
            unauthorized={insightsDenied}
            canLoad={!!key.trim()}
            adminKey={queueDenied?'':key}
            simulateDays={simulateDays}
            onSimulateDays={changeSimulateDays}
            onRetry={()=>void loadInsights(simulateDays)}
            onSelectCase={selectCase}
          />
        </div>
        <div hidden={section!=='work-orders'&&section!=='prooflock'}>
          <WorkOrders
            orders={queue?.work_orders||[]}
            loading={queueLoading}
            loaded={queue!==null}
            error={queueError}
            unauthorized={queueDenied}
            canLoad={!!key.trim()}
            selectedOrder={selectedOrder}
            onSelectOrder={id=>{setSelectedOrder(id);setNote('');setResultMessage(null);}}
            note={note}
            onNoteChange={v=>{setNote(v);setResultMessage(null);}}
            onSubmit={()=>void finish()}
            canComplete={!queueLoading&&eligibleOrder(queue,selectedOrder.trim())}
            completing={completing}
            resultMessage={resultMessage}
            onRetry={()=>void loadQueue()}
          />
        </div>
        <div hidden={section!=='memory'}>
          <CaseMemoryPanel
            caseId={memoryCaseId}
            onCaseIdChange={v=>{memorySeq.current++;setMemoryLoading(false);setMemoryCaseId(v);setMemory(null);setMemoryError(null);setMemoryDenied(false);}}
            memory={memory}
            loading={memoryLoading}
            error={memoryError}
            denied={memoryDenied}
            canLoad={!!key.trim()}
            onSearch={()=>void loadMemory(memoryCaseId)}
          />
        </div>
        <div hidden={section!=='case-detail'}>
          <IncidentEvidenceCard
            key={session}
            onAccessDenied={handlePanelDenial}
            adminKey={queueDenied?'':key}
            grievanceId={selectedId}
            cases={queue?.cases||[]}
            categories={cachedCategories}
            onSelectCase={selectCase}
          />
        </div>

        {section==='human-review' && <HumanReviewWorkbench
          key={`review-${session}`}
          onAccessDenied={handlePanelDenial}
          adminKey={queueDenied?'':key}
          grievanceId={selectedId}
          cases={queue?.cases||[]}
          categories={cachedCategories}
          casesLoaded={queue!==null}
          queueLoading={queueLoading}
          queueError={queueError}
          queueDenied={queueDenied}
          audit={safeAudit}
          auditLoading={auditLoading}
          auditError={auditError}
          auditDenied={auditDenied}
          onRefreshAudit={()=>void loadAudit()}
          onRefreshQueue={()=>{void loadQueue();onCaseChanged();}}
        />}
        <div hidden={section!=='trust-trail'}>
        <TrustTrail
          events={safeAudit}
          loading={auditLoading}
          error={auditError}
          unauthorized={auditDenied}
          canRefresh={!!key.trim()}
          onRetry={()=>void loadAudit()}
          grievanceId={selectedId}
          caseStatus={selectedCase?.status ?? null}
          sensitive={!!selectedCase&&isProtected(selectedCase)}
        />
        </div>
        {section==='notifications' && <NotificationsPanel key={`notifications-${session}`} adminKey={queueDenied?'':key} grievanceId={selectedId} onAccessDenied={handlePanelDenial} />}
        <div hidden={section!=='trust-trail'}>

        <AuditTimeline
          events={safeAudit}
          loading={auditLoading}
          error={auditError}
          unauthorized={auditDenied}
          canRefresh={!!key.trim()}
          onRetry={()=>void loadAudit()}
          caseStatus={queue?Object.fromEntries(queue.cases.map(c=>[c.grievance_id,c.status])):undefined}
          grievanceId={auditScope}
          filter={auditFilter}
          onFilterChange={setAuditFilter}
          onClearScope={()=>setAuditScope(null)}
        />
        </div>
  </div>;
}
