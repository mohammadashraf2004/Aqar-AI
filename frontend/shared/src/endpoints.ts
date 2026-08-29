/**
 * Typed endpoint helpers layered over an `ApiClient`. One function per backend
 * route the frontends use — keeps URLs + shapes in one place.
 */
import type { ApiClient } from "./client";
import type {
  AffordabilityRequest,
  AffordabilityResult,
  ChatRequest,
  ChatResponse,
  DeveloperAnalytics,
  DeveloperOut,
  DocumentOut,
  ImportReport,
  LeadCreate,
  LeadOut,
  LeadStatusUpdate,
  PaymentPlanCalcRequest,
  PaymentPlanCalcResult,
  PaymentPlanCreate,
  PaymentPlanOut,
  ProjectCreate,
  ProjectOut,
  ProjectUpdate,
  RecommendationRequest,
  RecommendationResponse,
  TokenPair,
  UnitCreate,
  UnitDetailOut,
  UnitOut,
  UnitSearchRequest,
  UnitSearchResponse,
  UnitUpdate,
  UserOut,
  UserPreferences,
  UserPreferencesInput,
  ViewingCreate,
  ViewingOut,
  VisualizationLinks,
  InvitationCreated,
  InvitationOut,
  InvitationPreview,
  MemberOut,
  TenantRole,
  VisualizationOut,
  VoiceConfig,
  VoiceTokenResponse,
} from "./schema";

const P = "/api/v1";

