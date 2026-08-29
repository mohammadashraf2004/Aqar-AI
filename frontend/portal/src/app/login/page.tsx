"use client";

import { Building2 } from "lucide-react";
import { useState } from "react";

import { ApiError, normalizeError, type FieldErrors } from "@re/shared";

import { Button, Card, Input } from "@/components/ui";
import { useSession } from "@/lib/session";

export default function LoginPage() {
  const { signIn } = useSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // The 422 message is "Please check the highlighted fields" — a lie unless the
  // per-field messages actually reach the fields. Without this the server's
  // real reason ("The part after the @-sign is a special-use or reserved
  // name") was parsed, thrown away, and there was nothing to act on.
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setFieldErrors({});
    try {
      await signIn(email, password);
    } catch (err) {
      const { message, fieldErrors: fields } = normalizeError(err);
      setFieldErrors(fields);
      // A 401 here is a rejected credential, not a stale session — the generic
      // copy ("Your session expired. Please sign in again.") is nonsense on the
      // page you sign in from. The backend answers identically for an unknown
      // address and a wrong password, on purpose: saying which would turn this
      // form into an account-enumeration oracle. So does this message.
      setError(
        err instanceof ApiError && err.isAuth ? "Incorrect email or password." : message,
      );
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      {/* Brand panel — hidden on small screens where it would just cost height.
          Same `brandDeep` ramp as the sidebar and the mobile home masthead, so
          signing in and opening the app land you on one surface. The violet
          glow is the only other hue: it means AI here exactly as it does in the
          app's Assistant tab. */}
      <div className="relative hidden overflow-hidden bg-brand-deep p-12 lg:flex lg:flex-col lg:justify-between">
        <div
          aria-hidden
          className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-brand-400/25 blur-3xl"
        />
        <div
          aria-hidden
          className="absolute -bottom-32 -left-20 h-96 w-96 rounded-full bg-ai-600/20 blur-3xl"
        />

        <div className="relative flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-md bg-white/12 ring-1 ring-inset ring-white/15">
            <Building2 className="h-5 w-5 text-white" strokeWidth={2} aria-hidden />
          </span>
          <span className="font-bold text-white">Aqar AI</span>
        </div>

        <div className="relative max-w-md">
          <h2 className="text-3xl font-bold leading-tight tracking-tight text-white">
            Your inventory, in front of buyers who are ready.
          </h2>
          <p className="mt-4 text-sm leading-relaxed text-brand-100">
            Upload projects, units, documents and 3D models. Our AI assistant matches them to real
            buyer requirements and sends you qualified leads.
          </p>
        </div>

        <p className="relative text-xs text-brand-200">Egyptian real estate · AI powered</p>
      </div>

      {/* Form */}
      <div className="flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden">
            <span className="mb-3 flex h-10 w-10 items-center justify-center rounded-sm bg-brand-700">
              <Building2 className="h-5 w-5 text-white" strokeWidth={2} aria-hidden />
            </span>
          </div>

          <h1 className="text-2xl font-bold tracking-tight text-ink-900">Developer Portal</h1>
          <p className="mt-1.5 text-sm text-ink-500">
            Sign in to manage your inventory and leads.
          </p>

          <Card className="mt-7">
            <form onSubmit={submit} className="space-y-4" noValidate>
              <Input
                label="Email"
                type="email"
                autoComplete="email"
                placeholder="you@developer.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                error={fieldErrors.email}
                required
              />
              <Input
                label="Password"
                type="password"
                autoComplete="current-password"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                error={fieldErrors.password}
                required
              />
              {error && (
                <p role="alert" className="text-xs text-danger-600">
                  {error}
                </p>
              )}
              <Button type="submit" loading={busy} className="w-full">
                Sign in
              </Button>
            </form>
          </Card>

          <p className="mt-6 text-center text-xs text-ink-400">
            Need access? Ask your platform administrator.
          </p>
        </div>
      </div>
    </div>
  );
}
