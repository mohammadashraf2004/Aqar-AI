> **Status (2026-08-27): all four items implemented and verified.**
> `npm run typecheck`, `npm run lint`, `npm test` (shared 27 / portal 6 / mobile 13)
> all green; 158 backend tests pass. What's left is *runtime* verification on a
> real device/browser, `playwright install` + a seeded login for the E2E smoke,
> and the native voice audio module — see `frontend/PROGRESS.md` "Remaining".
> This file stays as the build/paste reference.

# Finish runbook — the 4 remaining frontend pieces

Exact, ordered steps with paste-ready code. Do them in this order; run the
verify block after each. All commands run from `frontend/` unless noted.
Node PATH for this repo: `export PATH="/c/Users/Win11/miniconda3/envs/fe-tools:$PATH"`.

Global verify (must stay green after every step):

```bash
cd frontend
npm run typecheck      # tsc --noEmit in shared + mobile + portal
npm run lint           # eslint, --max-warnings 0
```

Runtime verification (device / browser) is not possible in the dev container —
each item ends with the manual steps to run once you have Expo/Next running.

---

# ITEM 1 — `Unit3DViewer` (mobile) + `Model3DPreview` (portal)

## 1.1 Install

```bash
cd frontend/mobile
npx expo install expo-gl expo-three expo-file-system expo-web-browser
npm i three three-stdlib
npm i -D @types/three

cd ../portal
npm i three @react-three/fiber @react-three/drei
npm i -D @types/three
```

## 1.2 New file — `frontend/mobile/src/components/Unit3DViewer.tsx`

```tsx
import { GLView } from "expo-gl";
import { Renderer } from "expo-three";
import * as FileSystem from "expo-file-system";
import { useRef, useState } from "react";
import { View } from "react-native";
import { Gesture, GestureDetector } from "react-native-gesture-handler";
import * as THREE from "three";
import { GLTFLoader } from "three-stdlib";

import { EmptyState } from "./states";
import { Muted, Skeleton } from "./ui";

type Status = "loading" | "ready" | "error";

/** Renders a GLB/GLTF from `url` (= UnitDetailOut.visualization.model_url). */
export function Unit3DViewer({ url }: { url: string }) {
  const [status, setStatus] = useState<Status>("loading");
  const cam = useRef<THREE.PerspectiveCamera | null>(null);
  const target = useRef(new THREE.Vector3());
  const sph = useRef({ radius: 4, theta: Math.PI / 4, phi: Math.PI / 3 });
  const start = useRef({ theta: 0, phi: 0, radius: 4 });

  function apply() {
    const c = cam.current;
    if (!c) return;
    const s = sph.current;
    s.phi = Math.max(0.15, Math.min(Math.PI - 0.15, s.phi));
    s.radius = Math.max(0.5, Math.min(40, s.radius));
    c.position.set(
      target.current.x + s.radius * Math.sin(s.phi) * Math.sin(s.theta),
      target.current.y + s.radius * Math.cos(s.phi),
      target.current.z + s.radius * Math.sin(s.phi) * Math.cos(s.theta),
    );
    c.lookAt(target.current);
  }

  const orbit = Gesture.Pan()
    .onStart(() => {
      start.current.theta = sph.current.theta;
      start.current.phi = sph.current.phi;
    })
    .onUpdate((e) => {
      sph.current.theta = start.current.theta - e.translationX * 0.01;
      sph.current.phi = start.current.phi - e.translationY * 0.01;
      apply();
    });

  const pinch = Gesture.Pinch()
    .onStart(() => { start.current.radius = sph.current.radius; })
    .onUpdate((e) => { sph.current.radius = start.current.radius / e.scale; apply(); });

  async function onContextCreate(gl: WebGLRenderingContext) {
    try {
      const renderer = new Renderer({ gl });
      renderer.setSize(gl.drawingBufferWidth, gl.drawingBufferHeight);
      renderer.setClearColor(0x0b0f19, 1);

      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(
        50, gl.drawingBufferWidth / gl.drawingBufferHeight, 0.01, 1000,
      );
      cam.current = camera;
      scene.add(new THREE.AmbientLight(0xffffff, 0.9));
      const dir = new THREE.DirectionalLight(0xffffff, 1.1);
      dir.position.set(5, 10, 7);
      scene.add(dir);

      const name = url.split("/").pop() || "model.glb";
      const local = `${FileSystem.cacheDirectory}3d-${hash(url)}-${name}`;
      const info = await FileSystem.getInfoAsync(local);
      if (!info.exists) await FileSystem.downloadAsync(url, local);

      const gltf = await new GLTFLoader().loadAsync(local);
      const model = gltf.scene;
      const box = new THREE.Box3().setFromObject(model);
      const size = box.getSize(new THREE.Vector3());
      const center = box.getCenter(new THREE.Vector3());
      model.position.sub(center);
      target.current.set(0, 0, 0);
      const maxDim = Math.max(size.x, size.y, size.z) || 1;
      sph.current.radius = (maxDim / (2 * Math.tan((Math.PI * 50) / 360))) * 1.6;
      scene.add(model);
      apply();
      setStatus("ready");

      const loop = () => {
        requestAnimationFrame(loop);
        renderer.render(scene, camera);
        gl.endFrameEXP();
      };
      loop();
    } catch {
      setStatus("error");
    }
  }

  if (status === "error") {
    return <EmptyState title="Couldn't load the 3D model" subtitle="Try again later." />;
  }
  return (
    <View className="flex-1">
      <GestureDetector gesture={Gesture.Simultaneous(orbit, pinch)}>
        <GLView style={{ flex: 1 }} onContextCreate={onContextCreate} />
      </GestureDetector>
      {status === "loading" && (
        <View className="absolute inset-0 items-center justify-center">
          <Skeleton className="h-full w-full" />
          <Muted className="absolute text-xs">Loading 3D…</Muted>
        </View>
      )}
    </View>
  );
}

function hash(s: string) {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (Math.imul(31, h) + s.charCodeAt(i)) | 0;
  return (h >>> 0).toString(36);
}
```

If TS strict rejects `three-stdlib`'s loader typings, use
`import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";`.
If `EmptyState`/`Skeleton`/`Muted` prop names differ, check
`src/components/states.tsx` and `src/components/ui.tsx` and adjust.

## 1.3 Edit — `frontend/mobile/app/property/[id].tsx`

Add imports:

```tsx
import { Modal } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import * as WebBrowser from "expo-web-browser";
import { Unit3DViewer } from "../../src/components/Unit3DViewer";
```

Add state next to the other `useState`s:

```tsx
const [show3d, setShow3d] = useState(false);
```

Replace the placeholder handler on the Explore-3D button:

