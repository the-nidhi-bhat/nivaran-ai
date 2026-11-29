'use client';
import {useRef,useState} from 'react';
import {ShieldCheck,RefreshCw,KeyRound,Users,FileCheck2,AlarmClock,Network,LayoutDashboard,ListChecks,FileSearch,History,BrainCircuit} from 'lucide-react';
import {request,jsonRequest,ApiError,type AuditEvent,type OfficerQueue,type Insights,type CaseMemoryResult,type Department} from '@/lib/api';
import AuditTimeline from '@/components/officer/AuditTimeline';
import CaseQueue from '@/components/officer/CaseQueue';
import CaseDetail from '@/components/officer/CaseDetail';
import InsightsPanel from '@/components/officer/InsightsPanel';
import WorkOrders from '@/components/officer/WorkOrders';
import CaseMemoryPanel from '@/components/officer/CaseMemory';
import cachedCategories from '@/data/categories.json';

const SECTIONS=[
  {href:'#overview',label:'Overview',Icon:LayoutDashboard},
  {href:'#queue',label:'Case queue',Icon:ListChecks},
  {href:'#case-detail',label:'Case detail',Icon:FileSearch},
  {href:'#radar',label:'RootCause Radar',Icon:Network},
  {href:'#sla',label:'SLA Rescue',Icon:AlarmClock},
  {href:'#work-orders',label:'ProofLock',Icon:FileCheck2},
  {href:'#memory',label:'Case memory',Icon:BrainCircuit},
  {href:'#audit',label:'Audit trail',Icon:History},
] as const;

