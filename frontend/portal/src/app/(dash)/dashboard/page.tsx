"use client";

import { formatDate } from "@re/shared";

import { Card, DataTable, ErrorBox, PageHeader, Skeleton, StatCard } from "@/components/ui";
import { useAnalytics, useLeads } from "@/lib/queries";
import { useSession } from "@/lib/session";

export default function DashboardPage() {
  const { developerId, user } = useSession();
  const devId = developerId!;
  const a = useAnalytics(devId);
  const leads = useLeads(devId);

  return (
    <div>
      <PageHeader
        title={`Good day, ${user?.full_name ?? user?.email ?? ""}`}
        subtitle="Portfolio overview"
      />

      {a.isError ? (
        <ErrorBox error={a.error} onRetry={() => a.refetch()} />
      ) : a.isPending ? (
        <div className="grid grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            <StatCard label="Projects" value={a.data.projects} />
            <StatCard label="Units" value={a.data.units_total} hint={`${a.data.units_available} available`} />
            <StatCard label="New leads" value={a.data.leads_new} hint={`${a.data.leads_total} total`} />
            <StatCard label="Viewings" value={a.data.viewings_total} />
          </div>

          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <Card>
              <p className="text-xs font-semibold uppercase text-ink-400">Inventory health</p>
              <p className="mt-1 text-2xl font-bold text-ink-900">
                {a.data.inventory_fresh_pct == null ? "—" : `${a.data.inventory_fresh_pct}%`}
              </p>
              <p className="mt-1 text-xs text-ink-400">
                verified in the last {a.data.freshness_window_days} days ·{" "}
                {a.data.inventory_stale_units} stale unit(s)
              </p>
            </Card>
            <Card>
              <p className="text-xs font-semibold uppercase text-ink-400">Units by status</p>
              <div className="mt-2 space-y-1 text-sm">
                {Object.entries(a.data.units_by_status).map(([k, v]) => (
                  <div key={k} className="flex justify-between">
                    <span className="capitalize text-ink-500">{k}</span>
                    <span className="font-medium text-ink-800">{v}</span>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </>
      )}

      <h2 className="mb-3 mt-8 text-sm font-semibold text-ink-500">Recent leads</h2>
      {leads.isPending ? (
        <Skeleton className="h-40" />
      ) : leads.isError ? (
        <ErrorBox error={leads.error} />
      ) : (
        <DataTable
          rows={(leads.data ?? []).slice(0, 8)}
          rowKey={(l) => l.id}
          columns={[
            { header: "Lead", cell: (l) => `#${l.id}` },
            {
              header: "Budget",
              cell: (l) => (l.budget_piastres ? `${(l.budget_piastres / 100).toLocaleString()} EGP` : "—"),
            },
            { header: "Bedrooms", cell: (l) => l.bedrooms ?? "—" },
            { header: "Score", cell: (l) => `${l.lead_score}` },
            { header: "Status", cell: (l) => <span className="capitalize">{l.status.replace("_", " ")}</span> },
            { header: "Created", cell: (l) => formatDate(l.created_at) },
          ]}
        />
      )}
    </div>
  );
}
