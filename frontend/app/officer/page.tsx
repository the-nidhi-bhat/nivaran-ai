'use client';
import {useOfficerCopy} from '@/components/officer/officer-copy';
import {useCallback,useMemo,useRef,useState} from 'react';
import {ShieldCheck,ShieldAlert,RefreshCw,KeyRound,Users,FileCheck2,AlarmClock,Network,LayoutDashboard,ListChecks,FileSearch,History,BrainCircuit,ClipboardList} from 'lucide-react';
import {request,jsonRequest,ApiError,type AuditEvent,type OfficerQueue,type Insights,type CaseMemoryResult,type Department} from '@/lib/api';
import AuditTimeline from '@/components/officer/AuditTimeline';
import CaseQueue from '@/components/officer/CaseQueue';
import CaseDetail from '@/components/officer/CaseDetail';
import HumanReviewWorkbench from '@/components/officer/HumanReviewWorkbench';
import TrustTrail from '@/components/officer/TrustTrail';
import IncidentEvidenceCard from '@/components/officer/IncidentEvidenceCard';
import InsightsPanel from '@/components/officer/InsightsPanel';
import NotificationsPanel from '@/components/officer/NotificationsPanel';
import WorkOrders from '@/components/officer/WorkOrders';
import CaseMemoryPanel from '@/components/officer/CaseMemory';
import './officer.css';
import cachedCategories from '@/data/categories.json';

const SECTIONS=[
  {href:'#overview',label:'Overview',Icon:LayoutDashboard},
  {href:'#queue',label:'Case queue',Icon:ListChecks},
  {href:'#case-detail',label:'Case detail',Icon:FileSearch},
  {href:'#radar',label:'RootCause Radar',Icon:Network},
  {href:'#sla',label:'SLA Rescue',Icon:AlarmClock},
  {href:'#work-orders',label:'ProofLock',Icon:FileCheck2},
  {href:'#memory',label:'Case memory',Icon:BrainCircuit},
  {href:'#incident-evidence',label:'Incident Evidence Card',Icon:Network},
  {href:'#human-review',label:'Human review',Icon:ShieldAlert},
  {href:'#trust-trail',label:'Trust Trail',Icon:ShieldCheck},
  {href:'#notifications',label:'Notification Outbox',Icon:ClipboardList},
  {href:'#audit',label:'Audit trail',Icon:History},
] as const;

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
  return !!record&&record.status==='ASSIGNED'&&!isProtected(record);
}

