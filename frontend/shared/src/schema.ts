/**
 * Ergonomic aliases over the generated OpenAPI component schemas.
 * Never hand-write response shapes — add an alias here instead.
 */
import type { components } from "./api-types";

type S = components["schemas"];

// ── auth / user ──
export type TokenPair = S["TokenPair"];
export type UserOut = S["UserOut"];
export type RegisterRequest = S["RegisterRequest"];
export type LoginRequest = S["LoginRequest"];
// FastAPI splits this model (used as both request + response).
export type UserPreferences = S["UserPreferences-Output"];
export type UserPreferencesInput = S["UserPreferences-Input"];
export type MembershipOut = S["MembershipOut"];

// ── catalog / search ──
export type UnitOut = S["UnitOut"];
export type UnitDetailOut = S["UnitDetailOut"];
export type ProjectOut = S["ProjectOut"];
export type DeveloperOut = S["DeveloperOut"];
export type UnitSearchRequest = S["UnitSearchRequest"];
export type UnitSearchResponse = S["UnitSearchResponse"];
export type UnitSearchItem = S["UnitSearchItem"];
export type UnitSort = S["UnitSort"];
export type ProjectSummary = S["ProjectSummary"];
export type UnitVisualizationOut = S["UnitVisualizationOut"];
export type PaymentPlanOut = S["PaymentPlanOut"];

// ── chat / recommendations / knowledge ──
export type ChatRequest = S["ChatRequest"];
export type ChatResponse = S["ChatResponse"];
export type RecommendationRequest = S["RecommendationRequest"];
export type RecommendationResponse = S["RecommendationResponse"];
export type UnitRecommendation = S["UnitRecommendation"];
export type Citation = S["Citation"];
export type KnowledgeAnswer = S["KnowledgeAnswer"];

// ── finance ──
export type PaymentPlanCalcRequest = S["PaymentPlanCalcRequest"];
export type PaymentPlanCalcResult = S["PaymentPlanCalcResult"];
export type AffordabilityRequest = S["AffordabilityRequest"];
export type AffordabilityResult = S["AffordabilityResult"];
export type InstallmentLineOut = S["InstallmentLineOut"];

// ── leads / viewings ──
export type LeadCreate = S["LeadCreate"];
export type LeadOut = S["LeadOut"];
export type LeadStatus = S["LeadStatus"];
export type LeadStatusUpdate = S["LeadStatusUpdate"];
export type ViewingCreate = S["ViewingCreate"];
export type ViewingOut = S["ViewingOut"];

// ── developer inventory ──
export type ProjectCreate = S["ProjectCreate"];
export type ProjectUpdate = S["ProjectUpdate"];
export type PhaseCreate = S["PhaseCreate"];
export type UnitCreate = S["UnitCreate"];
export type UnitUpdate = S["UnitUpdate"];
export type PaymentPlanCreate = S["PaymentPlanCreate"];
export type ImportReport = S["ImportReport"];
export type ImportRowResult = S["ImportRowResult"];
export type DocumentOut = S["DocumentOut"];
export type VisualizationOut = S["VisualizationOut"];
export type VisualizationLinks = S["VisualizationLinks"];

// ── team / invitations ──
export type MemberOut = S["MemberOut"];
export type MemberRoleUpdate = S["MemberRoleUpdate"];
export type TenantRole = MemberRoleUpdate["role"];
export type InvitationOut = S["InvitationOut"];
export type InvitationCreate = S["InvitationCreate"];
export type InvitationCreated = S["InvitationCreated"];
export type InvitationPreview = S["InvitationPreview"];
export type InvitationAccept = S["InvitationAccept"];

// ── voice ──
export type VoiceConfig = {
  model: string;
  voice: string;
  input_sample_rate: number;
  output_sample_rate: number;
  ephemeral_token_ttl: number;
  store_transcripts: boolean;
  enabled: boolean;
};
export type VoiceTokenResponse = {
  token: string;
  expires_at: string;
  session_id: string;
  model: string;
  voice: string;
  input_sample_rate: number;
  output_sample_rate: number;
  config: Record<string, unknown>;
};

// ── enums (as string unions) ──
export type PropertyType = S["PropertyType"];
export type UnitStatus = S["UnitStatus"];
export type Finishing = S["Finishing"];
export type InstallmentFrequency = S["InstallmentFrequency"];
export type DeliveryPreference = S["DeliveryPreference"];
export type LeadPurpose = S["LeadPurpose"];
export type DocumentType = S["DocumentType"];
export type Language = S["Language"];

// ── developer analytics (route has no response_model) ──
export interface DeveloperAnalytics {
  projects: number;
  units_total: number;
  units_by_status: Record<string, number>;
  units_available: number;
  units_reserved: number;
  units_sold: number;
  leads_total: number;
  leads_by_status: Record<string, number>;
  leads_new: number;
  viewings_total: number;
  inventory_fresh_pct: number | null;
  inventory_stale_units: number;
  freshness_window_days: number;
}
