"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { DOCUMENT_TYPES, formatDate, labelize, type DocumentOut, type DocumentType } from "@re/shared";

import { FileUpload } from "@/components/FileUpload";
import { Badge, Button, Card, DataTable, Empty, ErrorBox, Input, Select, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";

const TERMINAL = new Set<DocumentOut["status"]>(["indexed", "failed"]);

export function DocumentsPanel({ devId, projectId }: { devId: number; projectId: number }) {
  const [title, setTitle] = useState("");
  const [docType, setDocType] = useState<DocumentType>(DOCUMENT_TYPES[0]!);

  const q = useQuery({
    queryKey: ["documents", devId, projectId],
    queryFn: () => api.developer(devId).documents(projectId),
    refetchInterval: (query) => {
      const rows = query.state.data ?? [];
      return rows.some((d) => !TERMINAL.has(d.status)) ? 4000 : false;
    },
  });

  return (
    <Card className="space-y-4">
      <div className="grid gap-3 md:grid-cols-2">
        <Input label="Title" value={title} onChange={(e) => setTitle(e.target.value)} />
        <Select
          label="Type"
          value={docType}
          onChange={(e) => setDocType(e.target.value as DocumentType)}
          options={DOCUMENT_TYPES.map((t) => ({ value: t, label: labelize(t) }))}
        />
      </div>

      <FileUpload
        label="Document"
        hint="PDF, TXT, MD or CSV — up to 25 MB. Indexed into the project knowledge base."
        accept=".pdf,.txt,.md,.csv"
        maxMB={25}
        buttonText="Upload document"
        onUpload={async (file, onProgress) => {
          const form = new FormData();
          form.append("file", file);
          form.append("title", title || file.name);
          form.append("document_type", docType);
          await api.developer(devId).uploadDocument(projectId, form, onProgress);
          setTitle("");
          await q.refetch();
        }}
      />

      {q.isPending ? (
        <Skeleton className="h-32" />
      ) : q.isError ? (
        <ErrorBox error={q.error} onRetry={() => q.refetch()} />
      ) : (q.data ?? []).length === 0 ? (
        <Empty title="No documents yet." subtitle="Upload brochures, price lists or policies for the AI to cite." />
      ) : (
        <DataTable
          rows={q.data}
          rowKey={(d) => d.id}
          columns={[
            { header: "Title", cell: (d) => <span className="font-medium">{d.title}</span> },
            { header: "Type", cell: (d) => labelize(d.document_type) },
            { header: "Chunks", cell: (d) => d.chunk_count || "—" },
            { header: "Uploaded", cell: (d) => formatDate(d.created_at) },
            {
              header: "Status",
              cell: (d) => (
                <Badge tone={d.status === "indexed" ? "green" : d.status === "failed" ? "red" : "amber"}>
                  {d.status}
                </Badge>
              ),
            },
            {
              header: "",
              cell: (d) => (
                <Button
                  variant="ghost"
                  onClick={async () => {
                    if (!confirm(`Delete "${d.title}"?`)) return;
                    await api.developer(devId).deleteDocument(projectId, d.id);
                    await q.refetch();
                  }}
                >
                  Delete
                </Button>
              ),
            },
          ]}
        />
      )}
    </Card>
  );
}
