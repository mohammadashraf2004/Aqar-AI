"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { ApiError, type UserOut } from "@re/shared";

import { api, developerIdFor, tokenStore } from "./api";

interface Session {
  user: UserOut | null;
  developerId: number | null;
  status: "loading" | "authed" | "anon";
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => void;
}

const Ctx = createContext<Session | null>(null);

export function useSession(): Session {
  const s = useContext(Ctx);
  if (!s) throw new Error("useSession outside provider");
  return s;
}

function makeClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        retry: (n, e) => !(e instanceof ApiError && e.status < 500) && n < 2,
        refetchOnWindowFocus: false,
      },
    },
  });
}

export function Providers({ children }: { children: ReactNode }) {
  const [qc] = useState(makeClient);
  const router = useRouter();
  const [user, setUser] = useState<UserOut | null>(null);
  const [status, setStatus] = useState<Session["status"]>("loading");

  useEffect(() => {
    if (!tokenStore.access()) {
      setStatus("anon");
      return;
    }
    api.auth
      .me()
      .then((u) => {
        setUser(u);
        setStatus("authed");
      })
      .catch(() => {
        tokenStore.clear();
        setStatus("anon");
      });
  }, []);

  const value = useMemo<Session>(
    () => ({
      user,
      developerId: user ? developerIdFor(user) : null,
      status,
      signIn: async (email, password) => {
        const tokens = await api.auth.login(email, password);
        tokenStore.set(tokens);
        const u = await api.auth.me();
        setUser(u);
        setStatus("authed");
        router.replace("/dashboard");
      },
      signOut: () => {
        tokenStore.clear();
        setUser(null);
        setStatus("anon");
        router.replace("/login");
      },
    }),
    [user, status, router],
  );

  return (
    <QueryClientProvider client={qc}>
      <Ctx.Provider value={value}>{children}</Ctx.Provider>
    </QueryClientProvider>
  );
}
