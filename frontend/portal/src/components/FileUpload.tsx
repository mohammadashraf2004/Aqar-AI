"use client";

import { useRef, useState } from "react";

import { normalizeError } from "@re/shared";

import { Button } from "@/components/ui";

type Phase = "idle" | "uploading" | "processing" | "done" | "error";

export function FileUpload({
  accept,
  maxMB,
  label,
  hint,
  buttonText = "Upload",
  onUpload,
}: {
  accept: string;
  maxMB: number;
  label: string;
  hint?: string;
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
    const okMime = exts.some(
      (a) => a.includes("/") && (a.endsWith("/*") ? f.type.startsWith(a.slice(0, -1)) : f.type === a),
    );
    if (exts.length > 0 && !okExt && !okMime) return "That file type isn't allowed.";
    return null;
  }

  async function go() {
    if (!file) return;
    const v = validate(file);
    if (v) {
      setErr(v);
      setPhase("error");
      return;
    }
    setErr(null);
    setPct(0);
    setPhase("uploading");
    try {
      await onUpload(file, (p) => {
        setPct(p);
        if (p >= 100) setPhase("processing");
      });
      setPhase("done");
      setFile(null);
      if (ref.current) ref.current.value = "";
    } catch (e) {
      setErr(normalizeError(e).message);
      setPhase("error");
    }
  }

  const busy = phase === "uploading" || phase === "processing";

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
      {hint && <p className="mt-1 text-xs text-ink-400">{hint}</p>}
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
      {err && <p className="mt-2 text-xs text-danger-600">{err}</p>}
      <div className="mt-3">
        <Button onClick={go} loading={busy} disabled={!file || !!err}>
          {phase === "error" ? "Retry" : buttonText}
        </Button>
      </div>
    </div>
  );
}
