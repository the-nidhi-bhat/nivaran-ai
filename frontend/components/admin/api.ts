import {request, type OfficerCase} from '@/lib/api';
import type {Scope} from '@/components/officer/command-api';
import type {GeographicSelection} from '@/lib/geography';

export type Page<T> = {grievances: T[]; pagination: {total: number; limit: number; page: number}};
export type Grievance = Omit<OfficerCase, 'sensitive' | 'identity_hiding'> & {
  broad_location: string; due_at: string | null; sensitive: boolean; identity_hiding: boolean;
};
export type RegionalSummary = {
  jurisdiction: Scope | null; case_count: number; status_counts: Record<string, number>;
  resolution_quality: {partial: number; disputed: number; citizen_feedback_present: number};
  direct_staff_count: number; open_incident_count: number;
};
export type Staff = {
  user_id: number; username: string; role: string; is_active: boolean; department_assignment: string | null;
  jurisdiction: Scope; delegated_roles: string[]; max_direct_staff: number; provisioned_at: string;
};
export type Department = {department_id: string; department_name: string; service_scope: string; jurisdiction_type: string};
export type ServiceArea = Scope & {area_id: string; department_id: string; reason: string; created_at: string};
export type Directory = {departments: Department[]; service_areas: ServiceArea[]};
export type Category = {
  category_id: string; category: string; subcategory: string; responsible_department_id: string;
  baseline_sla_days: number; sensitive: boolean; identity_hiding: boolean; auto_resolution_allowed: boolean;
  default_priority: string; policy_note: string;
};
export type Policy = {
  policy_version_id: string; category_id: string; version: number; jurisdiction: Scope;
  sla_days: number; default_priority: string; policy_note: string;
};
export type Catalogue = {category_master: Category[]; jurisdiction_overrides: Policy[]};
export type Incident = {incident_id: string; status: string; rationale: string; created_at: string; grievance_ids: string[]; member_count: number};
export type Escalation = {notification_id: string; grievance_id: string; category_id: string; due_at: string | null; state: string; event_key: string; created_at: string};
export type Health = {status: string; database_integrity: string; schema_version: number; category_count: number; regional_authorization_ready: boolean; external_delivery: string};

export const scopeKeys = ['region_code', 'district_code', 'subdistrict_code', 'locality_code'] as const;

export function scopeText(scope?: Scope | null) {
  return scopeKeys.flatMap(key => scope?.[key] ? [scope[key]] : []).join(' / ');
}
export function selectedScope(value: GeographicSelection): Scope {
  return {region_code: value.region?.code, district_code: value.district?.code,
    subdistrict_code: value.subdistrict?.code, locality_code: value.locality?.code};
}
export function withinScope(parent: Scope, child: Scope) {
  return scopeKeys.some(key => Boolean(child[key])) && scopeKeys.every(key => !parent[key] || parent[key] === child[key]);
}
export function adminGet<T>(token: string, path: string, signal: AbortSignal) {
  if (path.startsWith('/geography/')) return request<T>(path, {signal});
  return request<T>(path, {signal, headers: {Authorization: `Bearer ${token}`}});
}
export function adminWrite<T>(token: string, path: string, method: 'POST' | 'PATCH' | 'DELETE', body?: object) {
  return request<T>(path, {method, signal: AbortSignal.timeout(15000), headers: {
    Authorization: `Bearer ${token}`, ...(body ? {'Content-Type': 'application/json'} : {}),
  }, body: body ? JSON.stringify(body) : undefined});
}
export async function readCaseSet(token: string, query: string, signal: AbortSignal) {
  const unique = new Map<string, Grievance>();
  let total: number | undefined;
  let page = 1;
  do {
    const params = new URLSearchParams(query);
    params.set('page', String(page));
    params.set('limit', '100');
    const result = await adminGet<Page<Grievance>>(token, '/api/admin/grievances?' + params, signal);
    total ??= result.pagination.total;
    if (result.pagination.total !== total || result.pagination.page !== page || result.pagination.limit !== 100 ||
        result.grievances.length !== Math.min(100, Math.max(0, total - (page - 1) * 100))) {
      throw new Error('Regional case collection changed during pagination');
    }
    for (const row of result.grievances) unique.set(row.grievance_id, row);
    page++;
  } while ((page - 1) * 100 < total);
  if (unique.size !== total) throw new Error('Regional case collection changed during pagination');
  return [...unique.values()];
}
export function forOfficer(row: Grievance): OfficerCase {
  return {...row, description_redacted: row.sensitive || row.identity_hiding || row.protected_disclosure_review ? '' : row.description_redacted,
    sensitive: Number(row.sensitive), identity_hiding: Number(row.identity_hiding)};
}

type OrderSummary = {work_order_id: string; grievance_id: string; state: string; created_at: string; assigned_to_user_id?: number | null};
type OrderPage = {cases: Array<{grievance_id: string}>; work_orders: OrderSummary[]; pagination: Page<Grievance>['pagination']};

export async function readWorkOrders(token: string, signal: AbortSignal) {
  const uniqueCases = new Set<string>();
  const orders = new Map<string, OrderSummary>();
  let total: number | undefined;
  let page = 1;
  do {
    const params = new URLSearchParams({page: String(page), limit: '100'});

    const result = await adminGet<OrderPage>(token, '/api/officer/queue?' + params, signal);
    total ??= result.pagination.total;
    if (result.pagination.total !== total || result.pagination.page !== page || result.pagination.limit !== 100 ||
        result.cases.length !== Math.min(100, Math.max(0, total - (page - 1) * 100))) {
      throw new Error('Regional work order collection changed during pagination');
    }
    const pageIds = new Set(result.cases.map(item => item.grievance_id));
    for (const id of pageIds) uniqueCases.add(id);
    for (const order of result.work_orders) {
      if (!pageIds.has(order.grievance_id)) continue;
      const {work_order_id, grievance_id, state, created_at, assigned_to_user_id} = order;
      orders.set(work_order_id, {work_order_id, grievance_id, state, created_at, assigned_to_user_id});
    }
    page++;
  } while ((page - 1) * 100 < total);
  if (uniqueCases.size !== total) throw new Error('Regional work order collection changed during pagination');
  return [...orders.values()];
}