```tsx
// BEFORE
onPress={() => { /* opens Unit3DViewer (phase 9) */ }}
// AFTER
onPress={() => setShow3d(true)}
```

Give the floor-plan / virtual-tour buttons handlers:

```tsx
onPress={() => WebBrowser.openBrowserAsync(viz!.floor_plan_url!)}
// and
onPress={() => WebBrowser.openBrowserAsync(viz!.virtual_tour_url!)}
```

Add the modal at the end of the returned JSX (inside the root View/fragment):

```tsx
<Modal visible={show3d} animationType="slide" onRequestClose={() => setShow3d(false)}>
  <SafeAreaView style={{ flex: 1, backgroundColor: "#0b0f19" }}>
    {show3d && viz?.model_url ? <Unit3DViewer url={viz.model_url} /> : null}
    <Button label="Close" variant="ghost" onPress={() => setShow3d(false)} />
  </SafeAreaView>
</Modal>
```

The `show3d &&` guard keeps `Unit3DViewer` from mounting until the tap
(spec §19/§34 — never in a list).

## 1.4 New file — `frontend/portal/src/components/Model3DPreview.tsx`

```tsx
"use client";

import { OrbitControls, Stage, Bounds, useGLTF } from "@react-three/drei";
import { Canvas } from "@react-three/fiber";
import { Suspense } from "react";

function Model({ url }: { url: string }) {
  const { scene } = useGLTF(url);
  return <primitive object={scene} />;
}

export function Model3DPreview({ url }: { url: string }) {
  return (
    <div className="h-[420px] w-full overflow-hidden rounded-xl border border-surface-200 bg-[#0b0f19]">
      <Canvas camera={{ position: [3, 2, 4], fov: 45 }}>
        <Suspense fallback={null}>
          <Stage environment="city" intensity={0.5} adjustCamera>
            <Bounds fit clip observe>
              <Model url={url} />
            </Bounds>
          </Stage>
        </Suspense>
        <OrbitControls makeDefault />
      </Canvas>
    </div>
  );
}
```

## 1.5 Verify item 1

```bash
cd frontend && npm run typecheck && npm run lint
```

Device / Expo Go: upload a `.glb` (item 2), open that unit → tap **Explore 3D**
→ model renders; one-finger drag orbits, pinch zooms. Kill Wi-Fi mid-open →
"Couldn't load the 3D model". Scroll Explore → confirm (temporary `console.log`
in `Unit3DViewer`) it never mounts there.

---

# ITEM 2 — Portal upload UIs (documents · images · 3D)

## 2.1 Add a progress-capable upload method to `@re/shared`

### Edit `frontend/shared/src/client.ts`

In `interface ApiClient`, after `upload<T>(...)`:

```ts
  uploadProgress<T>(
    path: string,
    form: FormData,
    opts?: RequestOptions & { onProgress?: (pct: number) => void },
  ): Promise<T>;
```

Inside `createApiClient`, just before `return {`:

```ts
  async function uploadProgress<T>(
    path: string,
    form: FormData,
    opts: RequestOptions & { onProgress?: (pct: number) => void } = {},
  ): Promise<T> {
    const url = `${base}${path.startsWith("/") ? path : `/${path}`}${buildQuery(opts.query)}`;
    const token = opts.anonymous ? null : await options.getAccessToken();
    return new Promise<T>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", url);
      if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable && opts.onProgress) {
          opts.onProgress(Math.round((e.loaded / e.total) * 100));
        }
      };
      xhr.onload = () => {
        const data = xhr.responseText ? JSON.parse(xhr.responseText) : null;
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve((xhr.status === 204 ? undefined : data) as T);
        } else {
          const { message, fieldErrors } = parseFastApiDetail(data);
          reject(new ApiError(xhr.status, message, fieldErrors, data));
        }
      };
      xhr.onerror = () => reject(new ApiError(0, "Network error"));
      xhr.send(form);
    });
  }
```

Add `uploadProgress,` to the returned object.

### Edit `frontend/shared/src/endpoints.ts`

Give the 4 upload helpers an optional `onProgress`, and add 2 image-delete
helpers, inside `developer(devId)`:

```ts
      uploadDocument: (pid: number, form: FormData, onProgress?: (p: number) => void) =>
        api.uploadProgress<DocumentOut>(
          `${P}/developer/${devId}/projects/${pid}/documents`, form, { onProgress }),

      uploadUnitModel: (pid: number, uid: number, form: FormData, onProgress?: (p: number) => void) =>
        api.uploadProgress<VisualizationOut>(
          `${P}/developer/${devId}/projects/${pid}/units/${uid}/visualization/model`, form, { onProgress }),

      addProjectImage: (pid: number, form: FormData, onProgress?: (p: number) => void) =>
        api.uploadProgress<string[]>(
          `${P}/developer/${devId}/projects/${pid}/images`, form, { onProgress }),

      addUnitImage: (pid: number, uid: number, form: FormData, onProgress?: (p: number) => void) =>
        api.uploadProgress<string[]>(
          `${P}/developer/${devId}/projects/${pid}/units/${uid}/images`, form, { onProgress }),

      removeProjectImage: (pid: number, key: string) =>
        api.del<string[]>(`${P}/developer/${devId}/projects/${pid}/images`, { query: { key } }),
      removeUnitImage: (pid: number, uid: number, key: string) =>
        api.del<string[]>(`${P}/developer/${devId}/projects/${pid}/units/${uid}/images`, { query: { key } }),
```

Confirm the delete route shape: `grep -n "images" src/api/routes/developer.py`.

Verify: `cd frontend/shared && npx tsc --noEmit`.

## 2.2 New file — `frontend/portal/src/components/FileUpload.tsx`

