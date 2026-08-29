"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { ApiError, describeError, formatErrorReport, type UserOut } from "@re/shared";

import { api, canAdministerDeveloper, developerIdFor, tokenStore } from "./api";

interface Session {
  user: UserOut | null;
  developerId: number | null;
  /** True when the user may manage this tenant's team. UI affordance only. */
  isAdmin: boolean;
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

  const developerId = user ? developerIdFor(user) : null;

  const value = useMemo<Session>(
    () => ({
      user,
      developerId,
      isAdmin: user ? canAdministerDeveloper(user, developerId) : false,
      status,
      signIn: async (email, password) => {
        // Which call failed matters, and only this function can tell: a 401
        // from `login` is a rejected credential, while a 401 from `me` after a
        // *successful* login is a token bug wearing the same status code. The
        // login form cannot distinguish them, so the diagnosis is logged here.
        let step: "login" | "me" = "login";
        try {
          const tokens = await api.auth.login(email, password);
          tokenStore.set(tokens);
          step = "me";
          const u = await api.auth.me();
          setUser(u);
          setStatus("authed");
          router.replace("/dashboard");
        } catch (err) {
          // Goes to the browser console. Never the password, and the email
          // only outside production — a log that leaks credentials is worse
          // than no log.
          console.warn(
            `[auth] ${step} failed · ${formatErrorReport(describeError(err))}` +
              (process.env.NODE_ENV === "production" ? "" : ` · email=${email}`),
          );
          throw err;
        }
      },
      signOut: () => {
        tokenStore.clear();
        setUser(null);
        setStatus("anon");
        router.replace("/login");
      },
    }),
    [user, developerId, status, router],
  );

  return (
    <QueryClientProvider client={qc}>
      <Ctx.Provider value={value}>{children}</Ctx.Provider>
    </QueryClientProvider>
  );
}
