import {portalFetch} from '@/lib/api';
import {API, ApiError, request} from './api';
import {clearSession, getSessionToken, setSessionToken} from './auth';
import type {Locale} from './i18n';

export const portals = {
  citizen: '/citizen/dashboard', officer: '/officer', regional_admin: '/admin', auditor: '/auditor',
} as const;
export type AccountRole = keyof typeof portals;
export type Account = {
  user_id: number; username: string; role: AccountRole; is_active: boolean;
  profile: {display_name: string | null; preferred_language: Locale; district_code: string | null; subdistrict_code: string | null; locality_code: string | null};
  role_metadata: {dashboard: AccountRole};
};
export type AccountSession = {session_id: string; created_at: number; expires_at: number};
type IssuedSession = {access_token: string; token_type: string; expires_at: string; user: Account};

export function portalFor(user: Account) {
  if (!user.is_active || !Object.prototype.hasOwnProperty.call(portals, user.role) || user.role_metadata?.dashboard !== user.role) {
    throw new ApiError('Unsupported account role', 403);
  }
  return portals[user.role];
}

export function forgetSession(token: string) {
  if (getSessionToken() === token) clearSession();
}

export function accountRequest<T>(path: string, options: {token?: string; body?: object; method?: string; signal?: AbortSignal} = {}) {
  const {token, body, method = body ? 'POST' : 'GET', signal} = options;
  return request<T>('/api/auth' + path, {
    method, signal,
    headers: {...(token ? {Authorization: `Bearer ${token}`} : {}), ...(body ? {'Content-Type': 'application/json'} : {})},
    body: body ? JSON.stringify(body) : undefined,
  });
}

export function startSession(response: IssuedSession, expectedRole?: AccountRole) {
  const destination = portalFor(response.user);
  if (response.token_type.toLowerCase() !== 'bearer' || !response.access_token) throw new ApiError('Invalid session response', 502);
  const expiresAt = Date.parse(response.expires_at);
  if (!Number.isFinite(expiresAt) || expiresAt <= Date.now() || (expectedRole && response.user.role !== expectedRole)) {
    throw new ApiError('Invalid session response', 502);
  }
  setSessionToken(response.access_token, expiresAt);
  return destination;
}

export const signIn = (identifier: string, password: string) => accountRequest<IssuedSession>('/login', {body: {identifier, password}});
export const registerCitizen = (body: {username: string; email: string; password: string; display_name?: string; preferred_language: Locale; district_code?: string; subdistrict_code?: string; locality_code?: string}) =>
  accountRequest<IssuedSession>('/register', {body});
export const readAccount = (token: string, signal?: AbortSignal) => accountRequest<{user: Account}>('/me', {token, signal});
export const getSessions = (token: string, signal?: AbortSignal) => accountRequest<{sessions: AccountSession[]}>('/sessions', {token, signal});
export const revokeSession = (token: string, id: string) =>
  accountRequest<{revoked: boolean}>(`/sessions/${encodeURIComponent(id)}`, {token, method: 'DELETE'});
export const changePassword = (token: string, password: string, new_password: string) =>
  accountRequest<{login_required: boolean}>('/password', {token, body: {password, new_password}});
export const issueRecovery = (token: string, password: string) =>
  accountRequest<{recovery_code: string; expires_at: number}>('/recovery-code', {token, body: {password}});
export const recoverPassword = (recovery_code: string, new_password: string) =>
  accountRequest<{login_required: boolean}>('/recover', {body: {recovery_code, new_password}});

export async function signOut(token: string) {
  const response = await portalFetch(API + '/api/auth/logout', {method: 'POST', cache: 'no-store',
    headers: {Authorization: `Bearer ${token}`}, signal: AbortSignal.timeout(15000)});
  if (!response.ok && response.status !== 401) throw new ApiError('Logout failed', response.status);
  forgetSession(token);
}
