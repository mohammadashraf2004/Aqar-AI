"use client";

import { Users } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { LEAD_STATUSES, formatDate, formatEgp, labelize } from "@re/shared";

import { Badge, DataTable, Empty, ErrorBox, PageHeader, Select, Skeleton } from "@/components/ui";

const STATUS_TONE: Record<string, "green" | "amber" | "neutral" | "brand" | "red"> = {
  new: "brand",
  qualified: "green",
  contacted: "amber",
  viewing_scheduled: "amber",
  negotiating: "amber",
  won: "green",
  lost: "neutral",
};

/** Score badge — number first, colour as reinforcement only. */
function Score({ value }: { value: number }) {
  const tone = value >= 70 ? "green" : value >= 40 ? "amber" : "neutral";
  return <Badge tone={tone}>{value}</Badge>;
}
import { useLeads } from "@/lib/queries";
import { useSession } from "@/lib/session";

export default function LeadsPage() {
  const devId = useSession().developerId!;
  const [status, setStatus] = useState("");
  const q = useLeads(devId, status || undefined);
  const router = useRouter();

  return (
    <div>
      <PageHeader
        title="Leads"
        subtitle="Buyers the AI assistant has qualified against your inventory."
        action={
          <div className="w-48">
            <Select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              options={[
                { value: "", label: "All statuses" },
                ...LEAD_STATUSES.map((s) => ({ value: s, label: labelize(s) })),
              ]}
            />
          </div>
        }
      />

      {q.isPending ? (
        <Skeleton className="h-56" />
      ) : q.isError ? (
        <ErrorBox error={q.error} onRetry={() => q.refetch()} />
      ) : (q.data ?? []).length === 0 ? (
        <Empty
          icon={Users}
          title={status ? `No ${labelize(status).toLowerCase()} leads` : "No leads yet"}
          subtitle={
            status
              ? "Try a different status filter."
              : "When a buyer shows serious intent in chat or voice, they're qualified and appear here."
          }
        />
      ) : (
        <DataTable
          rows={q.data}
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
            {
              header: "Monthly",
              cell: (l) => (
                <span className="tabular">{formatEgp(l.monthly_budget_piastres)}</span>
              ),
            },
            { header: "Beds", cell: (l) => l.bedrooms ?? "—" },
            { header: "Purpose", cell: (l) => (l.purpose ? labelize(l.purpose) : "—") },
            { header: "Score", cell: (l) => <Score value={l.lead_score} /> },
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
