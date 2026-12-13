import {request, type AuditEvent, type Notification, type OfficerCase} from '@/lib/api';
import type {DecisionTrail, Scope} from '@/components/officer/command-api';

export type AuditSummary = {jurisdiction: Scope | null; case_count: number; status_counts: Record<string, number>; audit_event_count: number; read_only: boolean};
export type Pagination = {page: number; limit: number; total: number};
export type AuditPage = {events: AuditEvent[]; pagination: Pagination};
export type Order = {work_order_id: string; grievance_id: string; state: string; department_id: string; created_at: string;
  completed_at?: string | null; officer_verified?: number; assigned_to_user_id?: number | null};
export type Queue = {cases: OfficerCase[]; work_orders: Order[]; pagination: Pagination};
export type CaseLedger = DecisionTrail;
export type Notifications = {notifications: Notification[]};

export const encoded = encodeURIComponent;
export const locked = (row: OfficerCase) => Boolean(row.sensitive || row.identity_hiding || row.protected_disclosure_review);
export const pathForCase = (id: string) => '/api/trust/cases/' + encoded(id);
export const read = <T>(token: string, path: string, signal: AbortSignal) =>
  request<T>(path, {signal, headers: {Authorization: `Bearer ${token}`}});

export function auditPath(fields: {id?: string; action?: string; page?: number; limit?: number} = {}) {
  const params = new URLSearchParams({page: String(fields.page ?? 1), limit: String(fields.limit ?? 25)});
  if (fields.id) params.set('grievance_id', fields.id);
  if (fields.action) params.set('action', fields.action);
  return '/api/auditor/audit?' + params;
}

export async function readAuditSet(token: string, id: string | undefined, signal: AbortSignal) {
  const events: AuditEvent[] = [];
  const seen = new Set<string>();
  let total: number | undefined;
  let page = 1;
  do {
    const result = await read<AuditPage>(token, auditPath({id, page, limit: 100}), signal);
    total ??= result.pagination.total;
    if (result.pagination.total !== total || result.pagination.page !== page || result.pagination.limit !== 100 ||
        result.events.length !== Math.min(100, Math.max(0, total - (page - 1) * 100))) {
      throw new Error('Audit results changed during pagination');
    }
    for (const event of result.events) {
      if (seen.has(event.event_id) || (id && event.grievance_id !== id)) throw new Error('Audit results changed during pagination');
      events.push(event);
      seen.add(event.event_id);
    }
    page++;
  } while ((page - 1) * 100 < total);
  return events;
}

export async function readCase(token: string, id: string, signal: AbortSignal) {
  let page = 1;
  let total: number | undefined;
  do {
    const queue = await read<Queue>(token, '/api/officer/queue?' + new URLSearchParams({search: id, page: String(page), limit: '100'}), signal);
    total ??= queue.pagination.total;
    if (queue.pagination.total !== total || queue.pagination.page !== page || queue.pagination.limit !== 100) {
      throw new Error('Case results changed during pagination');
    }
    const row = queue.cases.find(item => item.grievance_id === id);
    if (row) {
      const restricted = locked(row);
      const orders = restricted ? [] : queue.work_orders.filter(order => order.grievance_id === id)
        .map(({work_order_id, grievance_id, state, department_id, created_at, completed_at, officer_verified, assigned_to_user_id}) =>
          ({work_order_id, grievance_id, state, department_id, created_at, completed_at, officer_verified, assigned_to_user_id}));
      return {row: restricted ? {...row, broad_location: '', description_redacted: ''} : row, orders};
    }
    page++;
  } while ((page - 1) * 100 < total);
  return null;
}

export const reviews = new Set(['REVIEW_APPROVED', 'REVIEW_REJECTED', 'REVIEW_ESCALATED', 'HUMAN_APPROVED_CLOSURE']);
export const disputes = new Set(['DISPUTE', 'PARTIAL_RESOLUTION']);
export const corrective = new Set(['CORRECTIVE_ACTION_CREATED', 'CORRECTIVE_WORK_ORDER']);

export function checkProof(row: OfficerCase, orders: Order[], ledger: CaseLedger, notifications: Notification[]) {
  if (locked(row)) return 'protected' as const;
  if (!ledger.chain_valid || !ledger.events.length) return 'unavailable' as const;
  if (row.status === 'REOPENED' || row.status === 'PARTIALLY_RESOLVED') return 'disputed' as const;
  if (orders.some(order => order.grievance_id !== row.grievance_id || !Number.isFinite(Date.parse(order.created_at)))) return 'unavailable' as const;
  const sorted = [...orders].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
  const current = sorted[0];
  if (!current || !Number.isFinite(Date.parse(current.created_at)) ||
      (sorted[1] && Date.parse(sorted[1].created_at) === Date.parse(current.created_at))) return 'unavailable' as const;
  if (current.state !== 'COMPLETED' || !current.officer_verified) return 'unverified' as const;
  const completedAt = Date.parse(current.completed_at ?? '');
  const events = ledger.events.filter(event => event.grievance_id === row.grievance_id);
  const completion = events.findIndex(event => event.work_order_id === current.work_order_id &&
    event.action === 'WORK_COMPLETED' && Date.parse(event.at) === completedAt);
  if (completion < 0) return 'unavailable' as const;
  const closure = events.findIndex((event, index) => index > completion && event.work_order_id === current.work_order_id &&
    event.actor_role === 'POLICY_ENGINE' && event.action === 'AUTO_CLOSE' && event.rule === 'PROOFLOCK_PASSED' &&
    Date.parse(event.at) >= completedAt);
  const later = events.slice(completion + 1);
  if (later.some(event => disputes.has(event.action) || corrective.has(event.action)) ||
      (closure >= 0 && events.slice(closure + 1).some(event => event.action === 'AUTO_CLOSE_DENIED'))) return 'unverified' as const;
  if (closure < 0 || row.status !== 'CLOSED') return row.status === 'AWAITING_CITIZEN' ? 'pending' as const : 'unverified' as const;
  const closedAt = Date.parse(events[closure].at);
  const recordedResponse = notifications.some(record => record.grievance_id === row.grievance_id &&
    record.channel === 'citizen_portal' && record.event_key === 'resolution-citizen-confirmed' &&
    Date.parse(record.created_at) >= closedAt);
  return recordedResponse ? 'verified' as const : 'unavailable' as const;
}
