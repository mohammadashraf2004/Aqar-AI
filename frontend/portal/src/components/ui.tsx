"use client";

import { AlertCircle, Inbox, Loader2, X, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, type ButtonHTMLAttributes, type ReactNode } from "react";

import { normalizeError } from "@re/shared";

/* ── Surfaces ────────────────────────────────────────────────────────────── */

export function Card({
  children,
  className = "",
  padded = true,
}: {
  children: ReactNode;
  className?: string;
  padded?: boolean;
}) {
  return (
    <div
      className={`rounded-xl border border-surface-200 bg-white shadow-sm ${padded ? "p-5" : ""} ${className}`}
    >
      {children}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
}) {
  return (
    <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-ink-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

/* ── Button ──────────────────────────────────────────────────────────────── */

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md";

// Primary carries the brand ramp and a teal-tinted shadow — the same "lit, not
// pasted on" treatment mobile gets from `glow()`. Hover swaps the gradient for
// a flat dark stop so the press state still reads on a coloured surface.
const VARIANT: Record<Variant, string> = {
  primary: "bg-brand text-white shadow-brand hover:bg-none hover:bg-brand-800 active:bg-none active:bg-brand-900",
  secondary: "bg-surface-100 text-ink-800 hover:bg-surface-200 active:bg-surface-300",
  ghost: "border border-surface-200 text-ink-700 hover:bg-surface-50 active:bg-surface-100",
  danger: "bg-danger-600 text-white hover:bg-danger-700 active:bg-danger-700 shadow-xs",
};
const SIZE: Record<Size, string> = {
  sm: "h-9 px-3.5 text-xs gap-1.5",
  md: "h-11 px-5 text-sm gap-2",
};

export function Button({
  variant = "primary",
  size = "md",
  loading,
  icon: Icon,
  children,
  className = "",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  icon?: LucideIcon;
}) {
  const disabled = rest.disabled || loading;
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled}
      aria-busy={loading || undefined}
      className={`inline-flex cursor-pointer items-center justify-center rounded-pill font-semibold transition-colors duration-150 ease-standard disabled:pointer-events-none disabled:opacity-50 ${VARIANT[variant]} ${SIZE[size]} ${className}`}
    >
      {loading ? (
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
      ) : (
        Icon && <Icon className={size === "sm" ? "h-3.5 w-3.5" : "h-4 w-4"} aria-hidden />
      )}
      {children}
    </button>
  );
}

/* ── Form controls ───────────────────────────────────────────────────────── */

const FIELD =
  "w-full rounded-md border bg-surface-50 px-3 py-2.5 text-sm text-ink-800 outline-none transition-colors duration-150 placeholder:text-ink-400 focus:border-brand-600 focus:bg-white disabled:opacity-60";

export function Input({
  label,
  error,
  hint,
  className = "",
  ...rest
}: React.InputHTMLAttributes<HTMLInputElement> & {
  label?: string;
  error?: string;
  hint?: string;
}) {
  return (
    <label className="block">
      {label && (
        <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-ink-500">
          {label}
        </span>
      )}
      <input
        {...rest}
        aria-invalid={error ? true : undefined}
        className={`${FIELD} ${error ? "border-danger-500" : "border-surface-200"} ${className}`}
      />
      {/* Helper text sits with the field, never only at the top of the form. */}
      {error ? (
        <span className="mt-1 block text-xs text-danger-600">{error}</span>
      ) : hint ? (
        <span className="mt-1 block text-xs text-ink-400">{hint}</span>
      ) : null}
    </label>
  );
}

export function Select({
  label,
  options,
  hint,
  className = "",
  ...rest
}: React.SelectHTMLAttributes<HTMLSelectElement> & {
  label?: string;
  hint?: string;
  options: { value: string; label: string }[];
}) {
  return (
    <label className="block">
      {label && (
        <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-ink-500">
          {label}
        </span>
      )}
      <select
        {...rest}
        className={`${FIELD} cursor-pointer border-surface-200 ${className}`}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      {hint && <span className="mt-1 block text-xs text-ink-400">{hint}</span>}
    </label>
  );
}

/* ── Modal ───────────────────────────────────────────────────────────────── */

