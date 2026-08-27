import * as SecureStore from "expo-secure-store";
import { create } from "zustand";

import type { TokenPair, UserOut } from "@re/shared";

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
    const [access, refresh] = await Promise.all([
      SecureStore.getItemAsync(ACCESS),
      SecureStore.getItemAsync(REFRESH),
    ]);
    set({
      accessToken: access,
      refreshToken: refresh,
      status: access ? "authed" : "anon",
    });
  },

  setSession: async (tokens) => {
    await Promise.all([
      SecureStore.setItemAsync(ACCESS, tokens.access_token),
      SecureStore.setItemAsync(REFRESH, tokens.refresh_token),
    ]);
    set({
      accessToken: tokens.access_token,
      refreshToken: tokens.refresh_token,
      status: "authed",
    });
  },

  setUser: (user) => set({ user }),

  signOut: async () => {
    await Promise.all([SecureStore.deleteItemAsync(ACCESS), SecureStore.deleteItemAsync(REFRESH)]);
    set({ accessToken: null, refreshToken: null, user: null, status: "anon" });
  },
}));

export const authSnapshot = () => useAuth.getState();
