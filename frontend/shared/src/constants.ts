import type {
  DeliveryPreference,
  DocumentType,
  Finishing,
  InstallmentFrequency,
  LeadPurpose,
  LeadStatus,
  PropertyType,
  UnitSort,
  UnitStatus,
} from "./schema";

/**
 * Password bounds — must mirror `PASSWORD` in `src/schemas/auth.py` exactly.
 *
 * The backend rejects a short password with a 422 the client can only render as
 * "Please check the highlighted fields", so a client that advertises a lower
 * minimum sends the user in a loop they cannot get out of. The mobile sign-up
 * form said 8 while the server required 12, and did exactly that.
 */
export const PASSWORD_MIN_LENGTH = 12;
export const PASSWORD_MAX_LENGTH = 128;

/** Egyptian areas — mirrors the backend NL extractor (`agents/extract.LOCATIONS`). */
export const EGYPT_LOCATIONS: readonly string[] = [
  "New Cairo",
  "Mostakbal City",
  "Sheikh Zayed",
  "New Zayed",
  "6th of October",
  "New Capital",
  "North Coast",
  "Ain Sokhna",
  "Madinaty",
  "Al Rehab",
  "Nasr City",
  "Maadi",
  "Zamalek",
] as const;

export const PROPERTY_TYPES: readonly PropertyType[] = [
  "apartment",
  "duplex",
  "penthouse",
  "studio",
  "villa",
  "townhouse",
  "twinhouse",
  "chalet",
  "cabin",
  "office",
  "retail",
  "clinic",
  "land",
] as const;

export const UNIT_STATUSES: readonly UnitStatus[] = [
  "available",
  "reserved",
  "sold",
  "unavailable",
  "hidden",
] as const;

export const FINISHINGS: readonly Finishing[] = [
  "none",
  "core_and_shell",
  "semi_finished",
  "fully_finished",
  "furnished",
] as const;

export const INSTALLMENT_FREQUENCIES: readonly InstallmentFrequency[] = [
  "monthly",
  "quarterly",
  "semi_annual",
  "annual",
  "custom",
] as const;

export const DELIVERY_PREFERENCES: readonly DeliveryPreference[] = [
  "any",
  "ready",
  "within_1y",
  "within_2y",
  "within_3y",
] as const;

export const LEAD_PURPOSES: readonly LeadPurpose[] = [
  "personal_residence",
  "investment",
  "vacation_home",
  "resale",
] as const;

export const LEAD_STATUSES: readonly LeadStatus[] = [
  "new",
  "qualified",
  "contacted",
  "viewing_scheduled",
  "negotiating",
  "won",
  "lost",
] as const;

export const DOCUMENT_TYPES: readonly DocumentType[] = [
  "brochure",
  "faq",
  "policy",
  "spec",
  "contract",
  "amenity",
  "price_list",
  "maintenance",
  "delivery",
  "other",
] as const;

export const UNIT_SORTS: readonly UnitSort[] = [
  "relevance",
  "price_asc",
  "price_desc",
  "area_asc",
  "area_desc",
  "delivery_soonest",
  "newest",
  "distance",
] as const;

export const POPULAR_SEARCHES: readonly string[] = [
  "3 bedroom",
  "New Cairo",
  "Under 10M",
  "Ready to move",
  "With 3D",
] as const;

export function labelize(value: string): string {
  return value
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}