```tsx
"use client";

import { useRef, useState } from "react";

import { normalizeError } from "@re/shared";

import { Button } from "@/components/ui";

type Phase = "idle" | "uploading" | "processing" | "done" | "error";

export function FileUpload({
  accept, maxMB, label, buttonText = "Upload", onUpload,
}: {
  accept: string;
  maxMB: number;
  label: string;
  buttonText?: string;
  onUpload: (file: File, onProgress: (pct: number) => void) => Promise<void>;
}) {
  const ref = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [pct, setPct] = useState(0);
  const [err, setErr] = useState<string | null>(null);

  const exts = accept.split(",").map((a) => a.trim().toLowerCase());
  function validate(f: File): string | null {
    if (f.size > maxMB * 1024 * 1024) return `File is larger than ${maxMB} MB.`;
    const okExt = exts.some((a) => a.startsWith(".") && f.name.toLowerCase().endsWith(a));
    const okMime = exts.some((a) => a.includes("/") &&
      (a.endsWith("/*") ? f.type.startsWith(a.slice(0, -1)) : f.type === a));
    if (exts.length && !okExt && !okMime) return "That file type isn't allowed.";
    return null;
  }

  async function go() {
    if (!file) return;
    const v = validate(file);
    if (v) { setErr(v); setPhase("error"); return; }
    setErr(null); setPct(0); setPhase("uploading");
    try {
      await onUpload(file, (p) => { setPct(p); if (p >= 100) setPhase("processing"); });
      setPhase("done");
      setFile(null);
      if (ref.current) ref.current.value = "";
    } catch (e) {
      setErr(normalizeError(e).message);
      setPhase("error");
    }
  }

  return (
    <div className="rounded-lg border border-dashed border-surface-300 p-4">
      <p className="mb-2 text-xs font-semibold uppercase text-ink-400">{label}</p>
      <input
        ref={ref}
        type="file"
        accept={accept}
        className="text-sm"
        onChange={(e) => {
          const f = e.target.files?.[0] ?? null;
          setFile(f);
          setPhase("idle");
          setErr(f ? validate(f) : null);
        }}
      />
      {file && (
        <p className="mt-2 text-xs text-ink-500">
          {file.name} · {(file.size / 1024 / 1024).toFixed(1)} MB
        </p>
      )}
      {phase === "uploading" && (
        <div className="mt-2 h-1.5 w-full overflow-hidden rounded bg-surface-200">
          <div className="h-full bg-brand-600 transition-all" style={{ width: `${pct}%` }} />
        </div>
      )}
      {phase === "processing" && <p className="mt-2 text-xs text-ink-500">Processing…</p>}
      {phase === "done" && <p className="mt-2 text-xs text-brand-700">Uploaded ✓</p>}
      {err && <p className="mt-2 text-xs text-danger">{err}</p>}
      <div className="mt-3">
        <Button onClick={go}
          loading={phase === "uploading" || phase === "processing"}
          disabled={!file || !!err}>
          {phase === "error" ? "Retry" : buttonText}
        </Button>
      </div>
    </div>
  );
}
```

## 2.3 New file — `frontend/portal/src/components/DocumentsPanel.tsx`

```tsx
"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { DOCUMENT_TYPES, formatDate, labelize, type DocumentOut } from "@re/shared";

import { FileUpload } from "@/components/FileUpload";
import { Badge, Button, Card, DataTable, Empty, ErrorBox, Input, Select, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";

const TERMINAL = new Set(["indexed", "failed"]);

export function DocumentsPanel({ devId, projectId }: { devId: number; projectId: number }) {
  const [title, setTitle] = useState("");
  const [docType, setDocType] = useState<string>(DOCUMENT_TYPES[0]);

  const q = useQuery({
    queryKey: ["documents", devId, projectId],
    queryFn: () => api.developer(devId).documents(projectId),
    refetchInterval: (query) => {
      const rows = (query.state.data ?? []) as DocumentOut[];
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
          onChange={(e) => setDocType(e.target.value)}
          options={DOCUMENT_TYPES.map((t) => ({ value: t, label: labelize(t) }))}
        />
      </div>
      <FileUpload
        label="Document (.pdf / .txt / .md / .csv, ≤ 25 MB)"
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
        <Empty title="No documents yet." />
      ) : (
        <DataTable
          rows={q.data}
          rowKey={(d) => d.id}
          columns={[
            { header: "Title", cell: (d) => <span className="font-medium">{d.title}</span> },
            { header: "Type", cell: (d) => labelize(d.document_type) },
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
                <Button variant="ghost" onClick={async () => {
                  if (!confirm(`Delete "${d.title}"?`)) return;
                  await api.developer(devId).deleteDocument(projectId, d.id);
                  await q.refetch();
                }}>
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
```

Match `d.title / d.document_type / d.created_at / d.status` to the real
`DocumentOut` in `frontend/shared/src/api-types.ts`.

## 2.4 New file — `frontend/portal/src/components/MediaPanel.tsx`

```tsx
"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { normalizeError, type UnitOut } from "@re/shared";

import { FileUpload } from "@/components/FileUpload";
import { Model3DPreview } from "@/components/Model3DPreview";
import { Button, Card, Empty, Input, Select, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { useProject, useProjectUnits } from "@/lib/queries";

export function MediaPanel({ devId, projectId }: { devId: number; projectId: number }) {
  const project = useProject(projectId);
  const units = useProjectUnits(devId, projectId);
  const [unitId, setUnitId] = useState("");
  const unit = (units.data ?? []).find((u) => String(u.id) === unitId) as UnitOut | undefined;

  const viz = useQuery({
    queryKey: ["unit", unit?.id],
    queryFn: () => api.catalog.unit(unit!.id),
    enabled: !!unit,
  });

  const [floor, setFloor] = useState("");
  const [tour, setTour] = useState("");
  const [linkErr, setLinkErr] = useState<string | null>(null);

  return (
    <div className="space-y-6">
      <Card className="space-y-3">
        <p className="text-sm font-semibold">Project images</p>
        {project.data?.image_urls?.length ? (
          <div className="grid grid-cols-3 gap-2 md:grid-cols-5">
            {project.data.image_urls.map((src, i) => (
              // eslint-disable-next-line @next/next/no-img-element
              <img key={i} src={src} alt="" className="h-24 w-full rounded object-cover" />
            ))}
          </div>
        ) : (
          <Empty title="No images yet." />
        )}
        <FileUpload
          label="Add image (jpeg/png/webp/avif, ≤ 8 MB)"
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

      <Card className="space-y-4">
        <Select
          label="Unit"
          value={unitId}
          onChange={(e) => { setUnitId(e.target.value); setFloor(""); setTour(""); }}
          options={[
            { value: "", label: "Select a unit…" },
            ...(units.data ?? []).map((u) => ({ value: String(u.id), label: u.unit_number })),
          ]}
        />

        {!unit ? (
          <Empty title="Pick a unit to manage its 3D model and links." />
        ) : viz.isPending ? (
          <Skeleton className="h-40" />
        ) : (
          <>
            {viz.data?.visualization?.model_url && (
              <Model3DPreview url={viz.data.visualization.model_url} />
            )}
            <FileUpload
              label="3D model (.glb / .gltf, ≤ 80 MB)"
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
              <Input label="Floor plan URL" value={floor}
                placeholder={viz.data?.visualization?.floor_plan_url ?? ""}
                onChange={(e) => setFloor(e.target.value)} />
              <Input label="Virtual tour URL" value={tour}
                placeholder={viz.data?.visualization?.virtual_tour_url ?? ""}
                onChange={(e) => setTour(e.target.value)} />
            </div>
            {linkErr && <p className="text-xs text-danger">{linkErr}</p>}
            <Button onClick={async () => {
              setLinkErr(null);
              try {
                await api.developer(devId).setVisualizationLinks(projectId, unit.id, {
                  floor_plan_url: floor || null,
                  virtual_tour_url: tour || null,
                });
                await viz.refetch();
              } catch (e) {
                setLinkErr(normalizeError(e).message);
              }
            }}>
              Save links
            </Button>
          </>
        )}
      </Card>
    </div>
  );
}
```