export function endpoints(api: ApiClient) {
  return {
    auth: {
      register: (email: string, password: string, extra: Record<string, unknown> = {}) =>
        api.post<UserOut>(`${P}/auth/register`, { email, password, ...extra }, { anonymous: true }),
      login: (email: string, password: string) =>
        api.post<TokenPair>(`${P}/auth/login/json`, { email, password }, { anonymous: true }),
      refresh: (refresh_token: string) =>
        api.post<TokenPair>(`${P}/auth/refresh`, { refresh_token }, { anonymous: true }),
      me: () => api.get<UserOut>(`${P}/auth/me`),
    },

    // Taking up a team invitation. `preview` is anonymous; `accept` sends the
    // caller's token when they have one, because an invitation addressed to an
    // existing account may only be accepted by that account.
    invitations: {
      preview: (token: string) =>
        api.post<InvitationPreview>(`${P}/invitations/preview`, { token }, { anonymous: true }),
      // `signedIn` decides whether to attach the caller's token. It matters
      // for more than the header: an invitation addressed to an account that
      // already exists answers 401 to everyone else, and letting the client
      // read that as an expired session would sign the visitor out and bounce
      // them off the invitation page they are standing on.
      accept: (
        body: { token: string; password?: string; full_name?: string },
        signedIn = false,
      ) => api.post<TokenPair>(`${P}/invitations/accept`, body, { anonymous: !signedIn }),
    },

    me: {
      preferences: () => api.get<UserPreferences>(`${P}/me/preferences`),
      setPreferences: (p: Partial<UserPreferencesInput>) =>
        api.patch<UserPreferences>(`${P}/me/preferences`, p),
      leads: () => api.get<LeadOut[]>(`${P}/me/leads`),
      viewings: () => api.get<ViewingOut[]>(`${P}/me/viewings`),
      savedUnits: () => api.get<number[]>(`${P}/me/saved-units`),
    },

    catalog: {
      searchUnits: (body: Partial<UnitSearchRequest>) =>
        api.post<UnitSearchResponse>(`${P}/units/search`, body, { anonymous: true }),
      unit: (id: number) => api.get<UnitDetailOut>(`${P}/units/${id}`, { anonymous: true }),
      project: (id: number) => api.get<ProjectOut>(`${P}/projects/${id}`, { anonymous: true }),
      projectUnits: (id: number, query?: Record<string, string | number>) =>
        api.get<UnitOut[]>(`${P}/projects/${id}/units`, { anonymous: true, query }),
      developer: (id: number) =>
        api.get<DeveloperOut>(`${P}/developers/${id}`, { anonymous: true }),
    },

    ai: {
      chat: (body: ChatRequest) => api.post<ChatResponse>(`${P}/chat`, body),
      recommend: (body: RecommendationRequest) =>
        api.post<RecommendationResponse>(`${P}/recommendations`, body),
    },

    finance: {
      paymentPlan: (body: PaymentPlanCalcRequest) =>
        api.post<PaymentPlanCalcResult>(`${P}/finance/payment-plan`, body, { anonymous: true }),
      affordability: (body: AffordabilityRequest) =>
        api.post<AffordabilityResult>(`${P}/finance/affordability`, body, { anonymous: true }),
    },

    engagement: {
      save: (unitId: number) => api.post<{ saved_unit_id: number }>(`${P}/units/${unitId}/save`),
      unsave: (unitId: number) => api.del<void>(`${P}/units/${unitId}/save`),
      createLead: (body: LeadCreate) => api.post<LeadOut>(`${P}/leads`, body),
      requestViewing: (body: ViewingCreate) => api.post<ViewingOut>(`${P}/viewings`, body),
    },

    voice: {
      config: () => api.get<VoiceConfig>(`${P}/voice/config`, { anonymous: true }),
      token: (session_id?: string, language: "ar" | "en" = "ar") =>
        api.post<VoiceTokenResponse>(`${P}/voice/token`, { session_id, language }),
      toolCall: (session_id: string, name: string, args: Record<string, unknown>) =>
        api.post<{ name: string; result: unknown }>(`${P}/voice/tool-call`, {
          session_id,
          name,
          args,
        }),
      transcript: (session_id: string, role: "user" | "assistant", text: string) =>
        api.post<void>(`${P}/voice/transcript`, { session_id, role, text }),
      resumption: (session_id: string, handle: string | null) =>
        api.post<void>(`${P}/voice/resumption`, { session_id, handle }),
      // Releases the session's concurrency slot server-side. Without this the
      // backend only reclaims it once VOICE_MAX_SESSION_SECONDS elapses.
      end: (session_id: string, reason = "client") =>
        api.post<void>(`${P}/voice/end`, { session_id, reason }),
    },

    developer: (devId: number) => ({
      analytics: () => api.get<DeveloperAnalytics>(`${P}/developer/${devId}/analytics`),
      projects: () => api.get<ProjectOut[]>(`${P}/developer/${devId}/projects`),
      createProject: (body: ProjectCreate) =>
        api.post<ProjectOut>(`${P}/developer/${devId}/projects`, body),
      updateProject: (pid: number, body: ProjectUpdate) =>
        api.patch<ProjectOut>(`${P}/developer/${devId}/projects/${pid}`, body),
      units: (pid: number, query?: Record<string, string | number>) =>
        api.get<UnitOut[]>(`${P}/developer/${devId}/projects/${pid}/units`, { query }),
      createUnit: (pid: number, body: UnitCreate) =>
        api.post<UnitOut>(`${P}/developer/${devId}/projects/${pid}/units`, body),
      updateUnit: (pid: number, uid: number, body: UnitUpdate) =>
        api.patch<UnitOut>(`${P}/developer/${devId}/projects/${pid}/units/${uid}`, body),
      deleteUnit: (pid: number, uid: number) =>
        api.del<void>(`${P}/developer/${devId}/projects/${pid}/units/${uid}`),
      createPaymentPlan: (pid: number, body: PaymentPlanCreate) =>
        api.post<PaymentPlanOut>(`${P}/developer/${devId}/projects/${pid}/payment-plans`, body),
      importInventory: (pid: number, form: FormData, dryRun: boolean) =>
        api.upload<ImportReport>(
          `${P}/developer/${devId}/projects/${pid}/inventory/import`,
          form,
          { query: { dry_run: dryRun } },
        ),
      documents: (pid: number) =>
        api.get<DocumentOut[]>(`${P}/developer/${devId}/projects/${pid}/documents`),
      uploadDocument: (pid: number, form: FormData, onProgress?: (p: number) => void) =>
        api.uploadProgress<DocumentOut>(
          `${P}/developer/${devId}/projects/${pid}/documents`,
          form,
          { onProgress },
        ),
      deleteDocument: (pid: number, did: number) =>
        api.del<void>(`${P}/developer/${devId}/projects/${pid}/documents/${did}`),
      uploadUnitModel: (pid: number, uid: number, form: FormData, onProgress?: (p: number) => void) =>
        api.uploadProgress<VisualizationOut>(
          `${P}/developer/${devId}/projects/${pid}/units/${uid}/visualization/model`,
          form,
          { onProgress },
        ),
      setVisualizationLinks: (pid: number, uid: number, body: VisualizationLinks) =>
        api.patch<VisualizationOut>(
          `${P}/developer/${devId}/projects/${pid}/units/${uid}/visualization`,
          body,
        ),
      deleteVisualization: (pid: number, uid: number) =>
        api.del<void>(`${P}/developer/${devId}/projects/${pid}/units/${uid}/visualization`),
      addProjectImage: (pid: number, form: FormData, onProgress?: (p: number) => void) =>
        api.uploadProgress<string[]>(
          `${P}/developer/${devId}/projects/${pid}/images`,
          form,
          { onProgress },
        ),
      removeProjectImage: (pid: number, key: string) =>
        api.del<string[]>(`${P}/developer/${devId}/projects/${pid}/images`, { query: { key } }),
      addUnitImage: (pid: number, uid: number, form: FormData, onProgress?: (p: number) => void) =>
        api.uploadProgress<string[]>(
          `${P}/developer/${devId}/projects/${pid}/units/${uid}/images`,
          form,
          { onProgress },
        ),
      removeUnitImage: (pid: number, uid: number, key: string) =>
        api.del<string[]>(
          `${P}/developer/${devId}/projects/${pid}/units/${uid}/images`,
          { query: { key } },
        ),
      leads: (status?: string) =>
        api.get<LeadOut[]>(`${P}/developer/${devId}/leads`, { query: { status } }),
      lead: (lid: number) => api.get<LeadOut>(`${P}/developer/${devId}/leads/${lid}`),
      updateLead: (lid: number, body: LeadStatusUpdate) =>
        api.patch<LeadOut>(`${P}/developer/${devId}/leads/${lid}`, body),
      viewings: () => api.get<ViewingOut[]>(`${P}/developer/${devId}/viewings`),

      // Team. Reads are open to any member; every mutation below is refused
      // by the backend for anyone but a developer admin.
      members: () => api.get<MemberOut[]>(`${P}/developer/${devId}/members`),
      changeMemberRole: (memberId: number, role: TenantRole) =>
        api.patch<MemberOut>(`${P}/developer/${devId}/members/${memberId}`, { role }),
      removeMember: (memberId: number) =>
        api.del<void>(`${P}/developer/${devId}/members/${memberId}`),
      invitations: () => api.get<InvitationOut[]>(`${P}/developer/${devId}/invitations`),
      invite: (email: string, role: TenantRole) =>
        api.post<InvitationCreated>(`${P}/developer/${devId}/invitations`, { email, role }),
      reissueInvitation: (invitationId: number) =>
        api.post<InvitationCreated>(
          `${P}/developer/${devId}/invitations/${invitationId}/reissue`,
          {},
        ),
      revokeInvitation: (invitationId: number) =>
        api.del<void>(`${P}/developer/${devId}/invitations/${invitationId}`),
    }),
  };
}

export type Endpoints = ReturnType<typeof endpoints>;
