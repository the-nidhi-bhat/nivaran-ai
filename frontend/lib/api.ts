export const API = (process.env.NEXT_PUBLIC_NIVARAN_API_BASE || 'http://127.0.0.1:8000').replace(/\/$/, '');
export type Category = { category_id:string;category:string;subcategory:string;sensitive:number;identity_hiding:number };
export type DraftResponse={grievance_id:string;citizen_token:string;status:string;next_step:string};
export type Grievance={grievance_id:string;description_redacted:string;category_id:string;status:string;broad_location:string;due_at?:string;audit?:Array<{action:string;rule_code:string;reason:string;created_at:string}>};
export type AuditEvent={event_id:string;grievance_id:string;actor:string;action:string;rule_code:string|null;reason:string;created_at:string};
export class ApiError extends Error{readonly status:number;constructor(message:string,status:number){super(message);this.status=status;}}
export async function portalFetch(url:string,options:RequestInit={}){
  const headers=new Headers(options.headers);
  if(headers.get('Authorization')!=='Bearer local-review')return fetch(url,options);
  if(!url.startsWith(API+'/api/'))throw new Error('Invalid API request');
  headers.delete('Authorization');
  headers.set('X-Review-Tab',sessionStorage.getItem('review-tab')||'');
  headers.set('X-Nivaran-Review','1');
  headers.set('X-Review-Action','request');
  headers.set('X-Review-Method',options.method||'GET');
  headers.set('X-Review-Path',url.slice(API.length));
  return fetch('/api/local-review',{...options,credentials:'same-origin',method:'POST',headers,cache:'no-store'});
}
export async function request<T>(path:string, opts:RequestInit={}):Promise<T>{
  const res=await portalFetch(API+path,{...opts,signal:opts.signal ?? AbortSignal.timeout(60000),cache:'no-store'});
  const data=await res.json().catch(()=>{
    if(res.ok) throw new ApiError('The service returned an unreadable response.',502);
    return {};
  });
  if(!res.ok)throw new ApiError(typeof data.detail==='string'?data.detail:`Request failed (${res.status}).`,res.status);
  return data as T;
}
export function jsonRequest(method:string, body:unknown, token?:string):RequestInit{
  return {method,headers:{'Content-Type':'application/json',...(token?{'X-Citizen-Token':token}:{})},body:JSON.stringify(body)};
}
export type OfficerCase={grievance_id:string;description_redacted:string;category_id:string;broad_location:string;status:string;department_id:string|null;created_at:string;due_at?:string|null;sensitive:number;identity_hiding:number;protected_disclosure_review?:number|boolean};
export type WorkOrder={work_order_id:string;grievance_id:string;department_id:string;state:string;idempotency_key:string;completion_note?:string|null;officer_verified:number;completed_at?:string|null;created_at:string};
export type OfficerQueue={cases:OfficerCase[];work_orders:WorkOrder[]};
export type IncidentCandidate={candidate_key:string;category_id:string;broad_location:string;grievance_ids:string[];count:number;status:string;reason:string};
export type SlaAlert={grievance_id:string;due_at:string;hours_remaining:number;severity:string;basis:string};
export type Insights={incident_candidates:IncidentCandidate[];sla_alerts:SlaAlert[];analysis_mode:string;simulated_clock:boolean;simulated_days_ahead:number};
export type SupportingCase={historical_grievance_id:string;category_id:string;score:number;past_status:string;resolution_text?:string|null;basis:string};
export type CaseMemoryResult={
  grievance_id:string;
  retrieval_mode:string;
  mode?:string;
  is_semantic_rag?:boolean;
  retrieval_status?:string;
  model?:string;
  threshold?:number|null;
  fallback_reason?:string|null;
  stats?:Record<string,unknown>;
  supporting_cases:SupportingCase[];
};
export type Department={department_id:string;department_name:string;source:string;service_scope?:string|null;jurisdiction_type?:string|null;jurisdiction_mapping?:string|null;contact_channel?:string|null;mock_webhook_id?:string|null};
export type IncidentGroup={incident_id:string;status:string;rationale:string;created_at:string};
export type IncidentMember={grievance_id:string;description_redacted:string;status:string;broad_location:string;category_id:string;sensitive:number;identity_hiding:number};
export type IncidentGroupDetail=IncidentGroup&{members:IncidentMember[]};
export type Notification={notification_id:string;grievance_id:string;channel:string;event_key?:string;state:string;created_at:string;deduplicated?:boolean};
export type AgentActionRequest={action:string;payload?:Record<string,unknown>;citizen_token?:string};
export type AgentActionResult=Record<string,unknown>;
export function adminRequest(method:string,path:string,body?:unknown,key?:string):RequestInit{
  return {
    method,
    headers: {
      'Content-Type': 'application/json',
      ...(key ? { 'Authorization': `Bearer ${key}` } : {}),
    },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  };
}
export async function createIncidentGroup(incident_id:string,rationale:string,key:string):Promise<IncidentGroup>{
  return request<IncidentGroup>('/api/incident-groups',adminRequest('POST','/api/incident-groups',{incident_id,rationale},key));
}
export async function getIncidentGroup(incident_id:string,key:string):Promise<IncidentGroupDetail>{
  return request<IncidentGroupDetail>(`/api/incident-groups/${encodeURIComponent(incident_id)}`,{headers:{Authorization:`Bearer ${key}`},cache:'no-store'});
}
export async function addIncidentMember(incident_id:string,grievance_id:string,key:string):Promise<{incident_id:string;grievance_id:string;added:boolean}>{
  return request<{incident_id:string;grievance_id:string;added:boolean}>('/api/incident-members',adminRequest('POST','/api/incident-members',{incident_id,grievance_id},key));
}
export async function listIncidentMembers(incident_id:string,key:string):Promise<{incident_id:string;members:IncidentMember[]}>{
  return request<{incident_id:string;members:IncidentMember[]}>(`/api/incident-members/${encodeURIComponent(incident_id)}`,{headers:{Authorization:`Bearer ${key}`},cache:'no-store'});
}
export type ApprovedIncidentGroup={
  incident_id:string;status:string;rationale:string;category_id:string;broad_location:string;
  members:Array<{grievance_id:string;status:string}>;merged:boolean;individual_identities_preserved:boolean;
};
export async function approveIncidentCandidate(body:{
  category_id:string;broad_location:string;grievance_ids:string[];rationale:string;incident_id?:string;
},key:string):Promise<ApprovedIncidentGroup>{
  return request<ApprovedIncidentGroup>('/api/incident-groups/approve',adminRequest('POST','/api/incident-groups/approve',body,key));
}
export async function splitIncidentMember(incident_id:string,grievance_id:string,key:string):Promise<{
  incident_id:string;grievance_id:string;removed:boolean;members_remaining:number;grievance_preserved:boolean;
}>{
  return request(`/api/incident-members/${encodeURIComponent(incident_id)}/${encodeURIComponent(grievance_id)}`,adminRequest('DELETE',`/api/incident-members/${incident_id}/${grievance_id}`,undefined,key));
}
export type SlaScanAlert=SlaAlert&{alert_key?:string;notification_id?:string;persisted:boolean;created_at?:string;historical_baseline?:Record<string,unknown>};
export type SlaScanResult={
  scanned:number;preexisting_alerts:number;persisted_count:number;duplicate_count:number;
  as_of:string;simulated_clock:boolean;simulated_days_ahead:number;analysis_mode:string;model_trained:boolean;
  alerts:SlaScanAlert[];
};
export async function scanSlaEscalations(simulate_days_ahead:number,key:string):Promise<SlaScanResult>{
  return request<SlaScanResult>(`/api/officer/sla/scan?simulate_days_ahead=${encodeURIComponent(simulate_days_ahead)}`,adminRequest('POST',`/api/officer/sla/scan?simulate_days_ahead=${simulate_days_ahead}`,undefined,key));
}
export async function createNotification(grievance_id:string,channel:string,state:string,key:string,event_key?:string):Promise<Notification>{
  return request<Notification>('/api/notifications',adminRequest('POST','/api/notifications',{grievance_id,channel,state,...(event_key?{event_key}:{})},key));
}
export async function listNotifications(key:string,channel?:string,state?:string):Promise<{notifications:Notification[]}>{
  const qs=[];if(channel)qs.push(`channel=${encodeURIComponent(channel)}`);if(state)qs.push(`state=${encodeURIComponent(state)}`);
  const qsStr=qs.length?'?'+qs.join('&'):'';
  return request<{notifications:Notification[]}>(`/api/notifications${qsStr}`,{headers:{Authorization:`Bearer ${key}`},cache:'no-store'});
}
export async function agentRun(action:string,payload?:Record<string,unknown>,citizen_token?:string,key?:string):Promise<AgentActionResult>{
  return request<AgentActionResult>('/api/agent/run',adminRequest('POST','/api/agent/run',{action,payload,citizen_token},key));
}
export async function getCaseMemory(grievance_id:string,key:string):Promise<CaseMemoryResult>{
  return request<CaseMemoryResult>(`/api/officer/case-memory/${encodeURIComponent(grievance_id)}`,{headers:{Authorization:`Bearer ${key}`},cache:'no-store'});
}

