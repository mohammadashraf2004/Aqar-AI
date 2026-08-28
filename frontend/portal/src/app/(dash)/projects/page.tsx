"use client";

import { Building2, Plus, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import {
  EGYPT_LOCATIONS,
  PROPERTY_TYPES,
  formatEgp,
  labelize,
  normalizeError,
  type ProjectCreate,
} from "@re/shared";

import { Badge, Button, Card, DataTable, Empty, ErrorBox, Input, PageHeader, Select, Skeleton } from "@/components/ui";
import { useCreateProject, useProjects } from "@/lib/queries";
import { useSession } from "@/lib/session";

export default function ProjectsPage() {
  const devId = useSession().developerId!;
  const q = useProjects(devId);
  const create = useCreateProject(devId);
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState<ProjectCreate>({
    name: "",
    city: "New Cairo",
    project_type: "apartment",
    status: "under_construction",
    amenities: [],
  });
  const [err, setErr] = useState<string | null>(null);

  async function submit() {
    setErr(null);
    try {
      await create.mutateAsync(form);
      setOpen(false);
      setForm({ ...form, name: "" });
    } catch (e) {
      setErr(normalizeError(e).message);
    }
  }

  return (
    <div>
      <PageHeader
        title="Projects"
        subtitle="Every unit, document and 3D model lives inside a project."
        action={
          <Button icon={open ? X : Plus} onClick={() => setOpen((v) => !v)}>
            {open ? "Cancel" : "New project"}
          </Button>
        }
      />

      {open && (
        <Card className="mb-6 space-y-4">
          <p className="text-sm font-semibold text-ink-900">New project</p>
          <Input
            label="Name"
            placeholder="e.g. Taj City"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
          <div className="grid grid-cols-2 gap-3">
            <Select
              label="City"
              value={form.city ?? ""}
              onChange={(e) => setForm({ ...form, city: e.target.value })}
              options={EGYPT_LOCATIONS.map((c) => ({ value: c, label: c }))}
            />
            <Input label="Area" value={form.area ?? ""} onChange={(e) => setForm({ ...form, area: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Select
              label="Type"
              value={form.project_type ?? "apartment"}
              onChange={(e) => setForm({ ...form, project_type: e.target.value as ProjectCreate["project_type"] })}
              options={PROPERTY_TYPES.map((t) => ({ value: t, label: labelize(t) }))}
            />
            <Input
              label="Delivery date"
              type="date"
              value={form.delivery_date ?? ""}
              onChange={(e) => setForm({ ...form, delivery_date: e.target.value || null })}
            />
          </div>
          {err && <p className="text-xs text-danger-600">{err}</p>}
          <Button loading={create.isPending} onClick={submit}>
            Create
          </Button>
        </Card>
      )}

      {q.isPending ? (
        <Skeleton className="h-40" />
      ) : q.isError ? (
        <ErrorBox error={q.error} onRetry={() => q.refetch()} />
      ) : (q.data ?? []).length === 0 ? (
        <Empty
          icon={Building2}
          title="No projects yet"
          subtitle="Create your first project, then add units, documents and 3D models to it."
          action={
            <Button icon={Plus} onClick={() => setOpen(true)}>
              New project
            </Button>
          }
        />
      ) : (
        <DataTable
          rows={q.data}
          rowKey={(p) => p.id}
          onRowClick={(p) => router.push(`/projects/${p.id}`)}
          columns={[
            {
              header: "Name",
              cell: (p) => <span className="font-semibold text-ink-900">{p.name}</span>,
            },
            { header: "City", cell: (p) => p.city ?? "—" },
            {
              header: "Status",
              cell: (p) => (
                <Badge
                  tone={
                    p.status === "delivered"
                      ? "green"
                      : p.status === "under_construction" || p.status === "partially_delivered"
                        ? "amber"
                        : "neutral"
                  }
                >
                  {labelize(p.status)}
                </Badge>
              ),
            },
            {
              header: "Starting price",
              cell: (p) => (
                <span className="tabular">{formatEgp(p.starting_price_piastres)}</span>
              ),
            },
          ]}
        />
      )}
    </div>
  );
}
