/** Display-only formatting. All money from the backend is integer piastres. */

const PIASTRES_PER_EGP = 100;

export function piastresToEgp(piastres: number | null | undefined): number | null {
  if (piastres == null) return null;
  return piastres / PIASTRES_PER_EGP;
}

export function formatEgp(
  piastres: number | null | undefined,
  opts: { locale?: string; compact?: boolean; withSymbol?: boolean } = {},
): string {
  const egp = piastresToEgp(piastres);
  if (egp == null) return "—";
  const { locale = "en-EG", compact = false, withSymbol = true } = opts;
  const n = new Intl.NumberFormat(locale, {
    notation: compact ? "compact" : "standard",
    maximumFractionDigits: compact ? 1 : 0,
  }).format(egp);
  return withSymbol ? `${n} ${locale.startsWith("ar") ? "ج.م" : "EGP"}` : n;
}

/** Accepts EGP as string|number (backend sends Decimal-as-string in some fields). */
export function formatEgpFromDecimal(
  egp: string | number | null | undefined,
  opts: Parameters<typeof formatEgp>[1] = {},
): string {
  if (egp == null) return "—";
  const n = typeof egp === "string" ? Number(egp) : egp;
  if (Number.isNaN(n)) return "—";
  return formatEgp(Math.round(n * PIASTRES_PER_EGP), opts);
}

export function formatArea(m2: string | number | null | undefined, locale = "en-EG"): string {
  if (m2 == null) return "—";
  const n = typeof m2 === "string" ? Number(m2) : m2;
  if (Number.isNaN(n)) return "—";
  return `${new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(n)} ${
    locale.startsWith("ar") ? "م²" : "m²"
  }`;
}

export function formatDate(iso: string | null | undefined, locale = "en-EG"): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return new Intl.DateTimeFormat(locale, { year: "numeric", month: "short", day: "numeric" }).format(d);
}

export function formatMonthYear(iso: string | null | undefined, locale = "en-EG"): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return new Intl.DateTimeFormat(locale, { year: "numeric", month: "long" }).format(d);
}

export function matchPercent(score: number): number {
  return Math.round(Math.min(1, Math.max(0, score)) * 100);
}

const REL = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
export function relativeDays(iso: string | null | undefined): string {
  if (!iso) return "never";
  const days = Math.round((Date.now() - new Date(iso).getTime()) / 86_400_000);
  if (days <= 0) return "today";
  return REL.format(-days, "day");
}
