"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Button } from "@/components/ui";
import { useSession } from "@/lib/session";

const NAV = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/projects", label: "Projects" },
  { href: "/units", label: "Units" },
  { href: "/inventory", label: "Inventory Import" },
  { href: "/leads", label: "Leads" },
];

export default function DashLayout({ children }: { children: ReactNode }) {
  const { status, user, developerId, signOut } = useSession();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (status === "anon") router.replace("/login");
  }, [status, router]);

  if (status !== "authed") {
    return <div className="p-10 text-sm text-ink-400">Loading…</div>;
  }

  if (developerId == null) {
    return (
      <div className="p-10">
        <p className="text-sm text-ink-500">
          Your account isn&apos;t linked to a developer yet. Ask a platform admin to add you.
        </p>
        <Button variant="ghost" className="mt-4" onClick={signOut}>
          Sign out
        </Button>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen">
      <aside className="w-56 shrink-0 border-r border-surface-200 bg-white p-4">
        <div className="px-2 text-sm font-bold text-ink-900">AI Real Estate</div>
        <nav className="mt-6 space-y-1">
          {NAV.map((n) => {
            const active = pathname.startsWith(n.href);
            return (
              <Link
                key={n.href}
                href={n.href}
                className={`block rounded-lg px-3 py-2 text-sm ${
                  active ? "bg-brand-50 font-semibold text-brand-700" : "text-ink-500 hover:bg-surface-50"
                }`}
              >
                {n.label}
              </Link>
            );
          })}
        </nav>
        <div className="absolute bottom-4 w-48">
          <p className="truncate px-3 text-xs text-ink-400">{user?.email}</p>
          <Button variant="ghost" className="mt-2 w-full justify-center" onClick={signOut}>
            Sign out
          </Button>
        </div>
      </aside>
      <main className="flex-1 p-8">{children}</main>
    </div>
  );
}