export async function officerReviewDecision(grievance_id:string, decision:'approve'|'reject'|'escalate', reviewer:string, reason:string, key:string):Promise<Record<string,unknown>>{
  return request<Record<string,unknown>>(`/api/officer/grievances/${encodeURIComponent(grievance_id)}/review`, adminRequest('POST',`/api/officer/grievances/${grievance_id}/review`, {decision, reviewer, reason}, key));
}

export type IntakeStructuredExtraction={
  normalized_description?:string;
  extracted_facts?:string[]|Record<string,unknown>;
  urgency?:boolean;
  severity?:boolean;
  affected_population?:string[];
  advisory_sentiment?:boolean;
  is_protected?:boolean;
};
export type IntakeCategorySuggestion={
  category_id?:string|null;
  confidence?:number|null;
  abstention_reason?:string|null;
  category_hint_received?:boolean;
  category_hint_applied?:boolean;
};
export type IntakeEditableDraft={
  description?:string;
  category_id?:string|null;
  broad_location?:string|null;
  language?:string|null;
};
export type LLMAdvisory={
  mode?:string;           // llm_inference | deterministic_fallback | error_fallback | disabled
  real_call?:boolean;
  provider?:string|null;
  model_id?:string|null;
  latency_ms?:number|null;
  structured?:Record<string,unknown>;
  error?:string|null;
  advisory_only?:boolean;
};

