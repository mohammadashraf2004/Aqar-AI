"use client";

import { useParams } from "next/navigation";
import { useState } from "react";

import { LEAD_STATUSES, formatDate, formatEgp, labelize } from "@re/shared";

import { Badge, Button, Card, ErrorBox, PageHeader, Select, Skeleton } from "@/components/ui";
import { useLead, useUpdateLead } from "@/lib/queries";
import { useSession } from "@/lib/session";

export default function LeadDetail() {
  const devId = useSession().developerId!;
  const leadId = Number(useParams<{ id: string }>().id);
  const q = useLead(devId, leadId);
  const update = useUpdateLead(devId);
  const [notes, setNotes] = useState("");

  if (q.isPending) return <Skeleton className="h-72" />;
  if (q.isError || !q.data) return <ErrorBox error={q.error} onRetry={() => q.refetch()} />;

  const l = q.data;

  return (
    <div className="max-w-2xl">
      <PageHeader
        title={`Lead #${l.id}`}
        subtitle={`Created ${formatDate(l.created_at)}`}
        action={<Badge tone="green">Score {l.lead_score}/100</Badge>}
      />

      <Card className="space-y-2">
        <Row k="Budget" v={formatEgp(l.budget_piastres)} />
        <Row k="Down payment" v={formatEgp(l.down_payment_piastres)} />
        <Row k="Monthly budget" v={formatEgp(l.monthly_budget_piastres)} />
        <Row k="Bedrooms" v={l.bedrooms != null ? String(l.bedrooms) : "—"} />
        <Row k="Property type" v={l.property_type ? labelize(l.property_type) : "—"} />
        <Row k="Purpose" v={l.purpose ? labelize(l.purpose) : "—"} />
        <Row k="Preferred areas" v={(l.preferred_locations ?? []).join(", ") || "—"} />
        <Row k="Timeline" v={l.buying_timeline ?? "—"} />
        <Row k="Selected units" v={(l.selected_units ?? []).join(", ") || "—"} />
      </Card>

      {l.viewings.length > 0 && (
        <Card className="mt-4">
          <p className="mb-2 text-sm font-semibold text-ink-500">Viewing requests</p>
          {l.viewings.map((v) => (
            <div key={v.id} className="flex justify-between text-sm">
              <span>Unit {v.unit_id ?? "—"}</span>
              <span className="text-ink-400">
                {labelize(v.status)} · {formatDate(v.requested_at)}
              </span>
            </div>
          ))}
        </Card>
      )}

      <Card className="mt-4 space-y-3">
        <p className="text-sm font-semibold text-ink-500">Update</p>
        <Select
          label="Status"
          value={l.status}
          onChange={(e) => update.mutate({ leadId, body: { status: e.target.value as (typeof LEAD_STATUSES)[number] } })}
          options={LEAD_STATUSES.map((s) => ({ value: s, label: labelize(s) }))}
        />
        <textarea
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder={l.notes ?? "Notes for the sales team…"}
          className="w-full rounded-lg border border-surface-200 bg-surface-50 p-3 text-sm"
          rows={3}
        />
        <Button
          loading={update.isPending}
          onClick={() => update.mutate({ leadId, body: { notes } })}
          disabled={!notes}
        >
          Save notes
        </Button>
      </Card>
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex justify-between text-sm">
      <span className="text-ink-400">{k}</span>
      <span className="text-ink-800">{v}</span>
    </div>
  );
}