Match `project.data.image_urls`, `viz.data.visualization.*` to the real
`ProjectOut` / `UnitDetailOut` shapes. If eslint has no
`@next/next/no-img-element` rule (the portal dropped `eslint-config-next`), drop
the disable comment.

## 2.5 Add tabs to `frontend/portal/src/app/(dash)/projects/[id]/page.tsx`

Add imports:

```tsx
import { DocumentsPanel } from "@/components/DocumentsPanel";
import { MediaPanel } from "@/components/MediaPanel";
```

Add state after the existing `useState`s:

```tsx
const [tab, setTab] = useState<"overview" | "documents" | "media">("overview");
```

Right under `<PageHeader … />`:

```tsx
<div className="mb-6 flex gap-2 border-b border-surface-200">
  {(["overview", "documents", "media"] as const).map((t) => (
    <button key={t} onClick={() => setTab(t)}
      className={`px-3 py-2 text-sm capitalize ${
        tab === t ? "border-b-2 border-brand-600 font-semibold text-ink-900" : "text-ink-400"
      }`}>
      {t === "media" ? "3D & Media" : t}
    </button>
  ))}
</div>
```

Wrap the existing project-info `Card` + add-unit form + units `DataTable` block
in `{tab === "overview" && ( … )}`, then after it:

```tsx
{tab === "documents" && <DocumentsPanel devId={devId} projectId={projectId} />}
{tab === "media" && <MediaPanel devId={devId} projectId={projectId} />}
```

## 2.6 Verify item 2

```bash
cd frontend && npm run typecheck && npm run lint
cd portal && npm run dev     # http://localhost:3001, backend must be running
```

- Documents tab: upload a small PDF → progress bar → row `pending` →
  auto-refetch flips it to `indexed`; delete it. Then in the mobile chat ask a
  question answerable from that PDF → grounded, cited answer (RAG path, backend
  owned).
- 3D & Media: pick a unit, upload a `.glb` → preview renders, the unit row's
  "3D" column shows `✓`, and mobile `search_units(has_3d=true)` returns it. Save
  a floor-plan URL → reload → it persists.
- Try a 90 MB file / a `.exe` → blocked client-side before any request; a
  server `413`/`422` also shows in red.

---

# ITEM 3 — Gemini Live audio pipeline (`mobile/app/voice.tsx`)

Works on **Expo web** today. Native needs a custom dev client + a Web-Audio
module (`react-native-audio-api`); the code below is written against the Web
Audio API so the same files run in both once that module is added.

## 3.1 Install

```bash
cd frontend/mobile
npm i @google/genai
# for native later: npm i react-native-audio-api  (then prebuild + EAS dev build)
```

If `atob`/`btoa` are missing on native, add to the top of `app/_layout.tsx`:

```ts
import { decode as atob, encode as btoa } from "base-64";
globalThis.atob ||= atob;
globalThis.btoa ||= btoa;
```

(`npm i base-64 && npm i -D @types/base-64`.)

## 3.2 New file — `frontend/mobile/src/lib/live-config.ts`

Backend returns a Python-SDK-shaped `config` (snake_case) whose tool
`parameters` are JSON-Schema and must NOT be key-renamed. Build the JS config
explicitly:

```ts
import type { VoiceTokenResponse } from "@re/shared";

type Dict = Record<string, unknown>;

export function buildLiveConfig(tok: VoiceTokenResponse) {
  const c = (tok.config ?? {}) as Dict;
  const speech = c.speech_config as Dict | undefined;
  const prebuilt =
    ((speech?.voice_config as Dict)?.prebuilt_voice_config as Dict)?.voice_name;
  const rawTools = (c.tools ?? []) as Dict[];

  return {
    responseModalities: ["AUDIO"],
    systemInstruction: c.system_instruction as string | undefined,
    speechConfig: {
      voiceConfig: { prebuiltVoiceConfig: { voiceName: (prebuilt as string) ?? tok.voice } },
    },
    tools: rawTools.map((t) => ({
      functionDeclarations: (t.function_declarations ?? t.functionDeclarations) as unknown[],
    })),
    inputAudioTranscription: {},
    outputAudioTranscription: {},
    sessionResumption: {} as { handle?: string },
    realtimeInputConfig: { automaticActivityDetection: {} },
  };
}
```

Long-term cleaner: emit camelCase from `src/voice/gemini_live.py`
`live_session_config()` and delete this mapper.

## 3.3 New file — `frontend/mobile/src/lib/audio.ts`

```ts
export function b64ToBytes(b64: string): Uint8Array {
  const bin = globalThis.atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
export function bytesToB64(bytes: Uint8Array): string {
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return globalThis.btoa(bin);
}

/** Captures PCM16 mono at `sampleRate`; calls `onFrame` with base64 chunks. */
export class MicCapture {
  private ctx?: AudioContext;
  private stream?: MediaStream;
  private node?: ScriptProcessorNode;
  constructor(private sampleRate: number, private onFrame: (b64: string) => void) {}

  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
    });
    this.ctx = new AudioContext({ sampleRate: this.sampleRate });
    const src = this.ctx.createMediaStreamSource(this.stream);
    this.node = this.ctx.createScriptProcessor(4096, 1, 1);
    this.node.onaudioprocess = (e) => {
      const f32 = e.inputBuffer.getChannelData(0);
      const i16 = new Int16Array(f32.length);
      for (let i = 0; i < f32.length; i++) {
        const s = Math.max(-1, Math.min(1, f32[i]));
        i16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
      }
      this.onFrame(bytesToB64(new Uint8Array(i16.buffer)));
    };
    src.connect(this.node);
    this.node.connect(this.ctx.destination);
  }
  stop() {
    this.node?.disconnect();
    this.stream?.getTracks().forEach((t) => t.stop());
    void this.ctx?.close();
  }
}

/** Gapless playback of PCM16 chunks at `sampleRate`. */
export class PcmPlayer {
  private ctx = new AudioContext({ sampleRate: this.sampleRate });
  private cursor = 0;
  private sources: AudioBufferSourceNode[] = [];
  constructor(private sampleRate: number) {}

  enqueue(b64: string) {
    const bytes = b64ToBytes(b64);
    const i16 = new Int16Array(bytes.buffer, bytes.byteOffset, Math.floor(bytes.byteLength / 2));
    const buf = this.ctx.createBuffer(1, i16.length, this.sampleRate);
    const ch = buf.getChannelData(0);
    for (let i = 0; i < i16.length; i++) ch[i] = i16[i] / 0x8000;
    const src = this.ctx.createBufferSource();
    src.buffer = buf;
    src.connect(this.ctx.destination);
    const startAt = Math.max(this.ctx.currentTime, this.cursor);
    src.start(startAt);
    this.cursor = startAt + buf.duration;
    this.sources.push(src);
    src.onended = () => { this.sources = this.sources.filter((s) => s !== src); };
  }
  flush() {
    this.sources.forEach((s) => { try { s.stop(); } catch { /* stopped */ } });
    this.sources = [];
    this.cursor = this.ctx.currentTime;
  }
  close() { this.flush(); void this.ctx.close(); }
}
```