export default function Officer(){
  const {locale,t,statusLabel}=useOfficerCopy();
  const [menuOpen,setMenuOpen]=useState(false);
  const[key,setKey]=useState('');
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

  const[query,setQuery]=useState('');
  const[statusFilter,setStatusFilter]=useState('');
  const[auditFilter,setAuditFilter]=useState('');
  const[selectedId,setSelectedId]=useState<string|null>(null);
  const[selectedOrder,setSelectedOrder]=useState('');
  const[note,setNote]=useState('');
  const[resultMessage,setResultMessage]=useState<string|null>(null);
  const[busy,setBusy]=useState(false);
  const[completing,setCompleting]=useState(false);
  const completingRef=useRef(false);

  const headers=()=>({'X-Demo-Admin-Key':key});

  function changeKey(v:string){
    setKey(v);
    clearSession();
  }

  const clearSession=useCallback(()=>{
    setSession(++generation.current);
    auditInFlight.current=null;
    setQueue(null);setQueueLoading(false);setQueueError(null);setQueueDenied(false);
    setInsights(null);setInsightsLoading(false);setInsightsError(null);setInsightsDenied(false);
    setSimulateDays(0);
    setAudit(null);setAuditLoading(false);setAuditError(null);setAuditDenied(false);setAuditScope(null);
    setMemory(null);setMemoryLoading(false);setMemoryError(null);setMemoryDenied(false);setMemoryCaseId('');
    setSelectedId(null);setSelectedOrder('');setNote('');setResultMessage(null);
    setQuery('');setStatusFilter('');setAuditFilter('');
    departmentsLoaded.current=false;
    setBusy(false);
  },[]);

  const denySession=useCallback((gen:number)=>{
    if(gen!==generation.current)return;
    clearSession();
    setQueueDenied(true);
    setAuditDenied(true);
    setInsightsDenied(true);
  },[clearSession]);

  const handlePanelDenial=useCallback(()=>denySession(session),[denySession,session]);

  async function loadQueue(){
    if(session!==generation.current)return;
    const gen=generation.current;
    if(!key){setQueue(null);setQueueError(null);setQueueDenied(false);setQueueLoading(false);return;}
    setQueueLoading(true);setQueueError(null);setQueueDenied(false);
    try{
      const q=await request<OfficerQueue>('/api/officer/queue',{headers:headers()});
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
    if(session!==generation.current)return;
    const gen=generation.current;
    if(!key){setAudit(null);setAuditError(null);setAuditDenied(false);setAuditLoading(false);return;}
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
        else denySession(gen);
        return;
      }
      setMemoryError(String(e));
    }finally{
      if(gen===generation.current&&seq===memorySeq.current)setMemoryLoading(false);
    }
  }

  async function refresh(){
    const gen=generation.current;
    setBusy(true);
    await Promise.all([loadQueue(),loadInsights(simulateDays),loadAudit(),loadDepartments()]);
    if(gen===generation.current)setBusy(false);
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
    if(order)setSelectedOrder(order.work_order_id);else setSelectedOrder('');
    setNote('');setResultMessage(null);
  }

  function showAuditFor(gid:string){
    setAuditScope(gid);
    document.getElementById('audit')?.scrollIntoView({block:'start'});
  }

  function findMemoryFor(gid:string){
    setMemoryCaseId(gid);
    void loadMemory(gid);
    document.getElementById('memory')?.scrollIntoView({block:'start'});
  }

  async function finish(){
    if(completingRef.current)return;
    const orderId=selectedOrder.trim();
    const body=note.trim();
    const caseAllowsCompletion = !!selectedCase && !isProtected(selectedCase) && ['ASSIGNED','REOPENED','AWAITING_CITIZEN'].includes(selectedCase.status);
    if((!eligibleOrder(queue,orderId) && !(!!orderId && caseAllowsCompletion)) || body.length<15 || !key || queueLoading) return;
    const gen=generation.current;
    completingRef.current=true;
    setCompleting(true);
    setResultMessage(null);
    try{
      const current=await request<OfficerQueue>('/api/officer/queue',{headers:headers()});
      if(gen!==generation.current)return;
      if(!eligibleOrder(current,orderId)){
        await loadQueue();
        if(gen===generation.current)setResultMessage('This work order is no longer eligible for completion.');
        return;
      }
      const r=await request<{status:string;grievance_status?:string}>(`/api/officer/work-orders/${encodeURIComponent(orderId)}/complete`,
        {...jsonRequest('POST',{completion_note:body}),headers:{'X-Demo-Admin-Key':key,'Content-Type':'application/json'}});
      if(gen!==generation.current)return;
      setResultMessage(`${t("Work order")} · ${statusLabel(r.status)}. ${r.grievance_status ? statusLabel(r.grievance_status) : ""}. ${t("Citizen confirmation is required.")}`);
      setNote('');
      await Promise.all([loadQueue(),loadAudit()]);
    }catch(e){
      if(gen===generation.current){
        if(isAccessDenied(e))denySession(gen);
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
  const caseWorkOrder=selectedId?queue?.work_orders.find(w=>w.grievance_id===selectedId)||null:null;

  const metrics=[
    {label:t("Cases in queue"),Icon:Users,value:queue?queue.cases.length:null,sub:queue?`${queue.cases.filter(c=>c.status==='HUMAN_REVIEW').length} · ${t("Human review")}`:t("Awaiting dashboard load")},
    {label:t("Open work orders"),Icon:FileCheck2,value:queue?queue.work_orders.filter(w=>w.state!=='COMPLETED').length:null,sub:queue?`${queue.work_orders.length} · ${t("Total work orders")}`:t("Awaiting dashboard load")},
    {label:simulateDays>0?t("SLA alerts (simulated)"):t("SLA alerts"),Icon:AlarmClock,value:insights?insights.sla_alerts.length:null,sub:insights?`${insights.sla_alerts.filter(a=>a.severity==='OVERDUE').length} · ${t("Overdue")}`:t("Awaiting dashboard load")},
    {label:t("Incident candidates"),Icon:Network,value:insights?insights.incident_candidates.length:null,sub:insights?t("Heuristic groups · officer review required"):t("Awaiting dashboard load")},
  ];

  return <main className="wrap page officer-page" lang={locale}>
    <header className="officer-head" id="overview">
      <div>
        <span className="officer-eyebrow"><ShieldCheck size={16} aria-hidden="true"/> {t("Nanded district · Local demo")}</span>
        <h1>{t("Officer workspace")}</h1>
        <p>{t("Review grievances, monitor deadlines and record completed work.")}</p>
      </div>
    </header>

    <div className="officer-shell">
      <nav className="officer-side" aria-label={t("Officer sections")}>
        <button type="button" className="officer-menu" aria-expanded={menuOpen} aria-controls="officer-links" onClick={()=>setMenuOpen(!menuOpen)}>{t("Workspace sections")}</button>
        <p className="officer-side-title">{t("Workspace sections")}</p>
        <ul id="officer-links" className={menuOpen ? 'is-open' : undefined}>
          {SECTIONS.map(({href,label,Icon})=><li key={href}><a href={href} onClick={()=>setMenuOpen(false)}><Icon size={16} aria-hidden="true"/>{t(label)}</a></li>)}
        </ul>

      </nav>

      <div className="officer-main">
        <section className="card o-card o-command" aria-labelledby="cmd-heading">
          <div className="o-card-head">
            <div className="icon-heading"><KeyRound size={20} aria-hidden="true"/><h2 id="cmd-heading">{t("Demo access")}</h2></div>
            <span className="o-flag o-flag--navy">{t("Key stays in memory only")}</span>
          </div>
          <form className="o-command-row" onSubmit={e=>{e.preventDefault();if(!busy&&key.trim())void refresh();}}>
            <label className="field o-field"><span>{t("Local demo officer key")}</span>
              <input type="password" value={key} onChange={e=>changeKey(e.target.value)} placeholder="NIVARAN_DEMO_ADMIN_KEY" autoComplete="off" spellCheck={false}/>
            </label>
            <button type="submit" className="button primary" disabled={busy||!key.trim()}>
              <RefreshCw size={17} aria-hidden="true"/> {busy?t("Loading…"):t("Load dashboard")}
            </button>
          </form>
          <p className="micro">{t("Use the local demo key with synthetic cases only. Changing it clears loaded records.")}</p>
        </section>

        <div className="metric-grid">
          {metrics.map(({label,Icon,value,sub})=><article className="metric-card" key={label}>
            <div className="metric-top"><span className="metric-label">{label}</span><Icon size={18} aria-hidden="true"/></div>
            <p className={`metric-value${value===null?' is-unavailable':''}`}>{value===null?'—':value}</p>
            <p className="metric-sub">{sub}</p>
          </article>)}
        </div>

        <div className="o-workspace">
          <CaseQueue
            cases={queue?.cases||[]}
            loading={queueLoading}
            loaded={queue!==null}
            error={queueError}
            unauthorized={queueDenied}
            canLoad={!!key.trim()}
            selectedId={selectedId}
            onSelect={selectCase}
            query={query}
            onQuery={setQuery}
            statusFilter={statusFilter}
            onStatusFilter={setStatusFilter}
            onRetry={()=>void loadQueue()}
          />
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

        <div className="o-panel-grid">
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
            onSelectCase={id=>{selectCase(id);document.getElementById('case-detail')?.focus();}}
          />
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
            canComplete={!queueLoading&&(eligibleOrder(queue,selectedOrder.trim()) || (!!selectedOrder.trim() && !!selectedCase && !isProtected(selectedCase) && ['ASSIGNED','REOPENED','AWAITING_CITIZEN'].includes(selectedCase.status)))}
            completing={completing}
            resultMessage={resultMessage}
            onRetry={()=>void loadQueue()}
          />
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
          <IncidentEvidenceCard
            key={session}
            onAccessDenied={handlePanelDenial}
            adminKey={queueDenied?'':key}
            grievanceId={selectedId}
            cases={queue?.cases||[]}
            categories={cachedCategories}
            onSelectCase={gid=>{selectCase(gid);document.getElementById('case-detail')?.scrollIntoView({block:'start'});}}
          />
        </div>

        <HumanReviewWorkbench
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
          onRefreshQueue={()=>void loadQueue()}
        />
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
        <NotificationsPanel key={`notifications-${session}`} adminKey={queueDenied?'':key} grievanceId={selectedId} onAccessDenied={handlePanelDenial} />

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
    </div>
  </main>;
}
