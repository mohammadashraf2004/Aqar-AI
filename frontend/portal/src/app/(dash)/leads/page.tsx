"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { LEAD_STATUSES, formatDate, labelize } from "@re/shared";

import { Badge, DataTable, Empty, ErrorBox, PageHeader, Select, Skeleton } from "@/components/ui";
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
        <Empty title="No leads yet." />
      ) : (
        <DataTable
          rows={q.data}
          rowKey={(l) => l.id}
          onRowClick={(l) => router.push(`/leads/${l.id}`)}
          columns={[
            { header: "Lead", cell: (l) => `#${l.id}` },
            {
              header: "Budget",
              cell: (l) => (l.budget_piastres ? `${(l.budget_piastres / 100).toLocaleString()} EGP` : "—"),
            },
            { header: "Monthly", cell: (l) => (l.monthly_budget_piastres ? `${(l.monthly_budget_piastres / 100).toLocaleString()}` : "—") },
            { header: "Beds", cell: (l) => l.bedrooms ?? "—" },
            { header: "Purpose", cell: (l) => (l.purpose ? labelize(l.purpose) : "—") },
            { header: "Score", cell: (l) => <span className="font-semibold">{l.lead_score}</span> },
            {
              header: "Status",
              cell: (l) => (
                <Badge tone={l.status === "won" ? "green" : l.status === "lost" ? "red" : "neutral"}>
                  {labelize(l.status)}
                </Badge>
              ),
            },
            { header: "Created", cell: (l) => formatDate(l.created_at) },
          ]}
        />
      )}
    </div>
  );
}
