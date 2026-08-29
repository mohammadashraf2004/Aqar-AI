"use client";

import { createApiClient, endpoints, type TokenPair, type UserOut } from "@re/shared";

const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:5000").replace(/\/+$/, "");
const ACCESS = "re.portal.access";
const REFRESH = "re.portal.refresh";

export const tokenStore = {
  access: () => (typeof window === "undefined" ? null : localStorage.getItem(ACCESS)),
  refresh: () => (typeof window === "undefined" ? null : localStorage.getItem(REFRESH)),
  set: (t: TokenPair) => {
    localStorage.setItem(ACCESS, t.access_token);
    localStorage.setItem(REFRESH, t.refresh_token);
  },
  clear: () => {
    localStorage.removeItem(ACCESS);
    localStorage.removeItem(REFRESH);
  },
};

const client = createApiClient({
  baseUrl: API_URL,
  getAccessToken: () => tokenStore.access(),
  refresh: async () => {
    const rt = tokenStore.refresh();
    if (!rt) return null;
    try {
      const res = await fetch(`${API_URL}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: rt }),
      });
      if (!res.ok) return null;
      const pair = (await res.json()) as TokenPair;
      tokenStore.set(pair);
      return pair;
    } catch {
      return null;
    }
  },
  onSignOut: () => {
    tokenStore.clear();
    if (typeof window !== "undefined") window.location.href = "/login";
  },
});

export const api = endpoints(client);

/** Pick the developer id a user can act for (spec §38, §61). */
export function developerIdFor(user: UserOut): number | null {
  if (user.role === "platform_admin") return user.memberships[0]?.developer_id ?? null;
  const m = user.memberships.find(
    (x) => x.role === "developer_admin" || x.role === "developer_sales",
  );
  return m?.developer_id ?? null;
}

/**
 * Whether this user may administer the given tenant.
 *
 * Used only to decide what the UI offers — the backend re-derives the same
 * answer from the database on every request, so hiding a control here is a
 * courtesy, never the access control itself.
 */
export function canAdministerDeveloper(user: UserOut, developerId: number | null): boolean {
  if (user.role === "platform_admin") return true;
  if (developerId == null) return false;
  return user.memberships.some(
    (m) => m.developer_id === developerId && m.role === "developer_admin",
  );
}
