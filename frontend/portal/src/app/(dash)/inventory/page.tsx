"use client";

import { useRef, useState } from "react";

import { normalizeError, type ImportReport } from "@re/shared";

import { Badge, Button, Card, PageHeader, Select } from "@/components/ui";
import { api } from "@/lib/api";
import { useProjects } from "@/lib/queries";
import { useSession } from "@/lib/session";

export default function InventoryImportPage() {
  const devId = useSession().developerId!;
  const projects = useProjects(devId);
  const fileRef = useRef<HTMLInputElement>(null);
  const [projectId, setProjectId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<ImportReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function run(dryRun: boolean) {
    if (!file || !projectId) return;
    setBusy(true);
    setErr(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const r = await api.developer(devId).importInventory(Number(projectId), form, dryRun);
      setReport(r);
    } catch (e) {
      setErr(normalizeError(e).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-3xl">
      <PageHeader title="Import Inventory" subtitle="Upload a CSV / Excel sheet, preview, then confirm." />

      <Card className="space-y-4">
        <Select
          label="Project"
          value={projectId}
          onChange={(e) => {
            setProjectId(e.target.value);
            setReport(null);
          }}
          options={[
            { value: "", label: "Select a project…" },
            ...(projects.data ?? []).map((p) => ({ value: String(p.id), label: p.name })),
          ]}
        />

        <div>
          <span className="mb-1 block text-xs font-semibold uppercase text-ink-400">Sheet (.csv / .xlsx)</span>
          <input
            ref={fileRef}
            type="file"
            accept=".csv,.xlsx,.xls"
            onChange={(e) => {
              setFile(e.target.files?.[0] ?? null);
              setReport(null);
            }}
            className="text-sm"
          />
          <p className="mt-1 text-xs text-ink-400">
            Recognised columns: unit number, type, area, bedrooms, price, status, finishing, delivery. Arabic
            headers are supported.
          </p>
        </div>

        {err && <p className="text-xs text-danger-600">{err}</p>}

        <div className="flex gap-2">
          <Button variant="secondary" loading={busy} disabled={!file || !projectId} onClick={() => run(true)}>
            Preview
          </Button>
          <Button
            loading={busy}
            disabled={!report || report.invalid > 0 || report.committed}
            onClick={() => run(false)}
          >
            Confirm import
          </Button>
        </div>
      </Card>

      {report && (
        <Card className="mt-6">
          <div className="mb-4 flex flex-wrap gap-3 text-sm">
            <Badge tone="green">Imported {report.imported}</Badge>
            <Badge tone="neutral">Updated {report.updated}</Badge>
            <Badge tone="amber">Duplicates {report.duplicated}</Badge>
            <Badge tone="red">Invalid {report.invalid}</Badge>
            <Badge tone="neutral">Skipped {report.skipped}</Badge>
            {report.committed && <Badge tone="green">Committed ✓</Badge>}
          </div>
          {report.unmapped_columns.length > 0 && (
            <p className="mb-3 text-xs text-ink-400">
              Ignored columns: {report.unmapped_columns.join(", ")}
            </p>
          )}
          <div className="max-h-80 overflow-y-auto rounded-lg border border-surface-200">
            <table className="w-full text-xs">
              <thead className="bg-surface-50 text-left uppercase text-ink-400">
                <tr>
                  <th className="px-3 py-2">Row</th>
                  <th className="px-3 py-2">Unit</th>
                  <th className="px-3 py-2">Action</th>
                  <th className="px-3 py-2">Errors</th>
                </tr>
              </thead>
              <tbody>
                {report.rows.map((r) => (
                  <tr key={r.row_number} className="border-t border-surface-100">
                    <td className="px-3 py-1.5">{r.row_number}</td>
                    <td className="px-3 py-1.5">{r.unit_number ?? "—"}</td>
                    <td className="px-3 py-1.5">
                      <span
                        className={
                          r.action === "invalid" || r.action === "duplicated"
                            ? "text-danger-600"
                            : r.action === "updated"
                              ? "text-amber-700"
                              : "text-brand-700"
                        }
                      >
                        {r.action}
                      </span>
                    </td>
                    <td className="px-3 py-1.5 text-ink-400">{r.errors.join("; ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