export function Modal({
  open,
  onClose,
  title,
  description,
  children,
  footer,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  const panel = useRef<HTMLDivElement>(null);

  // Escape closes, and opening moves focus into the dialog so a keyboard user
  // is not left behind on the page underneath.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    panel.current?.querySelector<HTMLElement>("input, select, button")?.focus();
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <button
        type="button"
        aria-label="Close"
        tabIndex={-1}
        onClick={onClose}
        className="absolute inset-0 cursor-default bg-ink-900/40 backdrop-blur-[1px]"
      />
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="relative w-full max-w-md rounded-xl border border-surface-200 bg-white p-6 shadow-lg"
      >
        <div className="mb-5 flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold tracking-tight text-ink-900">{title}</h2>
            {description && <p className="mt-1 text-sm text-ink-500">{description}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="-mr-1 -mt-1 rounded-md p-1.5 text-ink-400 transition-colors hover:bg-surface-100 hover:text-ink-700"
          >
            <X className="h-4 w-4" aria-hidden />
          </button>
        </div>
        {children}
        {footer && <div className="mt-6 flex justify-end gap-2">{footer}</div>}
      </div>
    </div>
  );
}

/* ── Badge ───────────────────────────────────────────────────────────────── */

type Tone = "neutral" | "green" | "amber" | "red" | "brand" | "ai" | "blue";

const TONE: Record<Tone, string> = {
  neutral: "bg-surface-100 text-ink-600 ring-surface-200",
  green: "bg-success-50 text-success-700 ring-success-500/20",
  amber: "bg-warning-50 text-warning-700 ring-warning-500/20",
  red: "bg-danger-50 text-danger-700 ring-danger-500/20",
  brand: "bg-brand-50 text-brand-700 ring-brand-500/20",
  ai: "bg-ai-50 text-ai-700 ring-ai-500/20",
  blue: "bg-accent-50 text-accent-700 ring-accent-500/20",
};

export function Badge({
  tone = "neutral",
  children,
  icon: Icon,
}: {
  tone?: Tone;
  children: ReactNode;
  icon?: LucideIcon;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-pill px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${TONE[tone]}`}
    >
      {Icon && <Icon className="h-3 w-3" aria-hidden />}
      {children}
    </span>
  );
}

/* ── Feedback ────────────────────────────────────────────────────────────── */

export function ErrorBox({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div className="rounded-lg border border-danger-500/25 bg-danger-50 p-5">
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-danger-600" aria-hidden />
        <div>
          <p className="text-sm font-medium text-danger-700">{normalizeError(error).message}</p>
          {onRetry && (
            <Button variant="ghost" size="sm" className="mt-3" onClick={onRetry}>
              Try again
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

export function Empty({
  title,
  subtitle,
  action,
  icon: Icon = Inbox,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
  icon?: LucideIcon;
}) {
  return (
    <Card className="py-12 text-center">
      <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-surface-100">
        <Icon className="h-6 w-6 text-ink-300" strokeWidth={1.75} aria-hidden />
      </div>
      <p className="font-semibold text-ink-800">{title}</p>
      {subtitle && <p className="mx-auto mt-1 max-w-sm text-sm text-ink-500">{subtitle}</p>}
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </Card>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-sm bg-surface-200 ${className}`} />;
}

/* ── Stats ───────────────────────────────────────────────────────────────── */

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = "brand",
}: {
  label: string;
  value: string | number;
  hint?: string;
  icon?: LucideIcon;
  tone?: "brand" | "ai" | "blue" | "amber";
}) {
  const ring = {
    brand: "bg-brand-50 text-brand-700",
    ai: "bg-ai-50 text-ai-700",
    blue: "bg-accent-50 text-accent-700",
    amber: "bg-warning-50 text-warning-700",
  }[tone];
  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wide text-ink-500">{label}</p>
          <p className="tabular mt-2 text-3xl font-bold leading-none text-ink-900">{value}</p>
          {hint && <p className="mt-2 text-xs text-ink-400">{hint}</p>}
        </div>
        {Icon && (
          <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-md ${ring}`}>
            <Icon className="h-5 w-5" strokeWidth={2} aria-hidden />
          </span>
        )}
      </div>
    </Card>
  );
}

/* ── Data table ──────────────────────────────────────────────────────────── */

export function DataTable<T>({
  rows,
  columns,
  rowKey,
  onRowClick,
}: {
  rows: T[];
  columns: { header: string; cell: (row: T) => ReactNode; className?: string }[];
  rowKey: (row: T) => string | number;
  onRowClick?: (row: T) => void;
}) {
  return (
    // Wide tables scroll inside their own container — the page never does.
    <div className="overflow-x-auto rounded-lg border border-surface-200 bg-white shadow-xs">
      <table className="w-full min-w-[640px] text-sm">
        <thead>
          <tr className="border-b border-surface-200 bg-surface-50">
            {columns.map((c) => (
              <th
                key={c.header}
                scope="col"
                className={`px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-ink-500 ${c.className ?? ""}`}
              >
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              onClick={() => onRowClick?.(row)}
              tabIndex={onRowClick ? 0 : undefined}
              role={onRowClick ? "button" : undefined}
              onKeyDown={(e) => {
                if (onRowClick && (e.key === "Enter" || e.key === " ")) {
                  e.preventDefault();
                  onRowClick(row);
                }
              }}
              className={`border-b border-surface-100 text-ink-700 last:border-0 ${
                onRowClick ? "cursor-pointer transition-colors hover:bg-brand-50/60" : ""
              }`}
            >
              {columns.map((c) => (
                <td key={c.header} className={`px-4 py-3.5 ${c.className ?? ""}`}>
                  {c.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export { Link };
