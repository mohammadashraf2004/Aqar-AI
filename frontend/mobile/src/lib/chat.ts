import type { ChatResponse } from "@re/shared";

import type { CardData } from "../components/property";

/**
 * `/chat` returns `property_result` as a loosely-typed dict (backend tool
 * output). These guards pull the two card shapes out safely — the frontend
 * still renders only backend-provided values.
 */

interface ChatSearchUnit {
  unit_id: number;
  unit_number: string;
  project_id?: number | null;
  project_name?: string | null;
  city?: string | null;
  bedrooms?: number | null;
  size_m2?: number | string | null;
  price_egp?: number | null;
  price_piastres?: number | null;
  status?: string | null;
  has_3d?: boolean;
  availability?: string | null;
}

interface ChatRecommendation {
  unit_id: number;
  unit_number: string;
  project_name?: string | null;
  price_egp?: number | null;
  score?: number | null;
  reasons?: string[];
  availability?: string | null;
}

function asRecord(v: unknown): Record<string, unknown> {
  return v && typeof v === "object" ? (v as Record<string, unknown>) : {};
}

function toPiastres(u: { price_piastres?: number | null; price_egp?: number | null }): number {
  if (typeof u.price_piastres === "number") return u.price_piastres;
  if (typeof u.price_egp === "number") return Math.round(u.price_egp * 100);
  return 0;
}

export function chatRecommendations(res: ChatResponse): CardData[] {
  const prop = asRecord(res.property_result);
  const rec = asRecord(prop.recommendation);
  const list = Array.isArray(rec.recommendations) ? (rec.recommendations as ChatRecommendation[]) : [];
  return list.map(recommendationToCard);
}

export function chatSearchUnits(res: ChatResponse): CardData[] {
  const prop = asRecord(res.property_result);
  const search = asRecord(prop.search);
  const list = Array.isArray(search.units) ? (search.units as ChatSearchUnit[]) : [];
  return list.map(searchUnitToCard);
}

function searchUnitToCard(u: ChatSearchUnit): CardData {
  return {
    unitId: u.unit_id,
    unitNumber: u.unit_number,
    projectName: u.project_name ?? undefined,
    city: u.city ?? undefined,
    pricePiastres: toPiastres(u),
    bedrooms: u.bedrooms ?? undefined,
    areaM2: u.size_m2 ?? 0,
    status: u.status ?? "available",
    has3d: Boolean(u.has_3d),
    availabilityLabel: u.availability ?? undefined,
  };
}

function recommendationToCard(r: ChatRecommendation): CardData {
  return {
    unitId: r.unit_id,
    unitNumber: r.unit_number,
    projectName: r.project_name ?? undefined,
    pricePiastres: toPiastres(r),
    bedrooms: undefined,
    areaM2: 0,
    status: "available",
    has3d: false,
    availabilityLabel: r.availability ?? undefined,
    score: typeof r.score === "number" ? r.score : undefined,
    reasons: r.reasons ?? undefined,
  };
}

/**
 * Cards from a `/voice/tool-call` result — `search_units`/`get_available_units`
 * return `{ units: [...] }`, `recommend_units` returns `{ recommendations: [...] }`.
 * Same flat shapes the `/chat` parsers handle.
 */
export function voiceToolCards(name: string, result: unknown): CardData[] {
  const r = asRecord(result);
  if (Array.isArray(r.units)) return (r.units as ChatSearchUnit[]).map(searchUnitToCard);
  if (Array.isArray(r.recommendations)) {
    return (r.recommendations as ChatRecommendation[]).map(recommendationToCard);
  }
  void name;
  return [];
}
