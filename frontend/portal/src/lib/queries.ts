"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type {
  LeadStatusUpdate,
  ProjectCreate,
  UnitCreate,
  UnitUpdate,
} from "@re/shared";

import { api } from "./api";

export function useAnalytics(devId: number) {
  return useQuery({ queryKey: ["analytics", devId], queryFn: () => api.developer(devId).analytics() });
}

export function useProjects(devId: number) {
  return useQuery({ queryKey: ["projects", devId], queryFn: () => api.developer(devId).projects() });
}

export function useProject(id: number) {
  return useQuery({ queryKey: ["project", id], queryFn: () => api.catalog.project(id), enabled: id > 0 });
}

export function useCreateProject(devId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: ProjectCreate) => api.developer(devId).createProject(body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["projects", devId] }),
  });
}

export function useProjectUnits(devId: number, projectId: number) {
  return useQuery({
    queryKey: ["units", devId, projectId],
    queryFn: () => api.developer(devId).units(projectId),
    enabled: projectId > 0,
  });
}

export function useCreateUnit(devId: number, projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: UnitCreate) => api.developer(devId).createUnit(projectId, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["units", devId, projectId] }),
  });
}

export function useUpdateUnit(devId: number, projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ uid, body }: { uid: number; body: UnitUpdate }) =>
      api.developer(devId).updateUnit(projectId, uid, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["units", devId, projectId] }),
  });
}

export function useLeads(devId: number, status?: string) {
  return useQuery({
    queryKey: ["leads", devId, status ?? "all"],
    queryFn: () => api.developer(devId).leads(status),
  });
}

export function useLead(devId: number, leadId: number) {
  return useQuery({
    queryKey: ["lead", devId, leadId],
    queryFn: () => api.developer(devId).lead(leadId),
    enabled: leadId > 0,
  });
}

export function useUpdateLead(devId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ leadId, body }: { leadId: number; body: LeadStatusUpdate }) =>
      api.developer(devId).updateLead(leadId, body),
    onSuccess: (_d, v) => {
      qc.invalidateQueries({ queryKey: ["leads", devId] });
      qc.invalidateQueries({ queryKey: ["lead", devId, v.leadId] });
    },
  });
}

export function useViewings(devId: number) {
  return useQuery({ queryKey: ["viewings", devId], queryFn: () => api.developer(devId).viewings() });
}
