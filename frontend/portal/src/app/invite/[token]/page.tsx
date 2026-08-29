"use client";

import { Building2, ShieldAlert } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import { useState } from "react";

import {
  ApiError,
  describeError,
  formatErrorReport,
  normalizeError,
  PASSWORD_MIN_LENGTH,
} from "@re/shared";

import { Badge, Button, Card, Input, Skeleton } from "@/components/ui";
import { api, tokenStore } from "@/lib/api";
import { useSession } from "@/lib/session";

const ROLE_LABEL: Record<string, string> = {
  developer_admin: "Administrator",
  developer_sales: "Sales",
};

/**
 * A 401 on this page is never an expired session, so `normalizeError`'s
 * "Your session expired" copy is always wrong here. Which replacement is right
 * depends on the step that raised it:
 *
 * - `signin` — the invitee typed the wrong password for their existing
 *   account. Same wording as the login form, and for the same reason: the
 *   backend will not say whether the address or the password was wrong.
 * - `accept` — the invitation is addressed to a different account. The
 *   server's own message names the address they need, so it wins.
 */
function message(err: unknown, step: Step): string {
  if (err instanceof ApiError && err.status === 401) {
    return step === "signin" ? "Incorrect password." : err.message;
  }
  return normalizeError(err).message;
}

type Step = "signin" | "accept";

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-surface-50 px-4 py-12">
      <div className="w-full max-w-sm">
        <div className="mb-7 flex items-center gap-2.5">
          <span className="flex h-10 w-10 items-center justify-center rounded-md bg-brand-700">
            <Building2 className="h-5 w-5 text-white" strokeWidth={2} aria-hidden />
          </span>
          <span className="font-bold text-ink-900">Aqar AI</span>
        </div>
        {children}
      </div>
    </div>
  );
}

export default function InvitePage() {
  const token = String(useParams().token ?? "");
  const { user } = useSession();

  const preview = useQuery({
    queryKey: ["invite", token],
    queryFn: () => api.invitations.preview(token),
    retry: false,
  });

  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (preview.isPending) {
    return (
      <Shell>
        <Skeleton className="h-64 rounded-xl" />
      </Shell>
    );
  }

  // Expired, revoked, already used, or never real — all the same answer, by
  // design. Saying which would turn this page into a token oracle.
  if (preview.isError) {
    return (
      <Shell>
        <Card className="text-center">
          <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-warning-50">
            <ShieldAlert className="h-6 w-6 text-warning-600" strokeWidth={1.75} aria-hidden />
          </div>
          <p className="font-semibold text-ink-900">This invitation link isn&apos;t valid</p>
          <p className="mt-1 text-sm text-ink-500">
            It may have expired, been used already, or been withdrawn. Ask whoever invited you to
            send a new one.
          </p>
        </Card>
      </Shell>
    );
  }

  const invite = preview.data;
  const signedInAsInvitee = user?.email === invite.email;
  // Someone who already has an account has to prove it. Holding the link
  // chooses which team they join; it is not a password.
  const needsPassword = !signedInAsInvitee;
  // Caught here rather than as a 422 round-trip. `PASSWORD_MIN_LENGTH` mirrors
  // the server's rule, so the form cannot advertise a bound the backend then
  // rejects.
  const tooShort =
    !invite.account_exists && password.length > 0 && password.length < PASSWORD_MIN_LENGTH;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    let step: Step = "accept";
    try {
      if (invite.account_exists && !signedInAsInvitee) {
        // Sign in first, then accept as them — so the invitee never has to
        // leave this page and come back to a link they may have closed.
        step = "signin";
        tokenStore.set(await api.auth.login(invite.email, password));
        step = "accept";
      }
      const tokens = await api.invitations.accept(
        {
          token,
          ...(invite.account_exists ? {} : { password, full_name: fullName || undefined }),
        },
        invite.account_exists,
      );
      tokenStore.set(tokens);
      // A full navigation, so the session provider re-reads /auth/me and picks
      // up the membership that was just created.
      window.location.href = "/dashboard";
    } catch (err) {
      // Same rules as the login form: never the password, and the address only
      // outside production.
      console.warn(
        `[invite] ${step} failed · ${formatErrorReport(describeError(err))}` +
          (process.env.NODE_ENV === "production" ? "" : ` · email=${invite.email}`),
      );
      setError(message(err, step));
      setBusy(false);
    }
  }

  return (
    <Shell>
      <h1 className="text-2xl font-bold tracking-tight text-ink-900">
        Join {invite.developer_name}
      </h1>
      <p className="mt-1.5 text-sm text-ink-500">
        You&apos;ve been invited as{" "}
        <Badge tone={invite.role === "developer_admin" ? "brand" : "neutral"}>
          {ROLE_LABEL[invite.role] ?? invite.role}
        </Badge>
      </p>

      <Card className="mt-7">
        <form onSubmit={submit} className="space-y-4" noValidate>
          <Input label="Email" value={invite.email} readOnly disabled />

          {!invite.account_exists && (
            <Input
              label="Your name"
              autoComplete="name"
              placeholder="Nour Adel"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
            />
          )}

          {needsPassword && (
            <Input
              label={invite.account_exists ? "Password" : "Choose a password"}
              type="password"
              autoComplete={invite.account_exists ? "current-password" : "new-password"}
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              error={tooShort ? `Use at least ${PASSWORD_MIN_LENGTH} characters.` : undefined}
              hint={
                invite.account_exists
                  ? "You already have an account with this address."
                  : `At least ${PASSWORD_MIN_LENGTH} characters.`
              }
              required
            />
          )}

          {error && (
            <p role="alert" className="text-xs text-danger-600">
              {error}
            </p>
          )}

          <Button type="submit" loading={busy} disabled={tooShort} className="w-full">
            {invite.account_exists ? "Accept invitation" : "Create account and join"}
          </Button>
        </form>
      </Card>

      <p className="mt-6 text-center text-xs text-ink-400">
        Invitation expires {new Date(invite.expires_at).toLocaleDateString()}.
      </p>
    </Shell>
  );
}
