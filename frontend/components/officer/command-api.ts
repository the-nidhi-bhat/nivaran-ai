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
type QueueOrder = OfficerQueue['work_orders'][number] & {assigned_to_user_id?: number | null};
export type QueuePage = OfficerQueue & {
  work_orders: QueueOrder[];
  pagination: {page: number; limit: number; total: number};
};
export type Workbench = {
  status: string;
  completion_evidence: Array<{evidence_id: string; evidence_type: string; caption: string; created_at: string}>;
  review_status: {open_dispute: boolean};
};
export function officerRequest<T>(path: string, token: string, signal?: AbortSignal) {
  return request<T>(path, {headers: {Authorization: `Bearer ${token}`}, signal});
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
