"use client";

import { Building2, CalendarCheck, Users, Warehouse } from "lucide-react";
import { useRouter } from "next/navigation";

import { formatDate, formatEgp, labelize } from "@re/shared";

import {
  Badge,
  Card,
  DataTable,
  Empty,
  ErrorBox,
  PageHeader,
  Skeleton,
  StatCard,
} from "@/components/ui";
import { useAnalytics, useLeads } from "@/lib/queries";
import { useSession } from "@/lib/session";

const STATUS_TONE: Record<string, "green" | "amber" | "neutral" | "brand" | "red"> = {
  new: "brand",
  qualified: "green",
  contacted: "amber",
  viewing_scheduled: "amber",
  negotiating: "amber",
  won: "green",
  lost: "neutral",
};

/** Horizontal share bar — the label carries the value, colour is secondary. */
function StatusBar({ label, value, total }: { label: string; value: number; total: number }) {
  const pct = total > 0 ? Math.round((value / total) * 100) : 0;
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between text-sm">
        <span className="text-ink-600">{labelize(label)}</span>
        <span className="tabular font-semibold text-ink-900">{value}</span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-surface-100">
        <div className="h-full rounded-full bg-brand-600" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const { developerId, user } = useSession();
  const devId = developerId!;
  const router = useRouter();
  const a = useAnalytics(devId);
  const leads = useLeads(devId);

  const name = user?.full_name?.split(" ")[0] ?? "there";

  return (
    <div>
      <PageHeader title={`Good day, ${name}`} subtitle="Portfolio overview" />

      {a.isError ? (
        <ErrorBox error={a.error} onRetry={() => a.refetch()} />
      ) : a.isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Projects" value={a.data.projects} icon={Building2} tone="brand" />
            <StatCard
              label="Units"
              value={a.data.units_total}
              hint={`${a.data.units_available} available`}
              icon={Warehouse}
              tone="blue"
            />
            <StatCard
              label="New leads"
              value={a.data.leads_new}
              hint={`${a.data.leads_total} total`}
              icon={Users}
              tone="ai"
            />
            <StatCard
              label="Viewings"
              value={a.data.viewings_total}
              icon={CalendarCheck}
              tone="amber"
            />
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <Card>
              <p className="text-xs font-semibold uppercase tracking-wide text-ink-500">
                Inventory health
              </p>
              <div className="mt-3 flex items-end gap-3">
                <p className="tabular text-4xl font-bold leading-none text-ink-900">
                  {a.data.inventory_fresh_pct == null ? "—" : `${a.data.inventory_fresh_pct}%`}
                </p>
                {a.data.inventory_stale_units > 0 && (
                  <Badge tone="amber">{a.data.inventory_stale_units} stale</Badge>
                )}
              </div>
              <div className="mt-4 h-2 overflow-hidden rounded-full bg-surface-100">
                <div
                  className="h-full rounded-full bg-brand-600 transition-[width] duration-500 ease-standard"
                  style={{ width: `${a.data.inventory_fresh_pct ?? 0}%` }}
                />
              </div>
              <p className="mt-3 text-xs text-ink-400">
                Units verified in the last {a.data.freshness_window_days} days. Buyers see
                freshness on every listing.
              </p>
            </Card>

            <Card>
              <p className="mb-4 text-xs font-semibold uppercase tracking-wide text-ink-500">
                Units by status
              </p>
              <div className="space-y-3">
                {Object.entries(a.data.units_by_status).map(([k, v]) => (
                  <StatusBar key={k} label={k} value={v} total={a.data.units_total} />
                ))}
              </div>
            </Card>
          </div>
        </>
      )}

      <h2 className="mb-3 mt-9 text-xs font-semibold uppercase tracking-wide text-ink-500">
        Recent leads
      </h2>
      {leads.isPending ? (
        <Skeleton className="h-48" />
      ) : leads.isError ? (
        <ErrorBox error={leads.error} onRetry={() => leads.refetch()} />
      ) : (leads.data ?? []).length === 0 ? (
        <Empty
          icon={Users}
          title="No leads yet"
          subtitle="When a buyer shows serious intent, the AI assistant qualifies them and they appear here."
        />
      ) : (
        <DataTable
          rows={(leads.data ?? []).slice(0, 8)}
          rowKey={(l) => l.id}
          onRowClick={(l) => router.push(`/leads/${l.id}`)}
          columns={[
            {
              header: "Lead",
              cell: (l) => <span className="font-semibold text-ink-900">#{l.id}</span>,
            },
            {
              header: "Budget",
              cell: (l) => <span className="tabular">{formatEgp(l.budget_piastres)}</span>,
            },
            { header: "Bedrooms", cell: (l) => l.bedrooms ?? "—" },
            {
              header: "Score",
              cell: (l) => (
                <span className="tabular font-semibold text-ink-900">{l.lead_score}</span>
              ),
            },
            {
              header: "Status",
              cell: (l) => (
                <Badge tone={STATUS_TONE[l.status] ?? "neutral"}>{labelize(l.status)}</Badge>
              ),
            },
            {
              header: "Created",
              cell: (l) => <span className="text-ink-500">{formatDate(l.created_at)}</span>,
            },
          ]}
        />
      )}
    </div>
  );
}
