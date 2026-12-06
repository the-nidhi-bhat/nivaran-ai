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
