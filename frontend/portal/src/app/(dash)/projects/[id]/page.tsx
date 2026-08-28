"use client";

import { Box, Plus, Warehouse, X } from "lucide-react";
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

import { DocumentsPanel } from "@/components/DocumentsPanel";
import { MediaPanel } from "@/components/MediaPanel";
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

type Tab = "overview" | "documents" | "media";
const TABS: { id: Tab; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "documents", label: "Documents" },
  { id: "media", label: "3D & Media" },
];

export default function ProjectDetail() {
  const devId = useSession().developerId!;
  const projectId = Number(useParams<{ id: string }>().id);
  const project = useProject(projectId);
  const units = useProjectUnits(devId, projectId);
  const create = useCreateUnit(devId, projectId);
  const [tab, setTab] = useState<Tab>("overview");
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
        action={
          tab === "overview" ? (
            <Button icon={open ? X : Plus} onClick={() => setOpen((v) => !v)}>
              {open ? "Cancel" : "Add unit"}
            </Button>
          ) : undefined
        }
      />

      <div
        role="tablist"
        aria-label="Project sections"
        className="mb-6 flex gap-1 border-b border-surface-200"
      >
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => setTab(t.id)}
            className={`cursor-pointer px-4 py-2.5 text-sm transition-colors duration-150 ${
              tab === t.id
                ? "-mb-px border-b-2 border-brand-700 font-semibold text-ink-900"
                : "border-b-2 border-transparent text-ink-500 hover:text-ink-800"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "documents" && <DocumentsPanel devId={devId} projectId={projectId} />}
      {tab === "media" && <MediaPanel devId={devId} projectId={projectId} />}

      {tab === "overview" && (
        <>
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
              {err && <p className="text-xs text-danger-600">{err}</p>}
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
            <Empty
              icon={Warehouse}
              title="No units in this project yet"
              subtitle="Add units one at a time, or bulk-import them from a CSV / Excel sheet."
              action={
                <Button icon={Plus} onClick={() => setOpen(true)}>
                  Add unit
                </Button>
              }
            />
          ) : (
            <DataTable
              rows={units.data}
              rowKey={(u) => u.id}
              columns={[
                {
                  header: "Unit",
                  cell: (u) => <span className="font-semibold text-ink-900">{u.unit_number}</span>,
                },
                { header: "Type", cell: (u) => labelize(u.property_type) },
                { header: "Beds", cell: (u) => u.bedrooms ?? "—" },
                {
                  header: "Price",
                  cell: (u) => <span className="tabular">{formatEgp(u.price_piastres)}</span>,
                },
                {
                  header: "Availability",
                  cell: (u) => (
                    <Badge
                      tone={
                        u.status === "available"
                          ? "green"
                          : u.status === "reserved"
                            ? "amber"
                            : "neutral"
                      }
                    >
                      {labelize(u.status)}
                    </Badge>
                  ),
                },
                {
                  header: "3D",
                  cell: (u) =>
                    u.has_3d ? (
                      <Badge tone="ai" icon={Box}>
                        3D
                      </Badge>
                    ) : (
                      <span className="text-ink-300">—</span>
                    ),
                },
                {
                  header: "Verified",
                  cell: (u) => (
                    <span className="text-ink-500">
                      {relativeDays(u.availability_verified_at)}
                    </span>
                  ),
                },
              ]}
            />
          )}
        </>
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
