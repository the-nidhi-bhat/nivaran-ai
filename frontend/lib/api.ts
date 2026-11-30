export const API = (process.env.NEXT_PUBLIC_NIVARAN_API_BASE || 'http://127.0.0.1:8000').replace(/\/$/, '');
export type Category = { category_id:string;category:string;subcategory:string;sensitive:number;identity_hiding:number };
export type DraftResponse={grievance_id:string;citizen_token:string;status:string;next_step:string};
export type Grievance={grievance_id:string;description_redacted:string;category_id:string;status:string;broad_location:string;due_at?:string;audit?:Array<{action:string;rule_code:string;reason:string;created_at:string}>};
export type AuditEvent={event_id:string;grievance_id:string;actor:string;action:string;rule_code:string|null;reason:string;created_at:string};
export class ApiError extends Error{readonly status:number;constructor(message:string,status:number){super(message);this.status=status;}}
export async function request<T>(path:string, opts:RequestInit={}):Promise<T>{
  const res=await fetch(API+path,{...opts,signal:opts.signal ?? AbortSignal.timeout(15000),cache:'no-store'});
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
export type OfficerCase={grievance_id:string;description_redacted:string;category_id:string;broad_location:string;status:string;department_id:string|null;created_at:string;due_at?:string|null;sensitive:number;identity_hiding:number};
export type WorkOrder={work_order_id:string;grievance_id:string;department_id:string;state:string;idempotency_key:string;completion_note?:string|null;officer_verified:number;completed_at?:string|null;created_at:string};
export type OfficerQueue={cases:OfficerCase[];work_orders:WorkOrder[]};
export type IncidentCandidate={candidate_key:string;category_id:string;broad_location:string;grievance_ids:string[];count:number;status:string;reason:string};
export type SlaAlert={grievance_id:string;due_at:string;hours_remaining:number;severity:string;basis:string};
export type Insights={incident_candidates:IncidentCandidate[];sla_alerts:SlaAlert[];analysis_mode:string;simulated_clock:boolean;simulated_days_ahead:number};
export type SupportingCase={historical_grievance_id:string;category_id:string;score:number;past_status:string;resolution_text?:string|null;basis:string};
export type CaseMemoryResult={grievance_id:string;retrieval_mode:string;supporting_cases:SupportingCase[]};
export type Department={department_id:string;department_name:string;source:string;service_scope?:string|null;jurisdiction_type?:string|null;jurisdiction_mapping?:string|null;contact_channel?:string|null;mock_webhook_id?:string|null};
