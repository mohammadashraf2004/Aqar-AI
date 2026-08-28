import { create } from "zustand";

import type { TokenPair, UserOut } from "@re/shared";

import { secureStorage } from "./secure-storage";

const ACCESS = "re.access";
const REFRESH = "re.refresh";

interface AuthState {
  status: "loading" | "authed" | "anon";
  accessToken: string | null;
  refreshToken: string | null;
  user: UserOut | null;
  hydrate: () => Promise<void>;
  setSession: (tokens: TokenPair) => Promise<void>;
  setUser: (user: UserOut | null) => void;
  signOut: () => Promise<void>;
}

export const useAuth = create<AuthState>((set) => ({
  status: "loading",
  accessToken: null,
  refreshToken: null,
  user: null,

  hydrate: async () => {
    try {
      const [access, refresh] = await Promise.all([
        secureStorage.getItem(ACCESS),
        secureStorage.getItem(REFRESH),
      ]);
      set({
        accessToken: access,
        refreshToken: refresh,
        status: access ? "authed" : "anon",
      });
    } catch {
      set({ status: "anon" });
    }
  },

  setSession: async (tokens) => {
    await Promise.all([
      secureStorage.setItem(ACCESS, tokens.access_token),
      secureStorage.setItem(REFRESH, tokens.refresh_token),
    ]);
    set({
      accessToken: tokens.access_token,
      refreshToken: tokens.refresh_token,
      status: "authed",
    });
  },

  setUser: (user) => set({ user }),

  signOut: async () => {
    await Promise.all([secureStorage.removeItem(ACCESS), secureStorage.removeItem(REFRESH)]);
    set({ accessToken: null, refreshToken: null, user: null, status: "anon" });
  },
}));

export const authSnapshot = () => useAuth.getState();