## 3.4 New file — `frontend/mobile/src/lib/voice-session.ts`

```ts
import { GoogleGenAI } from "@google/genai";

import { api } from "./api";
import { MicCapture, PcmPlayer } from "./audio";
import { buildLiveConfig } from "./live-config";

export type VoiceState =
  | "idle" | "connecting" | "listening" | "thinking" | "speaking" | "error" | "reconnecting";

export interface VoiceCallbacks {
  onState: (s: VoiceState) => void;
  onUserText: (t: string) => void;
  onAssistantText: (t: string) => void;
  onToolResult: (name: string, result: unknown) => void;
  onError: (message: string) => void;
}

export function createVoiceSession(sessionId: string, language: "ar" | "en", cb: VoiceCallbacks) {
  type Session = Awaited<ReturnType<GoogleGenAI["live"]["connect"]>>;
  let session: Session | null = null;
  let mic: MicCapture | null = null;
  let player: PcmPlayer | null = null;
  let resumeHandle: string | null = null;
  let stopped = false;
  let failures = 0;

  async function connect() {
    cb.onState("connecting");
    const { enabled } = await api.voice.config();
    if (!enabled) { cb.onError("Voice isn't enabled on the server."); cb.onState("error"); return; }

    const tok = await api.voice.token(sessionId, language);
    const ai = new GoogleGenAI({ apiKey: tok.token, httpOptions: { apiVersion: "v1alpha" } });

    const config = buildLiveConfig(tok);
    if (resumeHandle) config.sessionResumption = { handle: resumeHandle };
    player = new PcmPlayer(tok.output_sample_rate);

    session = await ai.live.connect({
      model: tok.model,
      config: config as never,
      callbacks: {
        onopen: async () => {
          failures = 0;
          cb.onState("listening");
          mic = new MicCapture(tok.input_sample_rate, (b64) => {
            session?.sendRealtimeInput({
              audio: { data: b64, mimeType: `audio/pcm;rate=${tok.input_sample_rate}` },
            });
          });
          await mic.start();
        },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        onmessage: (msg: any) => {
          const sc = msg.serverContent;
          if (sc?.inputTranscription?.text) cb.onUserText(sc.inputTranscription.text);
          if (sc?.outputTranscription?.text) cb.onAssistantText(sc.outputTranscription.text);
          if (msg.data) { cb.onState("speaking"); player?.enqueue(msg.data); }
          if (sc?.interrupted) { player?.flush(); cb.onState("listening"); }
          if (sc?.turnComplete) cb.onState("listening");
          if (msg.toolCall?.functionCalls?.length) {
            cb.onState("thinking");
            void handleToolCalls(msg.toolCall.functionCalls);
          }
          const nh = msg.sessionResumptionUpdate?.newHandle;
          if (nh) { resumeHandle = nh; void api.voice.resumption(sessionId, nh); }
        },
        onerror: () => { void retry(); },
        onclose: () => { if (!stopped) void retry(); },
      },
    });
  }

  async function handleToolCalls(
    calls: { id?: string; name: string; args: Record<string, unknown> }[],
  ) {
    const functionResponses = [];
    for (const fc of calls) {
      try {
        const r = await api.voice.toolCall(sessionId, fc.name, fc.args ?? {});
        cb.onToolResult(fc.name, r.result);
        functionResponses.push({ id: fc.id, name: fc.name, response: { result: r.result } });
      } catch (e) {
        functionResponses.push({ id: fc.id, name: fc.name, response: { error: String(e) } });
      }
    }
    session?.sendToolResponse({ functionResponses: functionResponses as never });
  }

  async function retry() {
    if (stopped) return;
    failures += 1;
    teardownIO();
    if (failures > 3) { cb.onError("Lost the voice connection."); cb.onState("error"); return; }
    cb.onState("reconnecting");
    try { await connect(); } catch { setTimeout(() => void retry(), 1500); }
  }

  function teardownIO() {
    mic?.stop(); mic = null;
    player?.close(); player = null;
    try { session?.close(); } catch { /* noop */ }
    session = null;
  }

  return {
    async start() {
      stopped = false;
      try { await connect(); }
      catch (e) { cb.onError(String(e)); cb.onState("error"); }
    },
    interrupt() { player?.flush(); cb.onState("listening"); },
    stop() { stopped = true; teardownIO(); cb.onState("idle"); },
  };
}
```

Field names match `@google/genai` ≥ 0.14. If you pin older, check
`LiveServerMessage` in `node_modules/@google/genai` and adjust.

## 3.5 Rewrite `frontend/mobile/app/voice.tsx`

