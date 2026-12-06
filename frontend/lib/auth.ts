export const SESSION_KEY = "nivaran_access_token";

const EXPIRY_KEY = "nivaran_access_token_expiry";

export function getSessionToken(): string {
  if (typeof window === "undefined") return "";
  const expiry = Number(window.sessionStorage.getItem(EXPIRY_KEY));
  if (expiry && expiry <= Date.now()) {
    clearSession();
    return "";
  }
  return window.sessionStorage.getItem(SESSION_KEY) || "";
}

export function setSessionToken(token: string, expiresAt?: number): void {
  if (typeof window === "undefined") return;
  if (expiresAt === undefined) window.sessionStorage.removeItem(EXPIRY_KEY);
  else window.sessionStorage.setItem(EXPIRY_KEY, String(expiresAt));
  window.sessionStorage.setItem(SESSION_KEY, token);
}

export function clearSession(): void {
  if (typeof window === "undefined") return;
  window.sessionStorage.removeItem(SESSION_KEY);
  window.sessionStorage.removeItem(EXPIRY_KEY);
}
