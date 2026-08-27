"use client";

import { useParams } from "next/navigation";
import { useState } from "react";

import {
  FINISHINGS,
  PROPERTY_TYPES,
  UNIT_STATUSES,
  formatDate,
  formatEgp,
  labelize,
  normalizeError,
  relativeDays,
  type UnitCreate,
} from "@re/shared";

import { Badge, Button, Card, DataTable, Empty, ErrorBox, Input, PageHeader, Select, Skeleton } from "@/components/ui";
import { useCreateUnit, useProject, useProjectUnits } from "@/lib/queries";
import { useSession } from "@/lib/session";

const empties: UnitCreate = {
  unit_number: "",
  property_type: "apartment",
  area: 100,
  price: 1_000_000,
  currency: "EGP",
  status: "available",
};

export default function ProjectDetail() {
  const devId = useSession().developerId!;
  const projectId = Number(useParams<{ id: string }>().id);
  const project = useProject(projectId);
  const units = useProjectUnits(devId, projectId);
  const create = useCreateUnit(devId, projectId);
  const [open, setOpen] = useState(false);
  const [f, setF] = useState<UnitCreate>({ ...empties });
  const [err, setErr] = useState<string | null>(null);

  async function submit() {
    setErr(null);
    try {
      await create.mutateAsync(f);
      setOpen(false);
      setF({ ...empties });
    } catch (e) {
      setErr(normalizeError(e).message);
    }
  }

  return (
    <div>
      <PageHeader
        title={project.data?.name ?? "Project"}
        subtitle={project.data ? `${project.data.city ?? ""} · ${project.data.status.replace("_", " ")}` : undefined}
        action={<Button onClick={() => setOpen((v) => !v)}>{open ? "Close" : "Add unit"}</Button>}
      />

      {project.data && (
        <Card className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
          <Field k="Type" v={project.data.project_type ? labelize(project.data.project_type) : "—"} />
          <Field k="Delivery" v={formatDate(project.data.delivery_date)} />
          <Field k="Starting price" v={formatEgp(project.data.starting_price_piastres)} />
          <Field k="Units" v={String(units.data?.length ?? "—")} />
        </Card>
      )}

      {open && (
        <Card className="mb-6 space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Input label="Unit number" value={f.unit_number} onChange={(e) => setF({ ...f, unit_number: e.target.value })} />
            <Select
              label="Type"
              value={f.property_type}
              onChange={(e) => setF({ ...f, property_type: e.target.value as UnitCreate["property_type"] })}
              options={PROPERTY_TYPES.map((t) => ({ value: t, label: labelize(t) }))}
            />
          </div>
          <div className="grid grid-cols-3 gap-3">
            <Input label="Area (m²)" type="number" value={String(f.area)} onChange={(e) => setF({ ...f, area: Number(e.target.value) })} />
            <Input label="Bedrooms" type="number" onChange={(e) => setF({ ...f, bedrooms: Number(e.target.value) || null })} />
            <Input label="Price (EGP)" type="number" value={String(f.price)} onChange={(e) => setF({ ...f, price: Number(e.target.value) })} />
          </div>
          <div className="grid grid-cols-3 gap-3">
            <Select
              label="Finishing"
              onChange={(e) => setF({ ...f, finishing: (e.target.value || null) as UnitCreate["finishing"] })}
              options={[{ value: "", label: "—" }, ...FINISHINGS.map((x) => ({ value: x, label: labelize(x) }))]}
            />
            <Select
              label="Status"
              value={f.status}
              onChange={(e) => setF({ ...f, status: e.target.value as UnitCreate["status"] })}
              options={UNIT_STATUSES.map((x) => ({ value: x, label: labelize(x) }))}
            />
            <Input label="Delivery date" type="date" onChange={(e) => setF({ ...f, delivery_date: e.target.value || null })} />
          </div>
          {err && <p className="text-xs text-danger">{err}</p>}
          <Button loading={create.isPending} onClick={submit}>
            Add unit
          </Button>
        </Card>
      )}

      {units.isPending ? (
        <Skeleton className="h-40" />
      ) : units.isError ? (
        <ErrorBox error={units.error} onRetry={() => units.refetch()} />
      ) : (units.data ?? []).length === 0 ? (
        <Empty title="No units in this project yet." />
      ) : (
        <DataTable
          rows={units.data}
          rowKey={(u) => u.id}
          columns={[
            { header: "Unit", cell: (u) => <span className="font-medium">{u.unit_number}</span> },
            { header: "Type", cell: (u) => labelize(u.property_type) },
            { header: "Beds", cell: (u) => u.bedrooms ?? "—" },
            { header: "Price", cell: (u) => formatEgp(u.price_piastres) },
            {
              header: "Availability",
              cell: (u) => (
                <Badge tone={u.status === "available" ? "green" : u.status === "reserved" ? "amber" : "neutral"}>
                  {u.status}
                </Badge>
              ),
            },
            { header: "3D", cell: (u) => (u.has_3d ? "✓" : "—") },
            { header: "Verified", cell: (u) => relativeDays(u.availability_verified_at) },
          ]}
        />
      )}
    </div>
  );
}

function Field({ k, v }: { k: string; v: string }) {
  return (
    <div>
      <p className="text-xs font-semibold uppercase text-ink-400">{k}</p>
      <p className="mt-0.5 text-sm text-ink-800">{v}</p>
    </div>
  );
}