```tsx
import { router } from "expo-router";
import { useEffect, useMemo, useRef, useState } from "react";
import { Pressable, ScrollView, View } from "react-native";

import { PropertyCard, toCardData, type CardData } from "../src/components/property";
import { Button, Heading, Muted, Screen, Text } from "../src/components/ui";
import { api } from "../src/lib/api";
import { useAuth } from "../src/lib/auth-store";
import { useConversation } from "../src/lib/session";
import { createVoiceSession, type VoiceState } from "../src/lib/voice-session";

type Line = { role: "user" | "assistant"; text: string };

export default function VoiceScreen() {
  const authed = useAuth((s) => s.status === "authed");
  const sessionId = useConversation((s) => s.conversationId);
  const [state, setState] = useState<VoiceState>("idle");
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [lines, setLines] = useState<Line[]>([]);
  const [results, setResults] = useState<CardData[]>([]);
  const sessionRef = useRef<ReturnType<typeof createVoiceSession> | null>(null);

  useEffect(() => {
    api.voice.config().then((c) => setEnabled(c.enabled)).catch(() => setEnabled(false));
    return () => sessionRef.current?.stop();
  }, []);

  const label = useMemo<Record<VoiceState, string>>(() => ({
    idle: "Tap to start",
    connecting: "Connecting…",
    listening: "Listening…",
    thinking: "Thinking…",
    speaking: "Speaking…",
    error: "Something went wrong",
    reconnecting: "Connection lost. Reconnecting…",
  }), []);

  function push(role: "user" | "assistant", text: string) {
    setLines((xs) => {
      const last = xs[xs.length - 1];
      if (last && last.role === role) return [...xs.slice(0, -1), { role, text: last.text + text }];
      return [...xs, { role, text }];
    });
  }

  async function startSession() {
    if (!authed) { router.push("/(auth)/sign-in"); return; }
    sessionRef.current = createVoiceSession(sessionId, "ar", {
      onState: setState,
      onUserText: (t) => push("user", t),
      onAssistantText: (t) => push("assistant", t),
      onToolResult: (name, result) => {
        if (name !== "search_units" && name !== "recommend_units") return;
        const r = result as { units?: unknown[]; recommendations?: unknown[] };
        const items = (r.units ?? r.recommendations ?? []) as Parameters<typeof toCardData>[0][];
        setResults(items.map(toCardData));
      },
      onError: () => setState("error"),
    });
    await sessionRef.current.start();
  }

  function onOrbPress() {
    if (state === "idle" || state === "error") void startSession();
    else if (state === "speaking") sessionRef.current?.interrupt();
  }

  return (
    <Screen scroll={false}>
      <View className="items-center gap-4 py-6">
        <Pressable onPress={onOrbPress}
          className={`h-36 w-36 items-center justify-center rounded-full ${
            state === "listening" ? "bg-ai-500"
            : state === "speaking" ? "bg-brand-600"
            : state === "error" ? "bg-danger"
            : "bg-ink-900"
          }`}
          accessibilityRole="button" accessibilityLabel="Voice assistant">
          <Text className="text-5xl">🎙</Text>
        </Pressable>
        <Heading>AI Assistant</Heading>
        <Muted>{label[state]}</Muted>
        {enabled === false && (
          <Muted className="px-8 text-center text-xs">
            Voice isn&apos;t configured on the server yet — text chat is available.
          </Muted>
        )}
        {state === "speaking" && <Muted className="text-xs">Tap to interrupt</Muted>}
      </View>

      <ScrollView className="flex-1 px-1">
        {lines.map((l, i) => (
          <View key={i} className={`my-1 max-w-[85%] rounded-2xl px-3 py-2 ${
            l.role === "user" ? "self-end bg-ink-900" : "self-start bg-surface-100"
          }`}>
            <Text className={l.role === "user" ? "text-white" : "text-ink-900"}>{l.text}</Text>
          </View>
        ))}
        {results.map((d) => (
          <View key={d.unitId} className="my-2"><PropertyCard data={d} /></View>
        ))}
      </ScrollView>

      <Button label="Close" variant="ghost"
        onPress={() => { sessionRef.current?.stop(); router.back(); }} />
    </Screen>
  );
}
```

Adjust the `onToolResult` extraction once you `console.log(result)` and see the
exact shape `POST /voice/tool-call` returns for `search_units`.

## 3.6 Verify item 3

```bash
cd frontend && npm run typecheck && npm run lint
cd mobile && npx expo start --web    # Chrome; allow the mic prompt
```

Needs a real `GEMINI_API_KEY` in `src/.env` + backend running. Then:

1. Voice screen → tap orb → "Listening…".
2. *"عايز شقة في التجمع الخامس"* → voice reply + transcript.
3. *"تلات أوض وأقل من عشرة مليون"* → `search_units` tool-call → property cards
   render under the transcript while it speaks.
4. Talk over it → playback stops immediately (barge-in).
5. Kill the backend ~3 s → "Reconnecting…" → recovers via the resumption handle.
6. If `VOICE_STORE_TRANSCRIPTS=true`, the `conversations` row gets the lines.

Native: `npm i react-native-audio-api`; in `audio.ts` source `AudioContext` from
`Platform.OS === "web" ? globalThis.AudioContext : require("react-native-audio-api").AudioContext`;
`npx expo prebuild`; `eas build -p android --profile development`; install the
dev client; re-run 1–6 on device.

---

# ITEM 4 — Tests + performance + security

## 4.1 `@re/shared` — Vitest

```bash
cd frontend/shared
npm i -D vitest
```

`package.json` → `"test": "vitest run"`. `vitest.config.ts`:

```ts
import { defineConfig } from "vitest/config";
export default defineConfig({ test: { environment: "node" } });
```

`src/__tests__/format.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { formatEgp, matchPercent, relativeDays } from "../format";

describe("formatEgp", () => {
  it("piastres -> grouped EGP", () => expect(formatEgp(820_000_000)).toBe("8,200,000 EGP"));
  it("null -> dash", () => expect(formatEgp(null as never)).toBe("—"));
  it("compact", () => expect(formatEgp(820_000_000, { compact: true })).toMatch(/8\.?2?M/i));
});
it("matchPercent clamps", () => {
  expect(matchPercent(0.834)).toBe("83%");
  expect(matchPercent(2)).toBe("100%");
});
it("relativeDays today", () => expect(relativeDays(new Date().toISOString())).toMatch(/today|0/i));
```

`src/__tests__/errors.test.ts`:

```ts
import { expect, it } from "vitest";
import { ApiError, normalizeError, parseFastApiDetail } from "../errors";

it("detail[] -> fieldErrors", () => {
  const { fieldErrors } = parseFastApiDetail({
    detail: [{ loc: ["body", "email"], msg: "invalid", type: "value_error" }],
  });
  expect(fieldErrors.email).toBe("invalid");
});
it("normalizeError keeps a message", () => {
  expect(normalizeError(new ApiError(404, "nope")).message).toBeTruthy();
});
```

`src/__tests__/client.test.ts`:

