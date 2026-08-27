import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type {
  ChatResponse,
  LeadCreate,
  UnitSearchRequest,
  UserPreferencesInput,
  ViewingCreate,
} from "@re/shared";

import { api } from "../lib/api";

type SearchBody = Partial<UnitSearchRequest>;

export const qk = {
  unit: (id: number) => ["unit", id] as const,
  project: (id: number) => ["project", id] as const,
  search: (body: SearchBody) => ["search", body] as const,
  saved: ["saved-units"] as const,
  prefs: ["preferences"] as const,
  myLeads: ["me", "leads"] as const,
  myViewings: ["me", "viewings"] as const,
};

export function useUnit(id: number) {
  return useQuery({ queryKey: qk.unit(id), queryFn: () => api.catalog.unit(id), enabled: id > 0 });
}

export function useProject(id: number) {
  return useQuery({
    queryKey: qk.project(id),
    queryFn: () => api.catalog.project(id),
    enabled: id > 0,
  });
}

export function useUnitSearch(body: SearchBody) {
  return useQuery({
    queryKey: qk.search(body),
    queryFn: () => api.catalog.searchUnits(body),
    placeholderData: (prev) => prev,
  });
}

export function usePreferences(enabled: boolean) {
  return useQuery({ queryKey: qk.prefs, queryFn: () => api.me.preferences(), enabled });
}

export function useSetPreferences() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (p: Partial<UserPreferencesInput>) => api.me.setPreferences(p),
    onSuccess: (data) => qc.setQueryData(qk.prefs, data),
  });
}

export function useSavedUnits(enabled: boolean) {
  return useQuery({ queryKey: qk.saved, queryFn: () => api.me.savedUnits(), enabled });
}

export function useToggleSave() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ unitId, saved }: { unitId: number; saved: boolean }): Promise<void> => {
      if (saved) await api.engagement.unsave(unitId);
      else await api.engagement.save(unitId);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.saved }),
  });
}

export function useChat() {
  return useMutation<
    ChatResponse,
    unknown,
    { message: string; sessionId: string; language: "ar" | "en" }
  >({
    mutationFn: ({ message, sessionId, language }) =>
      api.ai.chat({ message, session_id: sessionId, language }),
  });
}

export function useCreateLead() {
  return useMutation({ mutationFn: (body: LeadCreate) => api.engagement.createLead(body) });
}

export function useRequestViewing() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: ViewingCreate) => api.engagement.requestViewing(body),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.myViewings }),
  });
}

export function useMyLeads(enabled: boolean) {
  return useQuery({ queryKey: qk.myLeads, queryFn: () => api.me.leads(), enabled });
}

export function useMyViewings(enabled: boolean) {
  return useQuery({ queryKey: qk.myViewings, queryFn: () => api.me.viewings(), enabled });
}
