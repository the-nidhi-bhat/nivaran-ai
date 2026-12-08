import {request, type OfficerQueue} from '@/lib/api';

export const statuses = ['DRAFT', 'HUMAN_REVIEW', 'ASSIGNED', 'AWAITING_CITIZEN', 'PARTIALLY_RESOLVED', 'REOPENED', 'CLOSED'] as const;
export type Scope = Partial<Record<'region_code' | 'district_code' | 'subdistrict_code' | 'locality_code', string>>;
export type OfficerUser = {
  user_id: number;
  username: string;
  role: string;
  is_active: boolean;
  department_assignment: string | null;
  profile: {display_name: string | null; preferred_language: 'en' | 'hi' | 'mr'};
};
export type Dashboard = {
  scope: Scope;
  status_counts: Partial<Record<typeof statuses[number], number>>;
  overdue_count: number;
  pending_notification_count: number;
  workload: {assigned_to_me: number; unassigned: number};
};
export type QueueOrder = OfficerQueue['work_orders'][number] & {is_assigned?: boolean; is_assigned_to_me?: boolean; assigned_to_user_id?: number | null};
export type QueuePage = OfficerQueue & {
  work_orders: QueueOrder[];
  pagination: {page: number; limit: number; total: number};
};
export type WorkbenchOrder = Pick<QueueOrder, 'work_order_id' | 'department_id' | 'state' | 'assigned_to_user_id' | 'officer_verified' | 'completed_at' | 'created_at'>;
export type CompletionEvidence = {evidence_id: string; work_order_id: string; evidence_type: string; caption: string; created_at: string};
export type CaseEvent = {actor: string; action: string; rule_code: string | null; reason: string; created_at: string};
export type Workbench = {
  grievance_id: string;
  status: string;
  category_id: string;
  category_name: string;
  department_id: string | null;
  broad_location: string;
  description_redacted: string;
  protected: boolean;
  policy: {sensitive: boolean; identity_hiding: boolean; auto_resolution_allowed: boolean; human_review_required: boolean; reasons: string[]; policy_note: string | null};
  ai_advisory: {candidate_category_id?: string | null; candidate_confidence?: number; retrieval_status?: string; source_mode?: string; abstention_reason?: string | null; workflow_authority: 'NONE'};
  case_memory: {available: boolean; retrieval_mode?: string; retrieval_status?: string; supporting_cases?: Array<{historical_grievance_id: string; category_id: string; basis: string | null}>};
  review_status: {latest_decision: string | null; open_dispute: boolean};
  work_orders: WorkbenchOrder[];
  completion_evidence: CompletionEvidence[];
  assignment_history: Array<{previous_assignee_user_id: number | null; assignee_user_id: number | null; previous_department_id: string | null; department_id: string | null; reason: string; created_at: string}>;
  trust_trail: CaseEvent[];
};
export type DecisionEvent = {
  event_id: string;
  grievance_id: string;
  action: string;
  actor_role: string;
  rule: string | null;
  at: string;
  policy_version: string;
  work_order_id: string | null;
  human_review?: boolean;
  advisory_decision?: {model: string; confidence: number; authorization: string; outcome: string};
};
export type DecisionTrail = {events: DecisionEvent[]; chain_valid: boolean; head: string};
export function officerRequest<T>(path: string, token: string, signal?: AbortSignal) {
  return request<T>(path, {headers: {Authorization: `Bearer ${token}`}, signal});
}
export function officerPost<T>(path: string, token: string, body: object) {
  return request<T>(path, {method: 'POST', headers: {Authorization: `Bearer ${token}`, 'Content-Type': 'application/json'}, body: JSON.stringify(body)});
}

export function queuePage(token: string, query: URLSearchParams, page: number, limit: number, signal?: AbortSignal) {
  const params = new URLSearchParams(query);
  params.set('page', String(page));
  params.set('limit', String(limit));
  return officerRequest<QueuePage>(`/api/officer/queue?${params}`, token, signal);
}
export async function allQueuePages(token: string, query = new URLSearchParams(), signal?: AbortSignal) {
  const limit = 100;
  const cases = new Map<string, QueuePage['cases'][number]>();
  const orders = new Map<string, QueueOrder>();
  for (let page = 1; ; page++) {
    const result = await queuePage(token, query, page, limit, signal);
    for (const item of result.cases) cases.set(item.grievance_id, item);
    for (const order of result.work_orders) orders.set(order.work_order_id, order);
    if (page * limit >= result.pagination.total) break;
  }
  return {cases: [...cases.values()], work_orders: [...orders.values()].filter(order => cases.has(order.grievance_id))};
}