```ts
import { beforeEach, expect, it, vi } from "vitest";
import { createApiClient } from "../client";

const fetchMock = vi.fn();
vi.stubGlobal("fetch", fetchMock);
const res = (status: number, body?: unknown) => Promise.resolve({
  status, ok: status >= 200 && status < 300,
  text: () => Promise.resolve(body === undefined ? "" : JSON.stringify(body)),
} as Response);

beforeEach(() => fetchMock.mockReset());

it("attaches bearer", async () => {
  fetchMock.mockReturnValueOnce(res(200, { ok: 1 }));
  await createApiClient({ baseUrl: "http://x", getAccessToken: () => "tok" }).get("/api/v1/t");
  expect((fetchMock.mock.calls[0][1] as RequestInit).headers).toMatchObject({
    Authorization: "Bearer tok",
  });
});
it("refresh once on 401 then retry", async () => {
  fetchMock.mockReturnValueOnce(res(401, { detail: "x" })).mockReturnValueOnce(res(200, { ok: 1 }));
  const refresh = vi.fn().mockResolvedValue({ access_token: "n", refresh_token: "r" });
  await createApiClient({ baseUrl: "http://x", getAccessToken: () => "old", refresh }).get("/api/v1/t");
  expect(refresh).toHaveBeenCalledOnce();
  expect(fetchMock).toHaveBeenCalledTimes(2);
});
it("non-2xx -> ApiError", async () => {
  fetchMock.mockReturnValueOnce(res(422, { detail: [{ loc: ["body", "x"], msg: "bad" }] }));
  await expect(
    createApiClient({ baseUrl: "http://x", getAccessToken: () => null }).post("/api/v1/t", {}),
  ).rejects.toMatchObject({ status: 422 });
});
```

`src/__tests__/endpoints.test.ts`:

```ts
import { expect, it } from "vitest";
import { endpoints } from "../endpoints";

function spy() {
  const calls: [string, string][] = [];
  const rec = (m: string) => (p: string) => { calls.push([m, p]); return Promise.resolve({}); };
  return { calls, api: {
    get: rec("GET"), post: rec("POST"), put: rec("PUT"), patch: rec("PATCH"),
    del: rec("DELETE"), upload: rec("POST"), uploadProgress: rec("POST"),
    raw: () => Promise.resolve(new Response()),
  } as never };
}
it("updateLead -> PATCH /developer/3/leads/9", () => {
  const s = spy();
  endpoints(s.api).developer(3).updateLead(9, { status: "contacted" } as never);
  expect(s.calls).toContainEqual(["PATCH", "/api/v1/developer/3/leads/9"]);
});
it("voice.token -> POST /voice/token", () => {
  const s = spy();
  endpoints(s.api).voice.token("sess", "ar");
  expect(s.calls).toContainEqual(["POST", "/api/v1/voice/token"]);
});
```

Run: `npm -w @re/shared run test`.

## 4.2 `@re/mobile` — Jest + RN Testing Library

```bash
cd frontend/mobile
npx expo install jest-expo
npm i -D jest @testing-library/react-native react-test-renderer@18.3.1
```

`package.json` → `"test": "jest"`. `jest.config.js`:

```js
module.exports = {
  preset: "jest-expo",
  setupFilesAfterEnv: ["<rootDir>/jest.setup.js"],
  transformIgnorePatterns: [
    "node_modules/(?!((jest-)?react-native|@react-native(-community)?|expo(nent)?|@expo(nent)?/.*|@expo-google-fonts/.*|react-navigation|@react-navigation/.*|@unimodules/.*|unimodules|sentry-expo|native-base|react-native-svg|nativewind|react-native-css-interop|@re/shared))",
  ],
  moduleNameMapper: { "^@/(.*)$": "<rootDir>/src/$1" },
};
```

`jest.setup.js`:

```js
jest.mock("expo-secure-store", () => ({
  getItemAsync: jest.fn().mockResolvedValue(null),
  setItemAsync: jest.fn().mockResolvedValue(undefined),
  deleteItemAsync: jest.fn().mockResolvedValue(undefined),
}));
jest.mock("expo-router", () => ({
  router: { push: jest.fn(), replace: jest.fn(), back: jest.fn() },
  useLocalSearchParams: () => ({}),
  Link: ({ children }) => children,
}));
```

`src/components/__tests__/PropertyCard.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react-native";
import { PropertyCard, type CardData } from "../property";

const base: CardData = {
  unitId: 1, title: "Unit 5A", projectName: "Zed", priceLabel: "8,200,000 EGP",
  areaLabel: "140 m²", bedrooms: 3, status: "available", statusLabel: "Available",
  has3d: true, score: 0.83, reasons: ["Budget fit", "Location", "Delivery", "extra"],
};

it("price + 3D + match; reasons capped at 3", () => {
  render(<PropertyCard data={base} />);
  expect(screen.getByText("8,200,000 EGP")).toBeTruthy();
  expect(screen.getByText(/83%/)).toBeTruthy();
  expect(screen.getByText("3D")).toBeTruthy();
  expect(screen.queryByText("extra")).toBeNull();
});
it("hides score when null", () => {
  render(<PropertyCard data={{ ...base, score: null }} />);
  expect(screen.queryByText(/%$/)).toBeNull();
});
```

Match the `CardData` field names to `src/components/property.tsx`.

`src/lib/__tests__/voice-session.test.ts`:

```ts
jest.mock("@google/genai", () => ({ GoogleGenAI: class {} }));
jest.mock("../audio", () => ({
  MicCapture: class { start() {} stop() {} },
  PcmPlayer: class { enqueue() {} flush() {} close() {} },
}));
jest.mock("../api", () => ({
  api: { voice: {
    config: jest.fn().mockResolvedValue({ enabled: true }),
    token: jest.fn(), toolCall: jest.fn(), resumption: jest.fn(),
  } },
}));

import { createVoiceSession } from "../voice-session";

it("bails when voice disabled", async () => {
  const { api } = require("../api");
  api.voice.config.mockResolvedValueOnce({ enabled: false });
  const onError = jest.fn();
  await createVoiceSession("s", "ar", {
    onState: jest.fn(), onUserText: jest.fn(), onAssistantText: jest.fn(),
    onToolResult: jest.fn(), onError,
  }).start();
  expect(onError).toHaveBeenCalled();
});
```

Add screen tests: `app/(tabs)/ai.tsx` (mock `api.ai.chat` → fixture
`ChatResponse`, assert N `PropertyCard`s + error bubble), `app/onboarding.tsx`
(3 steps → `api.me.setPreferences` called with the object), `app/(auth)/sign-in.tsx`
(success → `SecureStore.setItemAsync`), and an RTL snapshot with
`jest.mock("react-native/Libraries/ReactNative/I18nManager", () => ({ isRTL: true, getConstants: () => ({ isRTL: true }) }))`.

Run: `npm -w @re/mobile run test`.

## 4.3 `@re/portal` — Vitest + Playwright

```bash
cd frontend/portal
npm i -D vitest @vitejs/plugin-react @testing-library/react @testing-library/jest-dom jsdom @playwright/test
npx playwright install --with-deps chromium
```

`package.json` scripts:

```json
"test": "vitest run",
"test:e2e": "playwright test"
```

`vitest.config.ts`:

```ts
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  test: { environment: "jsdom", setupFiles: ["./vitest.setup.ts"], globals: true },
});
```

`vitest.setup.ts` → `import "@testing-library/jest-dom/vitest";`

