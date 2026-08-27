"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Card, PageHeader, Select } from "@/components/ui";
import { useProjects } from "@/lib/queries";
import { useSession } from "@/lib/session";

/** Units live under a project. This page routes the developer to a project's
 *  unit table (spec §41). */
export default function UnitsIndex() {
  const devId = useSession().developerId!;
  const projects = useProjects(devId);
  const router = useRouter();
  const [pid, setPid] = useState("");

  return (
    <div>
      <PageHeader title="Units" subtitle="Pick a project to manage its units." />
      <Card className="max-w-md space-y-3">
        <Select
          label="Project"
          value={pid}
          onChange={(e) => {
            setPid(e.target.value);
            if (e.target.value) router.push(`/projects/${e.target.value}`);
          }}
          options={[
            { value: "", label: "Select a project…" },
            ...(projects.data ?? []).map((p) => ({ value: String(p.id), label: p.name })),
          ]}
        />
        {(projects.data ?? []).length === 0 && !projects.isPending && (
          <p className="text-sm text-ink-400">Create a project first.</p>
        )}
      </Card>
    </div>
  );
}
