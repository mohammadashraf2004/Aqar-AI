import { createApiClient, endpoints, type TokenPair } from "@re/shared";

import { authSnapshot, useAuth } from "./auth-store";
import { env } from "./env";

const client = createApiClient({
  baseUrl: env.apiUrl,
  getAccessToken: () => authSnapshot().accessToken,
  refresh: async () => {
    const { refreshToken, setSession } = authSnapshot();
    if (!refreshToken) return null;
    try {
      const res = await fetch(`${env.apiUrl}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!res.ok) return null;
      const pair = (await res.json()) as TokenPair;
      await setSession(pair);
      return pair;
    } catch {
      return null;
    }
  },
  onSignOut: () => {
    void useAuth.getState().signOut();
  },
});

export const api = endpoints(client);
export { client };