`src/components/__tests__/FileUpload.test.tsx`:

```tsx
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { FileUpload } from "../FileUpload";

const pick = (input: HTMLElement, file: File) => {
  Object.defineProperty(input, "files", { value: [file], configurable: true });
  fireEvent.change(input);
};

it("rejects oversize before onUpload", () => {
  const onUpload = vi.fn();
  const { container } = render(<FileUpload label="x" accept=".pdf" maxMB={1} onUpload={onUpload} />);
  pick(container.querySelector("input[type=file]")!,
    new File([new Uint8Array(2 * 1024 * 1024)], "a.pdf", { type: "application/pdf" }));
  fireEvent.click(screen.getByRole("button"));
  expect(onUpload).not.toHaveBeenCalled();
  expect(screen.getByText(/larger than 1 MB/i)).toBeInTheDocument();
});
it("rejects wrong type", () => {
  const { container } = render(<FileUpload label="x" accept=".pdf" maxMB={10} onUpload={vi.fn()} />);
  pick(container.querySelector("input[type=file]")!, new File(["x"], "a.exe"));
  expect(screen.getByText(/type isn't allowed/i)).toBeInTheDocument();
});
```

`src/lib/__tests__/developerIdFor.test.ts`:

```ts
import { expect, it } from "vitest";
import { developerIdFor } from "../api";

it("developer_admin membership wins", () => {
  expect(developerIdFor({ memberships: [{ developer_id: 7, role: "developer_admin" }] } as never)).toBe(7);
});
it("no membership -> null", () => {
  expect(developerIdFor({ memberships: [] } as never)).toBeNull();
});
```

`playwright.config.ts`:

```ts
import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  use: { baseURL: "http://localhost:3001" },
  webServer: {
    command: "npm run dev",
    url: "http://localhost:3001",
    reuseExistingServer: true,
    timeout: 120_000,
  },
});
```

`e2e/smoke.spec.ts` (backend running + a seeded developer login):

```ts
import { expect, test } from "@playwright/test";
const EMAIL = process.env.E2E_EMAIL ?? "dev@example.com";
const PASS = process.env.E2E_PASS ?? "devpass123";

test("login -> dashboard -> create project", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel(/email/i).fill(EMAIL);
  await page.getByLabel(/password/i).fill(PASS);
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page).toHaveURL(/dashboard/);
  await page.getByRole("link", { name: /projects/i }).click();
  await page.getByRole("button", { name: /add project|new project/i }).click();
  await page.getByLabel(/name/i).fill(`E2E ${Date.now()}`);
  await page.getByRole("button", { name: /create|save/i }).click();
  await expect(page.getByText(/E2E /)).toBeVisible();
});
```

Run: `npm -w @re/portal run test`; (backend up) `npm -w @re/portal run test:e2e`.

## 4.4 Root script + CI

`frontend/package.json` scripts → add:

```json
"test": "npm -w @re/shared run test && npm -w @re/mobile run test && npm -w @re/portal run test"
```

`.github/workflows/ci.yml` new job:

```yaml
  frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22 }
      - run: cd frontend && npm ci --legacy-peer-deps
      - run: cd frontend && npm run gen:types
      - run: cd frontend && npm run typecheck
      - run: cd frontend && npm run lint
      - run: cd frontend && npm test
```

(Playwright as a separate job with the API service container + `E2E_EMAIL` /
`E2E_PASS` secrets.)

## 4.5 Performance pass — concrete edits

1. **FlashList** (already a mobile dep) in `app/(tabs)/explore.tsx`,
   `app/(tabs)/index.tsx`, `app/(tabs)/saved.tsx`, chat results:
   ```tsx
   <FlashList data={items} estimatedItemSize={230}
     keyExtractor={(i) => String(i.unitId)}
     renderItem={({ item }) => <PropertyCard data={item} />} />
   ```
2. **Images** — `src/components/property.tsx` gallery + cards → `expo-image`
   `<Image contentFit="cover" cachePolicy="memory-disk" transition={150} />`.
3. **Query caching** — `src/hooks/queries.ts`: `staleTime: 60_000` on
   `useUnit` / `useProject`; confirm `placeholderData: keepPreviousData` on
   `useUnitSearch`; on card press `queryClient.prefetchQuery({ queryKey:
   qk.unit(id), queryFn: () => api.catalog.unit(id) })` before `router.push`.
4. **Explore pagination** — send `offset`/`limit`, append on `onEndReached`.
5. **3D + voice lazy** —
   `const Unit3DViewer = React.lazy(() => import("../../src/components/Unit3DViewer").then(m => ({ default: m.Unit3DViewer })));`
   inside `<Suspense>`; `import()` the voice session module only inside
   `startSession`.
6. **Portal** — `dynamic(() => import("@/components/Model3DPreview"), { ssr: false })`
   so `three` stays out of the first chunk; run `next build` and check route
   sizes.

## 4.6 Security pass — checklist + commands

```bash
cd frontend
grep -rnI --exclude-dir=node_modules -E "GEMINI_API_KEY|sk-[a-z0-9]{10}|SECRET|PRIVATE_KEY" . || echo clean
grep -rnI --exclude-dir=node_modules -E "process\.env\.[A-Z_]+" mobile/src portal/src
# expect only EXPO_PUBLIC_* / NEXT_PUBLIC_*
npm audit --omit=dev
```

- **Tokens** — mobile `expo-secure-store` only (confirm nothing writes tokens to
  `AsyncStorage`). Portal `localStorage` is acceptable for MVP; production →
  Next route handler `src/app/api/session/route.ts` setting
  `httpOnly; Secure; SameSite=Lax`, keep the refresh flow.
- **Guards** — mobile `app/_layout.tsx` anon → `(auth)`; portal
  `(dash)/layout.tsx` anon → `/login`, `developerId == null` → "not linked".
  Add tests for each.
- **Role UI** — hide destructive controls for `developer_sales`; backend already
  enforces `current_developer_id` — one Playwright assertion that a
  cross-developer `GET /developer/{other}/leads` yields nothing.
- **Uploads** — client MIME + size guard (in `FileUpload`) plus trust server
  `413`/`422`. Portal renders text nodes only; if rich text is ever needed,
  `dompurify`.
- **Logging** — grep for any `console.log` touching `token` / `Authorization`
  and remove.

## 4.7 Definition of done

```bash
cd frontend
npm run typecheck && npm run lint && npm test        # all green
npm -w @re/portal run test:e2e                        # backend running
```

Plus, on a device/emulator + Expo web: the §70 buyer journey (browse → chat →
recommend → details → 3D → save → request viewing) and §71 voice journey
(speak → search → cards → 3D → reconnect) both complete end to end.