export type IntakeDraftResponse={
  status?:string;
  submitted?:boolean;
  request_id?:string;
  source_mode?:string;
  structured_extraction?:IntakeStructuredExtraction;
  category_suggestion?:IntakeCategorySuggestion;
  missing_fields?:string[];
  open_questions?:string[];
  editable_draft?:IntakeEditableDraft;
  retrieval_evidence?:Record<string,unknown>;
  clarification_applied?:boolean;
  llm_advisory?:LLMAdvisory|null;
};
export type IntakeDraftRequest={
  description:string;
  category_id?:string;
  broad_location?:string;
  language?:string;
  request_id?:string;
  request_secret?:string;
};
export type IntakeClarifyRequest=IntakeDraftRequest & {clarification_response:string};

export async function postIntakeDraft(body:IntakeDraftRequest, signal?:AbortSignal):Promise<IntakeDraftResponse>{
  return request<IntakeDraftResponse>('/api/intake/draft', {...jsonRequest('POST', body), ...(signal ? {signal} : {})});
}
export async function postIntakeClarify(body:IntakeClarifyRequest, signal?:AbortSignal):Promise<IntakeDraftResponse>{
  return request<IntakeDraftResponse>('/api/intake/clarify', {...jsonRequest('POST', body), ...(signal ? {signal} : {})});
}

export type VoiceTranscribeResponse={
  status?:string;
  real_call?:boolean;
  transcript?:string;
  editable_transcript?:string;
  detected_language?:string|null;
  language_hint?:string|null;
  needs_review?:boolean;
  error?:string|null;
  source?:string|null;
  duration_seconds?:number|null;
  submitted?:boolean;
  message?:string|null;
};

export async function postVoiceTranscribe(file:Blob, consent:boolean, language:string):Promise<VoiceTranscribeResponse>{
  const form=new FormData();
  form.append('audio', file, (file as File).name || 'recording.webm');
  form.append('consent', consent ? 'true' : 'false');
  form.append('language', language);
  const res=await fetch(API+'/api/voice/transcribe',{method:'POST',body:form,cache:'no-store'});
  const data=await res.json().catch(()=>{
    if(res.ok) throw new ApiError('The service returned an unreadable response.',502);
    return {};
  });
  if(!res.ok)throw new ApiError(typeof data?.detail==='string'?data.detail:(typeof data?.message==='string'?data.message:`Request failed (${res.status}).`),res.status);
  return data as VoiceTranscribeResponse;
}
