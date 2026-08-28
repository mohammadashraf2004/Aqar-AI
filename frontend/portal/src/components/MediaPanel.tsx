"use client";

import { useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import { useState } from "react";

import { normalizeError } from "@re/shared";

import { FileUpload } from "@/components/FileUpload";
import { Badge, Button, Card, Empty, Input, Select, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { useProject, useProjectUnits } from "@/lib/queries";

// `three` is heavy — keep it out of the initial chunk.
const Model3DPreview = dynamic(
  () => import("@/components/Model3DPreview").then((m) => m.Model3DPreview),
  { ssr: false, loading: () => <Skeleton className="h-[420px]" /> },
);

export function MediaPanel({ devId, projectId }: { devId: number; projectId: number }) {
  const project = useProject(projectId);
  const units = useProjectUnits(devId, projectId);
  const [unitId, setUnitId] = useState("");
  const unit = (units.data ?? []).find((u) => String(u.id) === unitId);

  const viz = useQuery({
    queryKey: ["unit-detail", unit?.id],
    queryFn: () => api.catalog.unit(unit!.id),
    enabled: !!unit,
  });

  const [floor, setFloor] = useState("");
  const [tour, setTour] = useState("");
  const [linkErr, setLinkErr] = useState<string | null>(null);
  const [linkBusy, setLinkBusy] = useState(false);

  const images = project.data?.image_urls ?? [];
  const imageKeys = project.data?.images ?? [];

  return (
    <div className="space-y-6">
      {/* Project images */}
      <Card className="space-y-3">
        <p className="text-sm font-semibold text-ink-900">Project images</p>
        {images.length > 0 ? (
          <div className="grid grid-cols-3 gap-2 md:grid-cols-5">
            {images.map((src, i) => (
              <div key={src} className="group relative">
                <img src={src} alt="" className="h-24 w-full rounded object-cover" />
                <button
                  onClick={async () => {
                    const key = imageKeys[i];
                    if (!key || !confirm("Remove this image?")) return;
                    await api.developer(devId).removeProjectImage(projectId, key);
                    await project.refetch();
                  }}
                  className="absolute right-1 top-1 hidden rounded bg-black/60 px-1.5 text-xs text-white group-hover:block"
                >
                  ✕
                </button>
              </div>
            ))}
          </div>
        ) : (
          <Empty title="No images yet." />
        )}
        <FileUpload
          label="Add project image"
          hint="JPEG, PNG, WebP or AVIF — up to 8 MB."
          accept="image/*"
          maxMB={8}
          buttonText="Upload image"
          onUpload={async (file, onProgress) => {
            const form = new FormData();
            form.append("file", file);
            await api.developer(devId).addProjectImage(projectId, form, onProgress);
            await project.refetch();
          }}
        />
      </Card>

      {/* Unit 3D + links */}
      <Card className="space-y-4">
        <Select
          label="Unit"
          value={unitId}
          onChange={(e) => {
            setUnitId(e.target.value);
            setFloor("");
            setTour("");
            setLinkErr(null);
          }}
          options={[
            { value: "", label: "Select a unit…" },
            ...(units.data ?? []).map((u) => ({ value: String(u.id), label: u.unit_number })),
          ]}
        />

        {!unit ? (
          <Empty title="Pick a unit to manage its 3D model, floor plan and tour link." />
        ) : viz.isPending ? (
          <Skeleton className="h-40" />
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge tone={viz.data?.visualization?.has_3d ? "green" : "neutral"}>
                {viz.data?.visualization?.has_3d ? "3D model set" : "no 3D model"}
              </Badge>
              {viz.data?.visualization?.model_format && (
                <Badge tone="neutral">{viz.data.visualization.model_format}</Badge>
              )}
              {viz.data?.visualization?.visualization_status && (
                <Badge tone="neutral">{viz.data.visualization.visualization_status}</Badge>
              )}
            </div>

            {viz.data?.visualization?.model_url && (
              <Model3DPreview url={viz.data.visualization.model_url} />
            )}

            <FileUpload
              label="3D model"
              hint="Binary glTF (.glb) or .gltf — up to 80 MB."
              accept=".glb,.gltf"
              maxMB={80}
              buttonText="Upload 3D model"
              onUpload={async (file, onProgress) => {
                const form = new FormData();
                form.append("file", file);
                await api.developer(devId).uploadUnitModel(projectId, unit.id, form, onProgress);
                await viz.refetch();
                await units.refetch();
              }}
            />

            <div className="grid gap-3 md:grid-cols-2">
              <Input
                label="Floor plan URL"
                value={floor}
                placeholder={viz.data?.visualization?.floor_plan_url ?? "https://…"}
                onChange={(e) => setFloor(e.target.value)}
              />
              <Input
                label="Virtual tour URL"
                value={tour}
                placeholder={viz.data?.visualization?.virtual_tour_url ?? "https://…"}
                onChange={(e) => setTour(e.target.value)}
              />
            </div>
            {linkErr && <p className="text-xs text-danger-600">{linkErr}</p>}
            <Button
              loading={linkBusy}
              onClick={async () => {
                setLinkErr(null);
                setLinkBusy(true);
                try {
                  await api.developer(devId).setVisualizationLinks(projectId, unit.id, {
                    floor_plan_url: floor || null,
                    virtual_tour_url: tour || null,
                  });
                  setFloor("");
                  setTour("");
                  await viz.refetch();
                } catch (e) {
                  setLinkErr(normalizeError(e).message);
                } finally {
                  setLinkBusy(false);
                }
              }}
            >
              Save links
            </Button>
          </>
        )}
      </Card>
    </div>
  );
}
