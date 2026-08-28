"use client";

import {
  Building2,
  FileSpreadsheet,
  LayoutDashboard,
  LogOut,
  type LucideIcon,
  ShieldAlert,
  Users,
  Warehouse,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Button, Card } from "@/components/ui";
import { useSession } from "@/lib/session";

const NAV: { href: string; label: string; icon: LucideIcon }[] = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/projects", label: "Projects", icon: Building2 },
  { href: "/units", label: "Units", icon: Warehouse },
  { href: "/inventory", label: "Inventory Import", icon: FileSpreadsheet },
  { href: "/leads", label: "Leads", icon: Users },
];

export default function DashLayout({ children }: { children: ReactNode }) {
  const { status, user, developerId, signOut } = useSession();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (status === "anon") router.replace("/login");
  }, [status, router]);

  if (status !== "authed") {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-sm text-ink-400">Loading…</p>
      </div>
    );
  }

  if (developerId == null) {
    return (
      <div className="flex min-h-screen items-center justify-center px-4">
        <Card className="max-w-md text-center">
          <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-warning-50">
            <ShieldAlert className="h-6 w-6 text-warning-600" strokeWidth={1.75} aria-hidden />
          </div>
          <p className="font-semibold text-ink-900">Account not linked</p>
          <p className="mt-1 text-sm text-ink-500">
            Your account isn&apos;t linked to a developer yet. Ask a platform admin to add you to a
            developer organisation.
          </p>
          <Button variant="ghost" icon={LogOut} className="mt-5" onClick={signOut}>
            Sign out
          </Button>
        </Card>
      </div>
    );
  }

  const initial = (user?.full_name ?? user?.email ?? "?").charAt(0).toUpperCase();

  return (
    <div className="flex min-h-screen bg-surface-50">
      {/* Sidebar */}
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col border-r border-surface-200 bg-white">
        <div className="flex items-center gap-2.5 px-5 py-5">
          <span className="flex h-9 w-9 items-center justify-center rounded-sm bg-brand-700">
            <Building2 className="h-5 w-5 text-white" strokeWidth={2} aria-hidden />
          </span>
          <div className="leading-tight">
            <p className="text-sm font-bold text-ink-900">Aqar AI</p>
            <p className="text-[11px] text-ink-400">Developer Portal</p>
          </div>
        </div>

        <nav className="flex-1 space-y-0.5 px-3" aria-label="Main">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={`flex items-center gap-2.5 rounded-sm px-3 py-2.5 text-sm transition-colors duration-150 ${
                  active
                    ? "bg-brand-50 font-semibold text-brand-800"
                    : "text-ink-600 hover:bg-surface-50 hover:text-ink-900"
                }`}
              >
                <Icon
                  className="h-[18px] w-[18px] shrink-0"
                  strokeWidth={2}
                  aria-hidden
                />
                {label}
              </Link>
            );
          })}
        </nav>

        {/* Account */}
        <div className="border-t border-surface-200 p-3">
          <div className="flex items-center gap-2.5 px-2 py-2">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-ink-900 text-xs font-bold text-white">
              {initial}
            </span>
            <p className="min-w-0 flex-1 truncate text-xs text-ink-500" title={user?.email}>
              {user?.email}
            </p>
          </div>
          <Button
            variant="ghost"
            size="sm"
            icon={LogOut}
            className="mt-1 w-full justify-center"
            onClick={signOut}
          >
            Sign out
          </Button>
        </div>
      </aside>

      <main className="min-w-0 flex-1 px-8 py-8">
        <div className="mx-auto max-w-6xl">{children}</div>
      </main>
    </div>
  );
}