export default function Officer(){
  const[key,setKey]=useState('');
  const generation=useRef(0);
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
    generation.current++;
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
  }

  async function loadQueue(){
    const gen=generation.current;
    if(!key){setQueue(null);setQueueError(null);setQueueDenied(false);setQueueLoading(false);return;}
    setQueueLoading(true);setQueueError(null);setQueueDenied(false);
    try{
      const q=await request<OfficerQueue>('/api/officer/queue',{headers:headers()});
      if(gen!==generation.current)return;
      setQueue(q);
      if(selectedId&&!q.cases.some(c=>c.grievance_id===selectedId))setSelectedId(null);
    }catch(e){
      if(gen!==generation.current)return;
      setQueue(null);
      setQueueDenied(e instanceof ApiError&&e.status===403);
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
      setInsights(null);
      setInsightsDenied(e instanceof ApiError&&e.status===403);
      setInsightsError(String(e));
    }finally{
      if(gen===generation.current)setInsightsLoading(false);
    }
  }

  async function loadAudit(){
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
      setAudit(null);
      setAuditDenied(e instanceof ApiError&&e.status===403);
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
    setMemoryLoading(true);setMemoryError(null);setMemoryDenied(false);setMemory(null);
    try{
      const m=await request<CaseMemoryResult>(`/api/officer/case-memory/${encodeURIComponent(gid)}`,{headers:headers()});
      if(gen!==generation.current||seq!==memorySeq.current)return;
      setMemory(m);
    }catch(e){
      if(gen!==generation.current||seq!==memorySeq.current)return;
      setMemory(null);
      setMemoryDenied(e instanceof ApiError&&e.status===403);
      setMemoryError(String(e));
    }finally{
      if(gen===generation.current)setMemoryLoading(false);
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
    setSelectedId(gid);
    setMemoryCaseId(gid);
    setMemory(null);setMemoryError(null);setMemoryDenied(false);
    const order=queue?.work_orders.find(w=>w.grievance_id===gid);
    if(order)setSelectedOrder(order.work_order_id);else setSelectedOrder('');
    setNote('');setResultMessage(null);
  }

  function showAuditFor(gid:string){
    setAuditScope(gid);
    document.getElementById('audit')?.scrollIntoView({behavior:'smooth',block:'start'});
  }

  function findMemoryFor(gid:string){
    setMemoryCaseId(gid);
    void loadMemory(gid);
    document.getElementById('memory')?.scrollIntoView({behavior:'smooth',block:'start'});
  }

  async function finish(){
    if(completingRef.current)return;
    const gid=selectedOrder.trim();
    const body=note.trim();
    if(!gid||body.length<15||!key)return;
    const gen=generation.current;
    completingRef.current=true;
    setCompleting(true);
    setResultMessage(null);
    try{
      const r=await request<{status:string;grievance_status?:string}>(`/api/officer/work-orders/${encodeURIComponent(gid)}/complete`,
        {...jsonRequest('POST',{completion_note:body}),headers:{'X-Demo-Admin-Key':key,'Content-Type':'application/json'}});
      if(gen!==generation.current)return;
      setResultMessage(`Work order: ${r.status}. Grievance status: ${r.grievance_status||'updated'}. Citizen confirmation is still required before any case can close.`);
      setNote('');
      await Promise.all([loadQueue(),loadAudit()]);
    }catch(e){
      if(gen===generation.current)setResultMessage(String(e));
    }finally{
      completingRef.current=false;
      setCompleting(false);
    }
  }

  const department=(id?:string|null)=>id?(departments?.find(d=>d.department_id===id)||null):null;
  const selectedCase=selectedId?(queue?.cases.find(c=>c.grievance_id===selectedId)||null):null;
  const caseWorkOrder=selectedId?queue?.work_orders.find(w=>w.grievance_id===selectedId)||null:null;

  const metrics=[
    {label:'Cases in queue',Icon:Users,value:queue?queue.cases.length:null,sub:queue?`${queue.cases.filter(c=>c.status==='HUMAN_REVIEW').length} in human review`:'Awaiting dashboard load'},
    {label:'Open work orders',Icon:FileCheck2,value:queue?queue.work_orders.filter(w=>w.state!=='COMPLETED').length:null,sub:queue?`${queue.work_orders.length} work order(s) total`:'Awaiting dashboard load'},
    {label:simulateDays>0?'SLA alerts (simulated)':'SLA alerts',Icon:AlarmClock,value:insights?insights.sla_alerts.length:null,sub:insights?`${insights.sla_alerts.filter(a=>a.severity==='OVERDUE').length} overdue${simulateDays>0?' (simulated clock)' :''}`:'Awaiting dashboard load'},
    {label:'Incident candidates',Icon:Network,value:insights?insights.incident_candidates.length:null,sub:insights?'Heuristic groups · officer review required':'Awaiting dashboard load'},
  ];

  return <main className="wrap page officer-page">
    <header className="officer-head" id="overview">
      <div>
        <span className="officer-eyebrow"><ShieldCheck size={15} aria-hidden="true"/> OFFICER COMMAND CENTER · DEMO ACCESS ONLY</span>
        <h1>From tickets to accountable action.</h1>
        <p>Review synthetic complaints, mock work orders, incident suggestions and SLA warnings — every decision traceable, nothing auto-closed.</p>
      </div>
      <div className="officer-head-meta">
        <span className="o-flag o-flag--light">Synthetic Nanded demo data</span>
        <span className="o-flag o-flag--light">Deterministic baseline</span>
        <span className="o-flag o-flag--light">No real department messages</span>
      </div>
    </header>

    <div className="notice">Never deploy this demo key mechanism publicly or use real citizen data. Production requires real RBAC, encryption, and protected audit access.</div>

    <div className="officer-shell">
      <nav className="officer-side" aria-label="Officer sections">
        <p className="officer-side-title">Sections</p>
        <ul>
          {SECTIONS.map(({href,label,Icon})=><li key={href}><a href={href}><Icon size={16} aria-hidden="true"/>{label}</a></li>)}
        </ul>
        <p className="micro officer-side-note">All metrics are derived from authorized local API responses. Nothing is predicted or fabricated.</p>
      </nav>

      <div className="officer-main">
        <section className="card o-card o-command" aria-labelledby="cmd-heading">
          <div className="o-card-head">
            <div className="icon-heading"><KeyRound size={20} aria-hidden="true"/><h2 id="cmd-heading">Demo access</h2></div>
            <span className="o-flag o-flag--navy">Key stays in memory only</span>
          </div>
          <div className="o-command-row">
            <label className="field o-field"><span>Local demo officer key</span>
              <input type="password" value={key} onChange={e=>changeKey(e.target.value)} placeholder="Value of NIVARAN_DEMO_ADMIN_KEY" autoComplete="off" spellCheck={false}/>
            </label>
            <button type="button" className="button primary" disabled={busy||!key.trim()} onClick={()=>void refresh()}>
              <RefreshCw size={17} aria-hidden="true"/> {busy?'Loading…':'Load dashboard'}
            </button>
          </div>
          <p className="micro">Editing the key clears all loaded officer data immediately. The key is never persisted to storage, URLs or logs.</p>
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
            simulateDays={simulateDays}
            onSimulateDays={changeSimulateDays}
            onRetry={()=>void loadInsights(simulateDays)}
            onSelectCase={selectCase}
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
            completing={completing}
            resultMessage={resultMessage}
            onRetry={()=>void loadQueue()}
          />
          <CaseMemoryPanel
            caseId={memoryCaseId}
            onCaseIdChange={v=>{setMemoryCaseId(v);setMemory(null);setMemoryError(null);setMemoryDenied(false);}}
            memory={memory}
            loading={memoryLoading}
            error={memoryError}
            denied={memoryDenied}
            canLoad={!!key.trim()}
            onSearch={()=>void loadMemory(memoryCaseId)}
          />
        </div>

        <AuditTimeline
          events={audit}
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
