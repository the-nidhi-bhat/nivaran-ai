import {request} from '@/lib/api';

export type CitizenCase = {
  grievance_id: string; description?: string; category_id: string; broad_location: string; status: string;
  created_at: string; confirmed_at: string | null; due_at: string | null; department_id: string | null;
  district_code?: string | null; subdistrict_code?: string | null; locality_code?: string | null;
  jurisdiction_status?: 'RESOLVED' | 'UNRESOLVED'; review_reason?: string | null;
};
export type DashboardData = {user_id: number; total_grievances: number; status_counts: Record<string, number>;
  citizen_notifications: number; recent_grievances: CitizenCase[]};

export function citizenRead<T>(token: string, path: string, signal?: AbortSignal) {
  return request<T>(path, {signal, headers: {Authorization: `Bearer ${token}`}});
}

export function citizenWrite<T>(token: string, path: string, method: 'POST' | 'PATCH' | 'DELETE', data?: object) {
  return request<T>(path, {method, signal: AbortSignal.timeout(25000), headers: {
    Authorization: `Bearer ${token}`, ...(data ? {'Content-Type': 'application/json'} : {}),
  }, body: data ? JSON.stringify(data) : undefined});
}

export const casePath = (id: string) => '/api/grievances/' + encodeURIComponent(id);
export const caseId = (value: string) => /^NIV-[0-9A-F]{10}$/.test(value);

export type Consent = {consent_id: string; expires: string; text: string};
export type ConsentDetail = {text: string; consent: {id: string; owner: number; helper: number; gid: string | null;
  expires: string; clarify: number; revoked: number}};

export type CitizenAudit = {action: string; rule_code: string | null; reason: string; created_at: string};
export type CitizenWorkOrder = {work_order_id: string; state: string; created_at: string; completed_at: string | null};
export type ResolutionContract = {
  category_id: string; department_id: string | null; required_evidence_types: string[];
  officer_assertion_required: boolean; citizen_verification_required: boolean;
  latest_assertion: {work_order_id: string; due_at?: string | null} | null;
};
export type CitizenTracking = CitizenCase & {
  repair_evidence?: {evidence_id: string; work_order_id: string; evidence_type: string; caption: string; created_at: string}[];
  repair_files?: {evidence_id: string; version: number; work_order_id: string}[];
  description?: string; closed_at?: string | null; audit?: CitizenAudit[];
  work_orders?: CitizenWorkOrder[]; resolution_status?: string; resolution_contract?: ResolutionContract;
};
export type GrievancePage = {
  cases: CitizenCase[];
  pagination: {page: number; limit: number; total: number; returned: number; pages: number};
};
export type CitizenNotification = {
  notification_id: string; grievance_id: string; channel: string; event_key?: string;
  state: string; created_at: string; deduplicated?: boolean;
};
export const acknowledgeCitizenNotification = (token: string, notificationId: string) =>
  citizenWrite<{acknowledged: boolean; idempotent: boolean}>(
    token,
    `/api/notifications/${encodeURIComponent(notificationId)}/acknowledge`,
    'POST',
    {note: 'Citizen acknowledged notification.'},
  );
export type FeedbackResolution = 'resolved' | 'partial' | 'not_resolved';
export type DisputeReason = 'incomplete_work' | 'issue_recurred' | 'wrong_location' | 'other';
export type FeedbackInput = {
  resolution: FeedbackResolution; note?: string; dispute_reason?: DisputeReason;
  evidence_ids?: string[]; work_order_id?: string;
};
export const citizenStatuses = [
  'DRAFT', 'ASSIGNED', 'HUMAN_REVIEW', 'REOPENED', 'AWAITING_CITIZEN', 'PARTIALLY_RESOLVED', 'CLOSED',
] as const;
