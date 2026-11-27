export const API = (process.env.NEXT_PUBLIC_NIVARAN_API_BASE || 'http://127.0.0.1:8000').replace(/\/$/, '');
export type Category = { category_id:string;category:string;subcategory:string;sensitive:number;identity_hiding:number };
export type DraftResponse={grievance_id:string;citizen_token:string;status:string;next_step:string};
export type Grievance={grievance_id:string;description_redacted:string;category_id:string;status:string;broad_location:string;due_at?:string;audit?:Array<{action:string;rule_code:string;reason:string;created_at:string}>};
export async function request<T>(path:string, opts:RequestInit={}):Promise<T>{
  const res=await fetch(API+path,{...opts,cache:'no-store'});
  const data=await res.json().catch(()=>({}));
  if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:`Request failed (${res.status}).`);
  return data as T;
}
export function jsonRequest(method:string, body:unknown, token?:string):RequestInit{
  return {method,headers:{'Content-Type':'application/json',...(token?{'X-Citizen-Token':token}:{})},body:JSON.stringify(body)};
}
